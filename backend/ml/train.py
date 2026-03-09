"""
train.py — Train XGBoost, evaluate, save model.pkl + model_meta.pkl
Run after feature_engineering.py:
    cd backend && python ml/train.py
"""
import os, sys, logging, pickle
import numpy as np
import pandas as pd
import xgboost as xgb
from sklearn.model_selection import TimeSeriesSplit
from sklearn.metrics import accuracy_score, classification_report

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger(__name__)

FEATURES_DIR = os.path.join(os.path.dirname(__file__), "features")
MODEL_PATH   = os.path.join(os.path.dirname(__file__), "model.pkl")
META_PATH    = os.path.join(os.path.dirname(__file__), "model_meta.pkl")

# Must stay in sync with MLSignalEngine.FEATURE_COLS in calculations.py
FEATURE_COLS = [
    "oi_signal", "order_flow_signal", "gex_regime_num",
    "pcr_trend", "pcr", "pcr_change",
]


def run():
    path = os.path.join(FEATURES_DIR, "all_features.csv")
    if not os.path.exists(path):
        log.error("all_features.csv not found — run feature_engineering.py first")
        sys.exit(1)

    df = pd.read_csv(path, index_col=0, parse_dates=True)
    for c in FEATURE_COLS:
        if c not in df.columns:
            df[c] = 0
    X = df[FEATURE_COLS].fillna(0).astype(float)
    y = df["label"].astype(int)

    log.info("Dataset: %d rows  UP=%d (%.0f%%)  DOWN=%d (%.0f%%)",
             len(X), y.sum(), y.mean()*100, (y==0).sum(), (1-y.mean())*100)

    if len(X) < 50:
        log.error("Too few samples (%d) — need at least 50", len(X))
        sys.exit(1)

    params = dict(
        n_estimators     = 300,
        max_depth        = 4,
        learning_rate    = 0.05,
        subsample        = 0.8,
        colsample_bytree = 0.8,
        min_child_weight = 5,
        gamma            = 0.1,
        reg_alpha        = 0.1,
        reg_lambda       = 1.0,
        scale_pos_weight = (y==0).sum() / max(y.sum(), 1),
        use_label_encoder = False,
        eval_metric      = "logloss",
        random_state     = 42,
        n_jobs           = -1,
    )

    # ── TimeSeriesSplit cross-validation (no lookahead) ───────────────────────
    cv_scores = []
    for fold, (tr, val) in enumerate(TimeSeriesSplit(n_splits=5).split(X)):
        m = xgb.XGBClassifier(**params)
        m.fit(X.iloc[tr], y.iloc[tr],
              eval_set=[(X.iloc[val], y.iloc[val])], verbose=False)
        acc = accuracy_score(y.iloc[val], m.predict(X.iloc[val]))
        cv_scores.append(acc)
        log.info("  Fold %d: %.1f%%", fold+1, acc*100)
    log.info("CV mean: %.1f%% ± %.1f%%",
             np.mean(cv_scores)*100, np.std(cv_scores)*100)

    # ── Final model on all data ───────────────────────────────────────────────
    model = xgb.XGBClassifier(**params)
    model.fit(X, y, verbose=False)

    # ── Out-of-sample eval on last 20% ───────────────────────────────────────
    sp    = int(len(X) * 0.8)
    preds = model.predict(X.iloc[sp:])
    oos   = accuracy_score(y.iloc[sp:], preds)
    log.info("\nOOS accuracy (last 20%%): %.1f%%", oos*100)
    log.info("\n%s", classification_report(y.iloc[sp:], preds, target_names=["DOWN","UP"]))

    # ── Feature importance ────────────────────────────────────────────────────
    fi = pd.Series(model.feature_importances_, index=FEATURE_COLS).sort_values(ascending=False)
    log.info("Feature importance:")
    for feat, imp in fi.items():
        log.info("  %-25s %.3f  %s", feat, imp, "█"*int(imp*40))

    # ── Save ──────────────────────────────────────────────────────────────────
    meta = dict(
        feature_cols      = FEATURE_COLS,
        cv_accuracy       = round(float(np.mean(cv_scores)), 4),
        oos_accuracy      = round(float(oos), 4),
        feature_importance = fi.to_dict(),
        trained_on        = pd.Timestamp.now().isoformat(),
        n_samples         = len(X),
        threshold_pct     = 0.001,
    )
    with open(MODEL_PATH, "wb") as f: pickle.dump(model, f)
    with open(META_PATH,  "wb") as f: pickle.dump(meta, f)
    log.info("✅ model.pkl saved → %s", MODEL_PATH)
    log.info("   CV: %.1f%%  OOS: %.1f%%", np.mean(cv_scores)*100, oos*100)


if __name__ == "__main__":
    run()
