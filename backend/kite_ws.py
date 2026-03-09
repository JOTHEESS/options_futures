"""
kite_ws.py — Zerodha KiteTicker WebSocket handler.

Runs the ticker in a daemon thread.  Incoming ticks are stored in a thread-safe
dict and can be read at any time by the FastAPI layer.  OI change is computed
as a delta from the first tick seen for each token.
"""
from __future__ import annotations

import asyncio
import logging
import threading
from datetime import datetime
from typing import Callable, Dict, List, Optional, Set

import pytz
from kiteconnect import KiteTicker

from config import KITE_API_KEY, KITE_ACCESS_TOKEN

from twisted.internet import reactor
reactor._installSignalHandlers = False

logger = logging.getLogger(__name__)
IST    = pytz.timezone("Asia/Kolkata")


class KiteWebSocketHandler:
    """Thread-safe Kite WebSocket wrapper with asyncio callback support."""

    def __init__(self) -> None:
        self._kws: Optional[KiteTicker] = None
        self._lock = threading.Lock()

        # token → current tick snapshot
        self.tick_data: Dict[int, Dict] = {}
        # token → OI at first tick (to compute intraday change)
        self._baseline_oi: Dict[int, float] = {}

        self._subscribed: Set[int] = set()
        self._connected  = False

        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._callbacks: List[Callable] = []

    # ──────────────────────────────────────────────────────────────────────
    # Initialisation
    # ──────────────────────────────────────────────────────────────────────

    def initialize(self, loop: asyncio.AbstractEventLoop) -> None:
        self._loop = loop
        self._kws  = KiteTicker(KITE_API_KEY, KITE_ACCESS_TOKEN)

        self._kws.on_ticks      = self._on_ticks
        self._kws.on_connect    = self._on_connect
        self._kws.on_close      = self._on_close
        self._kws.on_error      = self._on_error
        self._kws.on_reconnect  = self._on_reconnect
        self._kws.on_noreconnect = self._on_noreconnect

    # ──────────────────────────────────────────────────────────────────────
    # KiteTicker callbacks (run in the ticker thread)
    # ──────────────────────────────────────────────────────────────────────

    def _on_connect(self, ws, response) -> None:  # noqa: ANN001
        logger.info("KiteTicker connected")
        self._connected = True
        if self._subscribed:
            self._subscribe_now(list(self._subscribed))

    def _on_close(self, ws, code, reason) -> None:  # noqa: ANN001
        logger.warning("KiteTicker closed: %s — %s", code, reason)
        self._connected = False

    def _on_error(self, ws, code, reason) -> None:  # noqa: ANN001
        logger.error("KiteTicker error: %s — %s", code, reason)

    def _on_reconnect(self, ws, attempts) -> None:  # noqa: ANN001
        logger.info("KiteTicker reconnecting (attempt %d)…", attempts)

    def _on_noreconnect(self, ws) -> None:  # noqa: ANN001
        logger.error("KiteTicker max reconnects reached — giving up")

    def _on_ticks(self, ws, ticks: List[Dict]) -> None:  # noqa: ANN001
        now = datetime.now(IST).isoformat()
        with self._lock:
            for t in ticks:
                token = t.get("instrument_token")
                if not token:
                    continue

                ltp      = t.get("last_price", 0.0)
                oi       = t.get("oi", 0)
                ohlc     = t.get("ohlc", {})
                prev_close = ohlc.get("close", ltp) or ltp

                # OI change from first tick (intraday baseline)
                if token not in self._baseline_oi:
                    self._baseline_oi[token] = oi
                oi_change = oi - self._baseline_oi[token]

                # Price change %
                price_change_pct = ((ltp - prev_close) / prev_close * 100
                                    if prev_close else 0.0)

                # Full 20-level market depth
                depth = t.get("depth", {})
                buy_depth  = depth.get("buy",  [])
                sell_depth = depth.get("sell", [])
                bid = buy_depth[0].get("price",  0.0) if buy_depth  else 0.0
                ask = sell_depth[0].get("price", 0.0) if sell_depth else 0.0

                self.tick_data[token] = {
                    "token":        token,
                    "ltp":          ltp,
                    "oi":           oi,
                    "oi_change":    oi_change,
                    "change_pct":   round(price_change_pct, 4),
                    "volume":       t.get("volume_traded", 0),
                    "buy_qty":      t.get("total_buy_quantity", 0),
                    "sell_qty":     t.get("total_sell_quantity", 0),
                    "bid":          bid,
                    "ask":          ask,
                    "buy_depth":    buy_depth,
                    "sell_depth":   sell_depth,
                    "ohlc":         ohlc,
                    "timestamp":    now,
                }

        # Fire async callbacks from the ticker thread
        if self._loop and not self._loop.is_closed():
            for cb in self._callbacks:
                asyncio.run_coroutine_threadsafe(cb(self.tick_data), self._loop)

    # ──────────────────────────────────────────────────────────────────────
    # Subscription management
    # ──────────────────────────────────────────────────────────────────────

    def subscribe(self, tokens: List[int]) -> None:
        with self._lock:
            for t in tokens:
                self._subscribed.add(t)
        if self._connected:
            self._subscribe_now(tokens)

    def unsubscribe(self, tokens: List[int]) -> None:
        with self._lock:
            for t in tokens:
                self._subscribed.discard(t)
                self.tick_data.pop(t, None)
                self._baseline_oi.pop(t, None)
        if self._connected and self._kws:
            try:
                self._kws.unsubscribe(tokens)
            except Exception as exc:
                logger.warning("Unsubscribe error: %s", exc)

    def _subscribe_now(self, tokens: List[int]) -> None:
        if not self._kws or not tokens:
            return
        try:
            self._kws.subscribe(tokens)
            self._kws.set_mode(self._kws.MODE_FULL, tokens)
            logger.info("Subscribed %d tokens in FULL mode", len(tokens))
        except Exception as exc:
            logger.error("Subscribe error: %s", exc)

    # ──────────────────────────────────────────────────────────────────────
    # Start / callbacks
    # ──────────────────────────────────────────────────────────────────────

    def start(self) -> None:
        """Launch ticker in a background daemon thread (non-blocking)."""
        t = threading.Thread(target=self._run, daemon=True, name="KiteTicker")
        t.start()

    def _run(self) -> None:
        if self._kws:
            self._kws.connect(threaded=False)

    def add_callback(self, cb: Callable) -> None:
        self._callbacks.append(cb)

    # ──────────────────────────────────────────────────────────────────────
    # Read helpers
    # ──────────────────────────────────────────────────────────────────────

    def get_tick(self, token: int) -> Optional[Dict]:
        with self._lock:
            return self.tick_data.get(token)

    def get_all_ticks(self) -> Dict[int, Dict]:
        with self._lock:
            return dict(self.tick_data)

    @property
    def is_connected(self) -> bool:
        return self._connected


# Module-level singleton
kite_handler = KiteWebSocketHandler()

