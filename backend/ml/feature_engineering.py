"""
feature_engineering.py
Builds one feature row per 5-min candle.
Features match EXACTLY what main.py passes to ml.generate():
  oi_interpretation → oi_signal (numeric)
  net_order_delta   → order_flow_signal (-1/+1)
  gex_regime        → gex_regime_num (-1/+1)
  pcr               → pcr, pcr_trend, pcr_change

Run after fetch_historical.py:
    cd backend && python ml/feature_engineering.py
"""
import os, logging
import numpy as np
import pandas as pd

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger(__name__)

SYMBOLS      = ["NIFTY", "BANKNIFTY", "FINNIFTY"]
DATA_DIR     = os.path.join(os.path.dirname(__file__), "data")
FEATURES_DIR = os.path.join(os.path.dirname(__file__), "features")
THRESHOLD    = 0.001   # 0.1% — matches config in calculations.py
os.makedirs(FEATURES_DIR, exist_ok=True)


def _oi_signal(oi_chg, price_chg):
    """Same logic as interpret_oi_change() but returns int."""
    if oi_chg > 0 and price_chg > 0:  return  2   # FRESH LONG
    if oi_chg < 0 and price_chg > 0:  return  1   # SHORT COVER
    if oi_chg < 0 and price_chg < 0:  return -1   # LONG UNWIND
    return -2                                       # FRESH SHORT


def _pcr_trend(buf, w=3):
    if len(buf) < w: return 0
    s = buf[-1] - buf[-w]
    return 1 if s > 0.01 else (-1 if s < -0.01 else 0)


def build(sym):
    sf_path  = os.path.join(DATA_DIR, f"{sym}_spot_futures.csv")
    opt_path = os.path.join(DATA_DIR, f"{sym}_options.csv")

    if not os.path.exists(sf_path):
        log.error("Missing %s — run fetch_historical.py first", sf_path)
        return None

    sf = pd.read_csv(sf_path, index_col=0, parse_dates=True).sort_index()
    sf = sf.between_time("09:15", "15:25")

    opt = pd.DataFrame()
    if os.path.exists(opt_path):
        opt = pd.read_csv(opt_path, index_col=0, parse_dates=True).sort_index()
        opt = opt.between_time("09:15", "15:25")

    spot_col = "spot_close" if "spot_close" in sf.columns else "fut_close"
    pcr_buf  = []
    rows     = []

    for ts, row in sf.iterrows():
        spot = row.get(spot_col, 0)
        if not spot or pd.isna(spot):
            continue

        # ── futures OI signal (same as main.py interpret_oi_change call) ──
        fut_oi      = row.get("fut_oi",    0) or 0
        fut_oi_prev = sf["fut_oi"].shift(1).loc[ts] if "fut_oi" in sf.columns else fut_oi
        oi_chg      = fut_oi - (fut_oi_prev or fut_oi)
        price_chg   = (row.get("fut_close", spot) or spot) - (row.get("fut_open", spot) or spot)
        oi_sig      = _oi_signal(oi_chg, price_chg)

        # ── options aggregates ─────────────────────────────────────────────
        call_oi = put_oi = call_vol = put_vol = 0
        if not opt.empty:
            sl = opt[(opt.index >= ts - pd.Timedelta("2min")) &
                     (opt.index <= ts + pd.Timedelta("2min"))]
            if not sl.empty and "type" in sl.columns:
                ce = sl[sl["type"] == "CE"]
                pe = sl[sl["type"] == "PE"]
                call_oi  = ce["oi"].sum()     if "oi"     in ce.columns else 0
                put_oi   = pe["oi"].sum()     if "oi"     in pe.columns else 0
                call_vol = ce["volume"].sum() if "volume" in ce.columns else 0
                put_vol  = pe["volume"].sum() if "volume" in pe.columns else 0

        pcr        = put_oi / call_oi if call_oi else 1.0
        prev_pcr   = pcr_buf[-1] if pcr_buf else pcr
        pcr_change = pcr - prev_pcr
        pcr_buf.append(pcr)

        # ── gex regime proxy (call_oi > put_oi = positive) ────────────────
        gex_regime_num = 1 if call_oi >= put_oi else -1

        # ── order flow proxy (volume skew used for historical data) ───────
        of_signal = 1 if call_vol >= put_vol else -1

        rows.append({
            "timestamp":         ts,
            "symbol":            sym,
            "spot":              spot,
            # features (must match MLSignalEngine.FEATURE_COLS)
            "oi_signal":         oi_sig,
            "order_flow_signal": of_signal,
            "gex_regime_num":    gex_regime_num,
            "pcr_trend":         _pcr_trend(pcr_buf),
            "pcr":               round(pcr, 4),
            "pcr_change":        round(pcr_change, 4),
        })

    if not rows:
        log.warning("No rows built for %s", sym)
        return None

    df = pd.DataFrame(rows).set_index("timestamp")

    # ── label: did spot move > 0.1% in next candle? ───────────────────────
    future = df["spot"].shift(-1)
    move   = (future - df["spot"]) / df["spot"]
    df["label"]    = np.where(move > THRESHOLD, 1, np.where(move < -THRESHOLD, 0, np.nan))
    df["pct_move"] = move
    df = df.dropna(subset=["label"])
    df["label"] = df["label"].astype(int)

    path = os.path.join(FEATURES_DIR, f"{sym}_features.csv")
    df.to_csv(path)
    log.info("✅ %s: %d rows  UP=%d  DOWN=%d → %s",
             sym, len(df), df["label"].sum(), (df["label"]==0).sum(), path)
    return df


def run():
    dfs = [build(s) for s in SYMBOLS]
    dfs = [d for d in dfs if d is not None]
    if not dfs:
        log.error("No features built for any symbol")
        return
    combined = pd.concat(dfs)
    combined.to_csv(os.path.join(FEATURES_DIR, "all_features.csv"))
    log.info("✅ combined: %d rows → all_features.csv", len(combined))


if __name__ == "__main__":
    run()
