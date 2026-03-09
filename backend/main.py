"""
main.py — FastAPI application: WebSocket hub, data processing, REST endpoints.

Architecture:
  1. On startup:  fetch instruments, subscribe Kite tokens, start KiteTicker.
  2. Every second: process tick data → compute Greeks / GEX / signals →
     broadcast JSON to all connected browser clients.
  3. Browser clients send control messages (change underlying / expiry) over WS.
"""
from __future__ import annotations

import asyncio
import json
import logging
from contextlib import asynccontextmanager
from datetime import datetime, time
from typing import Any, Dict, List, Optional, Set

import pytz
import uvicorn
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from calculations import (
    MLSignalEngine,
    bs_delta,
    bs_gamma,
    calculate_gamma_flip,
    calculate_gex,
    calculate_iv,
    calculate_max_pain,
    days_to_expiry,
    interpret_oi_change,
)
from config import (
    HOST,
    MARKET_CLOSE_HOUR,
    MARKET_CLOSE_MINUTE,
    MARKET_OPEN_HOUR,
    MARKET_OPEN_MINUTE,
    PORT,
    RISK_FREE_RATE,
)
from instruments import instruments_manager
from kite_ws import kite_handler

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(name)s — %(message)s",
)
logger = logging.getLogger(__name__)
IST    = pytz.timezone("Asia/Kolkata")


# ─────────────────────────────────────────────────────────────────────────────
# Shared mutable state
# ─────────────────────────────────────────────────────────────────────────────

class AppState:
    underlying:   str         = "NIFTY"
    expiry_type:  str         = "weekly"    # "weekly" | "monthly"
    expiry:       Optional[str] = None
    spot:         float        = 0.0
    option_chain: List[Dict]  = []
    chain_tokens: List[int]   = []
    futures:      List[Dict]  = []
    fut_tokens:   List[int]   = []
    index_token:  Optional[int] = None
    vix_token:    int          = 264969
    pcr_history:  List[float] = []


state = AppState()
ml    = MLSignalEngine()
clients: Set[WebSocket] = set()


# ─────────────────────────────────────────────────────────────────────────────
# Application lifespan
# ─────────────────────────────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("🚀  Starting F&O Dashboard backend…")
    instruments_manager.initialize()
    instruments_manager.fetch_instruments()

    loop = asyncio.get_event_loop()
    kite_handler.initialize(loop)

    await _setup_subscriptions()
    kite_handler.start()

    asyncio.create_task(_broadcast_loop())
    asyncio.create_task(_refresh_instruments_loop())

    yield
    logger.info("Shutting down.")


app = FastAPI(title="F&O Dashboard API", version="1.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ─────────────────────────────────────────────────────────────────────────────
# Subscription helpers
# ─────────────────────────────────────────────────────────────────────────────

async def _setup_subscriptions() -> None:
    """Subscribe index spot, option chain and futures tokens."""
    u = state.underlying

    # Index / spot
    idx = instruments_manager.get_index_token(u)
    state.index_token = idx
    if idx:
        kite_handler.subscribe([idx])

    # VIX
    kite_handler.subscribe([state.vix_token])

    # Option chain
    expiries = instruments_manager.get_expiry_dates(u)
    if expiries:
        state.expiry = expiries[0]
    if state.expiry:
        chain, tokens = instruments_manager.get_option_chain_tokens(u, state.expiry)
        state.option_chain  = chain
        state.chain_tokens  = tokens
        kite_handler.subscribe(tokens)

    # Futures
    # futs = instruments_manager.get_futures_tokens(u)
    futs = instruments_manager.get_futures_tokens("ALL")
    state.futures    = futs
    state.fut_tokens = [f["token"] for f in futs]
    kite_handler.subscribe(state.fut_tokens)

    logger.info(
        "Subscribed: idx=%s  chain=%d  futures=%d",
        idx, len(state.chain_tokens), len(state.fut_tokens),
    )


async def _change_underlying(u: str) -> None:
    old = state.chain_tokens + state.fut_tokens
    if old:
        kite_handler.unsubscribe(old)
    state.underlying   = u
    state.option_chain = []
    state.chain_tokens = []
    state.futures      = []
    state.fut_tokens   = []
    state.pcr_history  = []
    await _setup_subscriptions()


async def _change_expiry(expiry: str) -> None:
    if state.chain_tokens:
        kite_handler.unsubscribe(state.chain_tokens)
    state.expiry = expiry
    chain, tokens = instruments_manager.get_option_chain_tokens(state.underlying, expiry)
    state.option_chain = chain
    state.chain_tokens = tokens
    kite_handler.subscribe(tokens)


# ─────────────────────────────────────────────────────────────────────────────
# Market status
# ─────────────────────────────────────────────────────────────────────────────

def _market_open() -> bool:
    now = datetime.now(IST)
    if now.weekday() >= 5:
        return False
    t = now.time()
    return time(MARKET_OPEN_HOUR, MARKET_OPEN_MINUTE) <= t <= time(MARKET_CLOSE_HOUR, MARKET_CLOSE_MINUTE)


# ─────────────────────────────────────────────────────────────────────────────
# Core data processing
# ─────────────────────────────────────────────────────────────────────────────

def _build_payload() -> Dict[str, Any]:
    ticks = kite_handler.get_all_ticks()
    u     = state.underlying
    expiry = state.expiry

    # ── Spot price ──────────────────────────────────────────────────────────
    if state.index_token and state.index_token in ticks:
        state.spot = ticks[state.index_token].get("ltp", state.spot)
    spot = state.spot

    if not expiry:
        return _empty_payload()

    T        = days_to_expiry(expiry)
    r        = RISK_FREE_RATE
    lot_size = instruments_manager.get_lot_size(u)

    # ── Option chain processing ──────────────────────────────────────────────
    call_oi: Dict[float, float] = {}
    put_oi:  Dict[float, float] = {}
    net_gex_by_strike: Dict[float, float] = {}
    total_call_oi = total_put_oi = 0
    total_call_vol = total_put_vol = 0
    total_buy_qty  = total_sell_qty = 0
    total_oi_change = 0.0

    chain_out: List[Dict] = []
    max_oi = 1  # for OI bar normalisation

    for inst in state.option_chain:
        token  = inst["token"]
        strike = inst["strike"]
        otype  = inst["type"]   # CE or PE
        tick   = ticks.get(token, {})

        ltp       = tick.get("ltp",       0.0)
        oi        = tick.get("oi",        0)
        oi_chg    = tick.get("oi_change", 0.0)
        vol       = tick.get("volume",    0)
        buy_qty   = tick.get("buy_qty",   0)
        sell_qty  = tick.get("sell_qty",  0)
        bid       = tick.get("bid",       0.0)
        ask       = tick.get("ask",       0.0)

        iv    = calculate_iv(ltp, spot, strike, T, r, otype.lower()) if ltp > 0 else 0.0
        delta = bs_delta(spot, strike, T, r, iv, otype.lower())       if iv  > 0 else 0.0
        gamma = bs_gamma(spot, strike, T, r, iv)                      if iv  > 0 else 0.0
        gex   = calculate_gex(gamma, oi, spot, lot_size)
        if otype == "PE":
            gex = -gex

        if otype == "CE":
            call_oi[strike] = call_oi.get(strike, 0) + oi
            total_call_oi  += oi
            total_call_vol += vol
        else:
            put_oi[strike] = put_oi.get(strike, 0) + oi
            total_put_oi  += oi
            total_put_vol += vol

        total_buy_qty  += buy_qty
        total_sell_qty += sell_qty
        total_oi_change += oi_chg
        net_gex_by_strike[strike] = net_gex_by_strike.get(strike, 0.0) + gex
        max_oi = max(max_oi, oi)

        chain_out.append({
            "token":     token,
            "symbol":    inst["symbol"],
            "strike":    strike,
            "type":      otype,
            "ltp":       ltp,
            "oi":        oi,
            "change_oi": round(oi_chg, 0),
            "oi_pct":    0,          # filled below
            "volume":    vol,
            "iv":        round(iv * 100, 2),
            "delta":     round(delta, 4),
            "gamma":     round(gamma, 8),
            "gex":       round(gex / 1e9, 4),
            "bid":       bid,
            "ask":       ask,
            "buy_qty":   buy_qty,
            "sell_qty":  sell_qty,
        })

    # Fill oi_pct
    for item in chain_out:
        item["oi_pct"] = round(item["oi"] / max_oi * 100, 1) if max_oi else 0

    # ── PCR ─────────────────────────────────────────────────────────────────
    pcr = round(total_put_oi / total_call_oi, 3) if total_call_oi else 1.0
    state.pcr_history.append(pcr)
    if len(state.pcr_history) > 60:
        state.pcr_history.pop(0)

    # ── Derived metrics ──────────────────────────────────────────────────────
    strikes   = sorted(set(call_oi) | set(put_oi))
    max_pain  = calculate_max_pain(strikes, call_oi, put_oi)
    gamma_flip = calculate_gamma_flip(strikes, net_gex_by_strike)
    net_gex    = sum(net_gex_by_strike.values())
    gex_regime = "POSITIVE" if net_gex > 0 else "NEGATIVE"
    dealer_st  = "STABILIZING" if gex_regime == "POSITIVE" else "DESTABILIZING"

    atm_strike = min(strikes, key=lambda s: abs(s - spot)) if strikes else 0.0

    # ── ATM IV ──────────────────────────────────────────────────────────────
    ce_atm_iv = pe_atm_iv = 0.0
    for item in chain_out:
        if item["strike"] == atm_strike:
            if item["type"] == "CE":
                ce_atm_iv = item["iv"]
            else:
                pe_atm_iv = item["iv"]
    atm_iv = round((ce_atm_iv + pe_atm_iv) / 2, 2) if (ce_atm_iv + pe_atm_iv) else 0.0

    # ── Index price change for OI interpretation ─────────────────────────────
    idx_tick     = ticks.get(state.index_token, {}) if state.index_token else {}
    price_chg    = idx_tick.get("change_pct", 0.0)
    oi_interp    = interpret_oi_change(total_oi_change, price_chg)

    # ── Order flow ───────────────────────────────────────────────────────────
    net_od       = total_buy_qty - total_sell_qty
    total_qty    = total_buy_qty + total_sell_qty
    buy_pressure = round(total_buy_qty / total_qty, 4) if total_qty else 0.5

    # ── Futures ──────────────────────────────────────────────────────────────
    futures_out: List[Dict] = []
    for fut in state.futures:
        t  = ticks.get(fut["token"], {})
        fi = interpret_oi_change(t.get("oi_change", 0), t.get("change_pct", 0))
        futures_out.append({
            "symbol":         fut["symbol"],
            "name":           fut["name"],
            "ltp":            t.get("ltp", 0.0),
            "oi":             t.get("oi",  0),
            "change_oi":      t.get("oi_change", 0),
            "change_pct":     t.get("change_pct", 0.0),
            "interpretation": fi,
            "expiry":         fut["expiry"],
        })

    # ── VIX ─────────────────────────────────────────────────────────────────
    vix_tick = ticks.get(state.vix_token, {})
    vix      = vix_tick.get("ltp", 0.0)

    # ── ML Signal ────────────────────────────────────────────────────────────
    ml_signal = ml.generate(oi_interp, net_od, gex_regime, pcr)
    ml.update_outcome(spot)

    # ── Assemble payload ─────────────────────────────────────────────────────
    spot_vs_flip = round(spot - gamma_flip, 2) if gamma_flip else None

    return {
        "type":        "dashboard_update",
        "ts":          datetime.now(IST).isoformat(),
        "market_open": _market_open(),
        "underlying":  u,
        "spot":        spot,
        "expiry":      expiry,
        "atm_strike":  atm_strike,
        "expiries":    instruments_manager.get_expiry_dates(u),

        "summary": {
            "call_oi":     total_call_oi,
            "put_oi":      total_put_oi,
            "pcr":         pcr,
            "net_gex":     round(net_gex / 1e9, 3),
            "gamma_flip":  gamma_flip,
            "max_pain":    max_pain,
            "atm_iv":      atm_iv,
            "vix":         vix,
            "net_od":      net_od,
            "gex_regime":  gex_regime,
            "dealer_st":   dealer_st,
            "spot_vs_flip": spot_vs_flip,
        },

        "order_flow": {
            "buy_qty":       total_buy_qty,
            "sell_qty":      total_sell_qty,
            "net_delta":     net_od,
            "buy_pressure":  buy_pressure,
            "oi_interp":     oi_interp,
            "call_vol":      total_call_vol,
            "put_vol":       total_put_vol,
            "vol_delta":     total_call_vol - total_put_vol,
        },

        "chain":   chain_out,

        "futures": futures_out,

        "gamma": {
            "strikes":          strikes,
            "net_gex_strike":   {k: round(v / 1e9, 4) for k, v in net_gex_by_strike.items()},
            "net_gex":          round(net_gex / 1e9, 3),
            "gamma_flip":       gamma_flip,
            "max_pain":         max_pain,
            "gex_regime":       gex_regime,
            "dealer_st":        dealer_st,
            "spot_vs_flip":     spot_vs_flip,
        },

        "ml": {
            **ml_signal,
            "history":       ml.history,
            "signals_today": ml.signals_today,
            "accuracy":      ml.accuracy_pct,
            "backtest_accuracy": ml.backtest_accuracy,
        },
    }


def _empty_payload() -> Dict[str, Any]:
    return {
        "type":        "dashboard_update",
        "ts":          datetime.now(IST).isoformat(),
        "market_open": _market_open(),
        "underlying":  state.underlying,
        "spot":        0.0,
        "expiry":      state.expiry,
        "atm_strike":  0.0,
        "expiries":    instruments_manager.get_expiry_dates(state.underlying),
        "summary":     {},
        "order_flow":  {},
        "chain":       [],
        "futures":     [],
        "gamma":       {},
        "ml":          {},
    }


# ─────────────────────────────────────────────────────────────────────────────
# Broadcast loop
# ─────────────────────────────────────────────────────────────────────────────

async def _broadcast_loop() -> None:
    while True:
        try:
            if clients:
                payload = _build_payload()
                msg     = json.dumps(payload, default=str)
                dead: Set[WebSocket] = set()
                for ws in list(clients):
                    try:
                        await ws.send_text(msg)
                    except Exception:
                        dead.add(ws)
                clients.difference_update(dead)
        except Exception as exc:
            logger.error("Broadcast error: %s", exc)
        await asyncio.sleep(1)


async def _refresh_instruments_loop() -> None:
    """Re-fetch instrument dump every 6 hours."""
    while True:
        await asyncio.sleep(6 * 3600)
        try:
            instruments_manager.fetch_instruments()
        except Exception as exc:
            logger.warning("Instrument refresh error: %s", exc)


# ─────────────────────────────────────────────────────────────────────────────
# WebSocket endpoint
# ─────────────────────────────────────────────────────────────────────────────

@app.websocket("/ws")
async def ws_endpoint(websocket: WebSocket) -> None:
    await websocket.accept()
    clients.add(websocket)
    logger.info("Client connected  (total=%d)", len(clients))
    try:
        while True:
            raw = await websocket.receive_text()
            await _handle_msg(websocket, json.loads(raw))
    except WebSocketDisconnect:
        pass
    except Exception as exc:
        logger.warning("WS error: %s", exc)
    finally:
        clients.discard(websocket)
        logger.info("Client disconnected (total=%d)", len(clients))


async def _handle_msg(ws: WebSocket, msg: Dict) -> None:
    action = msg.get("action", "")

    if action == "set_underlying":
        u = msg.get("underlying", "NIFTY")
        if u in ("NIFTY", "BANKNIFTY", "FINNIFTY", "RELIANCE", "ALL"):
            await _change_underlying(u)

    elif action == "set_expiry":
        exp = msg.get("expiry")
        if exp:
            await _change_expiry(exp)

    elif action == "get_expiries":
        u = msg.get("underlying", state.underlying)
        await ws.send_text(json.dumps({
            "type":       "expiries",
            "underlying": u,
            "expiries":   instruments_manager.get_expiry_dates(u),
        }))

    elif action == "ping":
        await ws.send_text(json.dumps({"type": "pong"}))


# ─────────────────────────────────────────────────────────────────────────────
# REST endpoints
# ─────────────────────────────────────────────────────────────────────────────

@app.get("/api/status")
async def api_status():
    return {
        "market_open":    _market_open(),
        "kite_connected": kite_handler.is_connected,
        "underlying":     state.underlying,
        "expiry":         state.expiry,
        "spot":           state.spot,
        "clients":        len(clients),
    }

@app.get("/api/expiries/{underlying}")
async def api_expiries(underlying: str):
    return {
        "underlying": underlying,
        "expiries":   instruments_manager.get_expiry_dates(underlying),
    }


# ─────────────────────────────────────────────────────────────────────────────
# Entry point
# ─────────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    uvicorn.run("main:app", host=HOST, port=PORT, reload=True)
