"""
fetch_historical.py
Pulls 1 week of 5-min OHLCV + OI from Kite for NIFTY, BANKNIFTY, FINNIFTY.
Uses the same KITE_API_KEY / KITE_ACCESS_TOKEN from config.py.

Run once before training:
    cd backend && python ml/fetch_historical.py
"""
import os, sys, logging
import pandas as pd
from datetime import date, timedelta
from kiteconnect import KiteConnect

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import KITE_API_KEY, KITE_ACCESS_TOKEN

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger(__name__)

kite = KiteConnect(api_key=KITE_API_KEY)
kite.set_access_token(KITE_ACCESS_TOKEN)

SYMBOLS   = ["NIFTY", "BANKNIFTY", "FINNIFTY", "RELIANCE"]
DAYS_BACK = 7
DATA_DIR  = os.path.join(os.path.dirname(__file__), "data")
os.makedirs(DATA_DIR, exist_ok=True)

SPOT_MAP  = {
    "NIFTY":     "NIFTY 50",
    "BANKNIFTY": "NIFTY BANK",
    "FINNIFTY":  "NIFTY FIN SERVICE",
    "RELIANCE":  "RELIANCE",
}


def _fetch(token, from_d, to_d):
    try:
        rows = kite.historical_data(token, from_d, to_d, "5minute", oi=True)
        df   = pd.DataFrame(rows)
        if df.empty:
            return df
        df["date"] = pd.to_datetime(df["date"])
        return df.set_index("date")
    except Exception as e:
        log.error("Token %s: %s", token, e)
        return pd.DataFrame()


def run():
    end   = date.today() - timedelta(days=1)
    start = end - timedelta(days=DAYS_BACK)
    from_d, to_d = start.strftime("%Y-%m-%d"), end.strftime("%Y-%m-%d")
    log.info("Fetching %s → %s", from_d, to_d)

    nfo = kite.instruments("NFO")
    nse = kite.instruments("NSE")

    for sym in SYMBOLS:
        log.info("── %s ──", sym)

        # ── spot ──────────────────────────────────────────────────────────────
        st  = next((i["instrument_token"] for i in nse if i["tradingsymbol"] == SPOT_MAP[sym]), None)
        sdf = pd.DataFrame()
        if st:
            sdf = _fetch(st, from_d, to_d)
            if not sdf.empty:
                sdf.columns = [f"spot_{c}" for c in sdf.columns]

        # ── near-month futures ────────────────────────────────────────────────
        expiries = sorted({i["expiry"] for i in nfo
                           if i["name"] == sym and i["instrument_type"] == "FUT" and i["expiry"]})
        fdf = pd.DataFrame()
        if expiries:
            ft = next((i["instrument_token"] for i in nfo
                       if i["name"] == sym and i["instrument_type"] == "FUT"
                       and i["expiry"] == expiries[0]), None)
            if ft:
                fdf = _fetch(ft, from_d, to_d)
                if not fdf.empty:
                    fdf.columns = [f"fut_{c}" for c in fdf.columns]

        combined = pd.concat([sdf, fdf], axis=1)
        combined.to_csv(os.path.join(DATA_DIR, f"{sym}_spot_futures.csv"))
        log.info("  spot+futures: %d rows", len(combined))

        # ── options — ATM ± 5 strikes, near expiry ────────────────────────────
        spot_price = float(sdf["spot_close"].dropna().iloc[-1]) \
                     if "spot_close" in sdf.columns and not sdf.empty else 0
        if not spot_price or not expiries:
            continue

        near = expiries[0]
        strikes = sorted({i["strike"] for i in nfo
                          if i["name"] == sym and i["instrument_type"] in ("CE","PE")
                          and i["expiry"] == near})
        atm     = min(strikes, key=lambda x: abs(x - spot_price))
        idx     = strikes.index(atm)
        sel     = strikes[max(0, idx-20): idx+21]

        opt_dfs = []
        for strike in sel:
            for itype in ("CE", "PE"):
                tok = next((i["instrument_token"] for i in nfo
                            if i["name"] == sym and i["strike"] == strike
                            and i["instrument_type"] == itype and i["expiry"] == near), None)
                if tok:
                    df = _fetch(tok, from_d, to_d)
                    if not df.empty:
                        df["strike"] = strike
                        df["type"]   = itype
                        opt_dfs.append(df)

        if opt_dfs:
            pd.concat(opt_dfs).to_csv(os.path.join(DATA_DIR, f"{sym}_options.csv"))
            log.info("  options: %d rows", sum(len(d) for d in opt_dfs))

    log.info("✅ fetch complete")


if __name__ == "__main__":
    run()
