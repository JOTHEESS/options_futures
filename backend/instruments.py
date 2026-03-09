"""
instruments.py — Kite REST API: instruments, expiry dates, token lookups.
"""
from __future__ import annotations

import logging
from calendar import monthrange
from datetime import date, datetime, timedelta
from typing import Dict, List, Optional, Tuple

import pytz
from kiteconnect import KiteConnect

from config import (
    INDEX_TOKENS,
    KITE_ACCESS_TOKEN,
    KITE_API_KEY,
    LOT_SIZES,
    NSE_FO_EXCHANGE,
    TOP_FUTURES,
    VIX_TOKEN,
)

logger = logging.getLogger(__name__)
IST    = pytz.timezone("Asia/Kolkata")


class InstrumentsManager:
    """Thin wrapper around Kite REST for instrument/expiry discovery."""

    def __init__(self) -> None:
        self._kite: Optional[KiteConnect] = None
        self._fo_instruments: List[Dict]  = []

    # ──────────────────────────────────────────────────────────────────────

    def initialize(self) -> None:
        self._kite = KiteConnect(api_key=KITE_API_KEY)
        self._kite.set_access_token(KITE_ACCESS_TOKEN)

    def fetch_instruments(self) -> List[Dict]:
        """Download fresh NFO instrument dump (call once per day)."""
        try:
            data = self._kite.instruments(NSE_FO_EXCHANGE)
            self._fo_instruments = data
            logger.info("Fetched %d NFO instruments", len(data))
            return data
        except Exception as exc:
            logger.error("fetch_instruments failed: %s", exc)
            return []

    # ──────────────────────────────────────────────────────────────────────
    # Expiry helpers
    # ──────────────────────────────────────────────────────────────────────

    def get_expiry_dates(self, underlying: str) -> List[str]:
        """Return sorted future expiry dates (as YYYY-MM-DD strings) for underlying."""
        today = date.today()
        expiries: set[str] = set()
        for inst in self._fo_instruments:
            if inst.get("name") != underlying:
                continue
            if inst.get("instrument_type") not in ("CE", "PE"):
                continue
            exp = inst.get("expiry")
            if not exp:
                continue
            exp_d = exp if isinstance(exp, date) else date.fromisoformat(str(exp))
            if exp_d >= today:
                expiries.add(exp_d.strftime("%Y-%m-%d"))
        return sorted(expiries)[:10]

    def is_weekly(self, expiry: str) -> bool:
        """True if the expiry is a weekly (not the monthly last-Thursday)."""
        try:
            exp_d = date.fromisoformat(expiry)
            # Last Thursday of the month
            # Go to last day of month and walk back
            last = date(exp_d.year, exp_d.month, monthrange(exp_d.year, exp_d.month)[1])
            while last.weekday() != 3:   # 3 = Thursday
                last -= timedelta(days=1)
            return exp_d != last
        except Exception:
            return False

    # ──────────────────────────────────────────────────────────────────────
    # Option-chain tokens
    # ──────────────────────────────────────────────────────────────────────

    def get_option_chain_tokens(
        self, underlying: str, expiry: str
    ) -> Tuple[List[Dict], List[int]]:
        """Return (chain_list, token_list) for given underlying + expiry."""
        exp_d = date.fromisoformat(expiry)
        chain: List[Dict] = []
        tokens: List[int] = []
        for inst in self._fo_instruments:
            if inst.get("name") != underlying:
                continue
            if inst.get("instrument_type") not in ("CE", "PE"):
                continue
            inst_exp = inst.get("expiry")
            if not inst_exp:
                continue
            if isinstance(inst_exp, str):
                inst_exp = date.fromisoformat(inst_exp)
            if inst_exp != exp_d:
                continue
            token = inst["instrument_token"]
            chain.append({
                "token":    token,
                "symbol":   inst["tradingsymbol"],
                "strike":   float(inst["strike"]),
                "type":     inst["instrument_type"],   # CE or PE
                "lot_size": inst.get("lot_size") or LOT_SIZES.get(underlying, 50),
                "expiry":   expiry,
            })
            tokens.append(token)
        return chain, tokens

    # ──────────────────────────────────────────────────────────────────────
    # Futures tokens
    # ──────────────────────────────────────────────────────────────────────

    def get_futures_tokens(self, underlying: str = "ALL") -> List[Dict]:
        """
        Return nearest-expiry futures for index + top stocks.
        If underlying != "ALL", return only that underlying's futures.
        """
        today = date.today()
        valid_names = set(LOT_SIZES.keys()) | set(TOP_FUTURES)

        raw: List[Dict] = []
        for inst in self._fo_instruments:
            if inst.get("instrument_type") != "FUT":
                continue
            name = inst.get("name", "")
            if underlying != "ALL" and name != underlying:
                continue
            if underlying == "ALL" and name not in valid_names:
                continue
            exp = inst.get("expiry")
            if not exp:
                continue
            exp_d = exp if isinstance(exp, date) else date.fromisoformat(str(exp))
            if exp_d < today:
                continue
            raw.append({
                "token":    inst["instrument_token"],
                "symbol":   inst["tradingsymbol"],
                "name":     name,
                "lot_size": inst.get("lot_size") or LOT_SIZES.get(name, 50),
                "expiry":   exp_d.strftime("%Y-%m-%d"),
            })

        # Sort by name then expiry; keep only nearest expiry per symbol
        raw.sort(key=lambda x: (x["name"], x["expiry"]))
        seen: set[str] = set()
        result: List[Dict] = []
        for f in raw:
            if f["name"] not in seen:
                seen.add(f["name"])
                result.append(f)
        return result

    # ──────────────────────────────────────────────────────────────────────
    # Lookups
    # ──────────────────────────────────────────────────────────────────────

    def get_index_token(self, underlying: str) -> Optional[int]:
        return INDEX_TOKENS.get(underlying)

    def get_lot_size(self, underlying: str) -> int:
        return LOT_SIZES.get(underlying, 50)

    @property
    def vix_token(self) -> int:
        return VIX_TOKEN


# Module-level singleton
instruments_manager = InstrumentsManager()
