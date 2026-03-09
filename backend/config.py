# ──────────────────────────────────────────────────────────────────────────────
# config.py  –  F&O Dashboard configuration
# ──────────────────────────────────────────────────────────────────────────────
# 1. Generate an access token daily via Kite login flow or use kiteconnect CLI.
# 2. Paste your values below (or export as environment variables and read them).
# ──────────────────────────────────────────────────────────────────────────────

import os

KITE_API_KEY     = os.getenv("KITE_API_KEY",     "azduukzqsfnpvdw7")
KITE_API_SECRET  = os.getenv("KITE_API_SECRET",  "0vqhqgoyrfu23e233wfu06gdk4c8wnc0")
KITE_ACCESS_TOKEN = os.getenv("KITE_ACCESS_TOKEN", "PGeaugtV7op8UGKVhjuOQn4TxnNKW4Dm")

# Risk-free rate (approximate RBI repo rate)
RISK_FREE_RATE = 0.065

# Current NSE F&O lot sizes (update whenever SEBI revises them)
LOT_SIZES: dict[str, int] = {
    "NIFTY":      75,
    "BANKNIFTY":  30,
    "FINNIFTY":   40,
    "MIDCPNIFTY": 75,
    "RELIANCE":   250,
}

# NSE index instrument tokens (used for spot LTP subscription)
INDEX_TOKENS: dict[str, int] = {
    "NIFTY":     256265,
    "BANKNIFTY": 260105,
    "FINNIFTY":  257801,
    "RELIANCE":  738561,
}

# India VIX token (NSE)
VIX_TOKEN = 264969

# Top stock futures to show in the futures strip
TOP_FUTURES = [
    "RELIANCE", "TCS", "HDFCBANK", "INFY", "ICICIBANK",
    "HINDUNILVR", "ITC", "SBIN", "BHARTIARTL", "KOTAKBANK",
    "AXISBANK", "LT", "BAJFINANCE", "WIPRO", "ONGC",
]

NSE_FO_EXCHANGE = "NFO"
NSE_EXCHANGE    = "NSE"

# FastAPI server
HOST = "0.0.0.0"
PORT = 6969

# Market hours (IST, 24-h)
MARKET_OPEN_HOUR    = 9
MARKET_OPEN_MINUTE  = 15
MARKET_CLOSE_HOUR   = 15
MARKET_CLOSE_MINUTE = 30
