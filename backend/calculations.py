"""
calculations.py — Black-Scholes Greeks, GEX, Max Pain, OI interpretation,
                  and ML Signal Engine.
"""
from __future__ import annotations

import math
from datetime import date, datetime
from typing import Dict, List, Optional, Tuple

import numpy as np
import pytz
from scipy.stats import norm

IST = pytz.timezone("Asia/Kolkata")


# ─────────────────────────────────────────────────────────────────────────────
# Time helpers
# ─────────────────────────────────────────────────────────────────────────────

def days_to_expiry(expiry: str | date) -> float:
    """Return time-to-expiry in years (floored at 1 minute)."""
    now = datetime.now(IST)
    if isinstance(expiry, str):
        exp_d = datetime.strptime(expiry, "%Y-%m-%d").date()
    else:
        exp_d = expiry
    # Expiry settlement at 15:30 IST
    exp_dt = IST.localize(datetime(exp_d.year, exp_d.month, exp_d.day, 15, 30))
    seconds = (exp_dt - now).total_seconds()
    years = max(seconds, 60) / (365.25 * 24 * 3600)
    return years


# ─────────────────────────────────────────────────────────────────────────────
# Black-Scholes core
# ─────────────────────────────────────────────────────────────────────────────

def _d1d2(S: float, K: float, T: float, r: float, sigma: float) -> Tuple[float, float]:
    d1 = (math.log(S / K) + (r + 0.5 * sigma ** 2) * T) / (sigma * math.sqrt(T))
    d2 = d1 - sigma * math.sqrt(T)
    return d1, d2


def bs_price(S: float, K: float, T: float, r: float, sigma: float,
             option_type: str = "call") -> float:
    if T <= 1e-8 or sigma <= 1e-8 or S <= 0 or K <= 0:
        intrinsic = max(0.0, S - K) if option_type == "call" else max(0.0, K - S)
        return intrinsic
    try:
        d1, d2 = _d1d2(S, K, T, r, sigma)
        if option_type == "call":
            return float(S * norm.cdf(d1) - K * math.exp(-r * T) * norm.cdf(d2))
        else:
            return float(K * math.exp(-r * T) * norm.cdf(-d2) - S * norm.cdf(-d1))
    except Exception:
        return 0.0


def bs_delta(S: float, K: float, T: float, r: float, sigma: float,
             option_type: str = "call") -> float:
    if T <= 1e-8 or sigma <= 1e-8 or S <= 0 or K <= 0:
        return 0.0
    try:
        d1, _ = _d1d2(S, K, T, r, sigma)
        return float(norm.cdf(d1)) if option_type == "call" else float(norm.cdf(d1) - 1)
    except Exception:
        return 0.0


def bs_gamma(S: float, K: float, T: float, r: float, sigma: float) -> float:
    if T <= 1e-8 or sigma <= 1e-8 or S <= 0 or K <= 0:
        return 0.0
    try:
        d1, _ = _d1d2(S, K, T, r, sigma)
        return float(norm.pdf(d1) / (S * sigma * math.sqrt(T)))
    except Exception:
        return 0.0


def bs_vega(S: float, K: float, T: float, r: float, sigma: float) -> float:
    """Vega (price change per unit change in sigma)."""
    if T <= 1e-8 or sigma <= 1e-8 or S <= 0 or K <= 0:
        return 0.0
    try:
        d1, _ = _d1d2(S, K, T, r, sigma)
        return float(S * norm.pdf(d1) * math.sqrt(T))
    except Exception:
        return 0.0


# ─────────────────────────────────────────────────────────────────────────────
# Implied Volatility — Newton-Raphson with bisection fallback
# ─────────────────────────────────────────────────────────────────────────────

def calculate_iv(market_price: float, S: float, K: float, T: float, r: float,
                 option_type: str = "call",
                 tol: float = 1e-5, max_iter: int = 100) -> float:
    """Return annualised IV (0.0 if calculation fails)."""
    if T <= 1e-8 or market_price <= 0 or S <= 0 or K <= 0:
        return 0.0

    intrinsic = max(0.0, S - K) if option_type == "call" else max(0.0, K - S)
    if market_price < intrinsic - 0.01:
        return 0.0

    # Brenner-Subrahmanyam initial guess
    try:
        sigma = math.sqrt(2 * math.pi / T) * market_price / S
        sigma = max(0.01, min(sigma, 5.0))
    except Exception:
        sigma = 0.3

    # Newton-Raphson
    for _ in range(max_iter):
        try:
            price = bs_price(S, K, T, r, sigma, option_type)
            vega  = bs_vega(S, K, T, r, sigma)
            diff  = price - market_price
            if abs(diff) < tol:
                return round(sigma, 6)
            if vega < 1e-10:
                break
            sigma -= diff / vega
            sigma = max(0.001, min(sigma, 10.0))
        except Exception:
            break

    # Bisection fallback
    lo, hi = 0.001, 5.0
    for _ in range(60):
        mid = (lo + hi) / 2.0
        diff = bs_price(S, K, T, r, mid, option_type) - market_price
        if abs(diff) < tol:
            return round(mid, 6)
        if diff > 0:
            hi = mid
        else:
            lo = mid
    return round((lo + hi) / 2.0, 6)


# ─────────────────────────────────────────────────────────────────────────────
# GEX, Max Pain, Gamma Flip
# ─────────────────────────────────────────────────────────────────────────────

def calculate_gex(gamma: float, oi: float, spot: float, lot_size: int) -> float:
    """
    Gamma Exposure in ₹ per 1% move in underlying.
    GEX = Gamma × OI × LotSize × Spot² × 0.01
    Calls → positive; puts → negative (negate at call site).
    """
    return gamma * oi * lot_size * (spot ** 2) * 0.01


def calculate_max_pain(strikes: List[float],
                       call_oi: Dict[float, float],
                       put_oi: Dict[float, float]) -> float:
    """Return the strike with minimum total option writer pain."""
    if not strikes:
        return 0.0
    min_pain = float("inf")
    max_pain_strike = strikes[0]
    for settlement in strikes:
        pain = sum(call_oi.get(s, 0) * max(0, settlement - s) for s in strikes)
        pain += sum(put_oi.get(s, 0) * max(0, s - settlement) for s in strikes)
        if pain < min_pain:
            min_pain = pain
            max_pain_strike = settlement
    return max_pain_strike


def calculate_gamma_flip(strikes: List[float],
                         net_gex: Dict[float, float]) -> Optional[float]:
    """
    Interpolated strike where cumulative net GEX crosses zero.
    Returns None if no zero-crossing found.
    """
    if len(strikes) < 2:
        return None
    ss = sorted(strikes)
    for i in range(len(ss) - 1):
        g1, g2 = net_gex.get(ss[i], 0), net_gex.get(ss[i + 1], 0)
        if g1 * g2 < 0 and (g2 - g1) != 0:
            return ss[i] + (ss[i + 1] - ss[i]) * (-g1) / (g2 - g1)
    return None


# ─────────────────────────────────────────────────────────────────────────────
# OI Interpretation
# ─────────────────────────────────────────────────────────────────────────────

def interpret_oi_change(oi_change: float, price_change: float) -> str:
    """Classic 4-quadrant OI interpretation."""
    if oi_change > 0 and price_change > 0:
        return "FRESH LONG"
    elif oi_change > 0 and price_change < 0:
        return "FRESH SHORT"
    elif oi_change < 0 and price_change > 0:
        return "SHORT COVER"
    elif oi_change < 0 and price_change < 0:
        return "LONG UNWIND"
    return "NEUTRAL"


# ─────────────────────────────────────────────────────────────────────────────
# ML Signal Engine  —  XGBoost with rule-based fallback
# ─────────────────────────────────────────────────────────────────────────────

import os as _os
import pickle as _pickle
import logging as _logging
from collections import deque as _deque

_ml_log      = _logging.getLogger("ml_signal")
_MODEL_PATH  = _os.path.join(_os.path.dirname(__file__), "ml", "model.pkl")
_META_PATH   = _os.path.join(_os.path.dirname(__file__), "ml", "model_meta.pkl")
_INTERVAL    = 300   # fire every 5 minutes, not every tick


class MLSignalEngine:
    """
    Drop-in replacement for the old rule-based engine.
    - generate() signature is IDENTICAL — main.py needs zero changes
    - Uses XGBoost model.pkl when trained; falls back to rule-based if not
    - Throttled to 5 min so signal fires cleanly (fixes 354-signals bug)
    - update_outcome(spot) call added in main.py marks hit/miss retroactively
    """

    MAX_HISTORY  = 5
    THRESHOLD    = 0.001   # 0.1% move = correct prediction

    # Features sent to XGBoost — must match train.py exactly
    FEATURE_COLS = [
        "oi_signal", "order_flow_signal", "gex_regime_num",
        "pcr_trend", "pcr", "pcr_change",
    ]

    def __init__(self) -> None:
        self.history: List[Dict]       = []
        self.signals_today: int        = 0
        self.hits_today: int           = 0
        self._prev_pcr: float          = 1.0
        self._pcr_buf: List[float]     = []
        self._last_ts: Optional[datetime]  = None
        self._last_sig: Optional[Dict]     = None
        self._spot_at_sig: float           = 0.0
        self._model                        = None
        self._meta: Dict                   = {}
        self._load_model()

    # ── model loader ─────────────────────────────────────────────────────────
    def _load_model(self) -> None:
        if _os.path.exists(_MODEL_PATH):
            try:
                with open(_MODEL_PATH, "rb") as f:
                    self._model = _pickle.load(f)
                with open(_META_PATH, "rb") as f:
                    self._meta = _pickle.load(f)
                _ml_log.info("XGBoost loaded — CV acc %.1f%%",
                             self._meta.get("cv_accuracy", 0) * 100)
            except Exception as e:
                _ml_log.warning("Model load failed (%s) — using rule-based fallback", e)
                self._model = None
        else:
            _ml_log.info("model.pkl not found — rule-based fallback active")

    def reload_model(self) -> None:
        """Hot-swap after nightly retrain without restarting the server."""
        self._load_model()

    # ── helpers ───────────────────────────────────────────────────────────────
    @staticmethod
    def _oi_num(interp: str) -> int:
        return {"FRESH LONG": 2, "SHORT COVER": 1,
                "LONG UNWIND": -1, "FRESH SHORT": -2}.get(interp, 0)

    def _pcr_trend(self) -> int:
        if len(self._pcr_buf) < 3:
            return 0
        slope = self._pcr_buf[-1] - self._pcr_buf[-3]
        return 1 if slope > 0.01 else (-1 if slope < -0.01 else 0)

    def _chips(self, oi_interp, net_od, gex_regime, pcr_change) -> List[Dict]:
        return [
            {
                "name":      "OI Delta",
                "direction": ("BULL" if oi_interp in ("FRESH LONG", "SHORT COVER")
                              else "BEAR" if oi_interp in ("FRESH SHORT", "LONG UNWIND")
                              else "NEUTRAL"),
                "label":     oi_interp,
            },
            {
                "name":      "Order Flow",
                "direction": ("BULL" if net_od > 0 else "BEAR" if net_od < 0 else "NEUTRAL"),
                "label":     f"{'BUY' if net_od > 0 else 'SELL'} DOM",
            },
            {
                "name":      "GEX Regime",
                "direction": "BULL" if gex_regime == "POSITIVE" else "BEAR",
                "label":     gex_regime,
            },
            {
                "name":      "PCR Trend",
                "direction": ("BULL" if pcr_change > 0.01
                              else "BEAR" if pcr_change < -0.01
                              else "NEUTRAL"),
                "label":     f"PCR {'↑' if pcr_change > 0.01 else '↓' if pcr_change < -0.01 else '→'}",
            },
        ]

    # ── direction from rule-based (fallback) ──────────────────────────────────
    def _rule_direction(self, chips) -> tuple:
        bull  = sum(1 for c in chips if c["direction"] == "BULL")
        bear  = sum(1 for c in chips if c["direction"] == "BEAR")
        if bull >= 2 and bull > bear:
            return "BULLISH", round(bull / 4 * 100, 1), bull, bear
        if bear >= 2 and bear > bull:
            return "BEARISH", round(bear / 4 * 100, 1), bull, bear
        return "NEUTRAL", 50.0, bull, bear

    # ── direction from XGBoost ────────────────────────────────────────────────
    def _xgb_direction(self, oi_interp, net_od, gex_regime, pcr, pcr_change) -> Optional[tuple]:
        try:
            import pandas as _pd
            row = {
                "oi_signal":         self._oi_num(oi_interp),
                "order_flow_signal": 1 if net_od > 0 else -1,
                "gex_regime_num":    1 if gex_regime == "POSITIVE" else -1,
                "pcr_trend":         self._pcr_trend(),
                "pcr":               pcr,
                "pcr_change":        pcr_change,
            }
            X     = _pd.DataFrame([row])[self.FEATURE_COLS]
            proba = self._model.predict_proba(X)[0]
            up    = float(proba[1])
            d     = "BULLISH" if up >= 0.5 else "BEARISH"
            conf  = round(max(up, 1 - up) * 100, 1)
            return d, conf
        except Exception as e:
            _ml_log.error("XGB inference error: %s", e)
            return None

    # ── main entry point — same signature as before ───────────────────────────
    def generate(self,
                 oi_interpretation: str,
                 net_order_delta: float,
                 gex_regime: str,
                 pcr: float) -> Dict:

        now        = datetime.now(IST)
        pcr_change = pcr - self._prev_pcr
        self._prev_pcr = pcr
        self._pcr_buf.append(pcr)
        if len(self._pcr_buf) > 20:
            self._pcr_buf.pop(0)

        chips = self._chips(oi_interpretation, net_order_delta, gex_regime, pcr_change)

        # throttle — return last signal until 5 min elapsed
        if self._last_ts and (now - self._last_ts).total_seconds() < _INTERVAL:
            remaining = int(_INTERVAL - (now - self._last_ts).total_seconds())
            return {**(self._last_sig or {}), "chips": chips, "next_update": remaining}

        # get direction
        model_used = "rule_based"
        result = None
        if self._model is not None:
            result = self._xgb_direction(
                oi_interpretation, net_order_delta, gex_regime, pcr, pcr_change)
            if result:
                direction, confidence = result
                model_used = "xgboost"

        if result is None:
            direction, confidence, _, _ = self._rule_direction(chips)

        bull  = sum(1 for c in chips if c["direction"] == "BULL")
        bear  = sum(1 for c in chips if c["direction"] == "BEAR")
        fired = [c["name"] for c in chips if c["direction"] in ("BULL", "BEAR")]

        signal = {
            "direction":   direction,
            "confidence":  confidence,
            "chips":       chips,
            "fired":       fired,
            "bull_count":  bull,
            "bear_count":  bear,
            "model":       model_used,
            "timestamp":   now.isoformat(),
            "next_update": _INTERVAL,
            "hit":         None,
        }

        if direction != "NEUTRAL":
            self._last_ts  = now
            self._last_sig = signal
            self._add_history(signal)
            self.signals_today += 1

        return signal

    # ── outcome tracking (called from main.py once per broadcast) ─────────────
    def update_outcome(self, current_spot: float) -> None:
        """Retroactively marks previous signal hit/miss using current spot."""
        if not self.history or not self._spot_at_sig:
            self._spot_at_sig = current_spot
            return
        last = self.history[0]
        if last.get("hit") is None and self._spot_at_sig:
            move = (current_spot - self._spot_at_sig) / self._spot_at_sig
            if last["direction"] == "BULLISH" and move > self.THRESHOLD:
                last["hit"] = True;  self.hits_today += 1
            elif last["direction"] == "BEARISH" and move < -self.THRESHOLD:
                last["hit"] = True;  self.hits_today += 1
            elif abs(move) > self.THRESHOLD:
                last["hit"] = False
        self._spot_at_sig = current_spot

    def _add_history(self, signal: Dict) -> None:
        self.history.insert(0, signal)
        if len(self.history) > self.MAX_HISTORY:
            self.history.pop()

    @property
    def accuracy_pct(self) -> float:
        if self.signals_today == 0:
            return 0.0
        return round(self.hits_today / self.signals_today * 100, 1)
    
    @property
    def backtest_accuracy(self) -> Optional[float]:
        oos = self._meta.get("oos_accuracy")
        return round(float(oos) * 100, 1) if oos is not None else None
