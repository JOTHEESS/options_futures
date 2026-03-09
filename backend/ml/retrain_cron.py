"""
retrain_cron.py — Nightly retrain at 4:00 PM after market close.

Add to crontab (run: crontab -e):
    0 16 * * 1-5 /home/clouduser/fno-dashboard/fno-dashboard/backend/venv/bin/python \
                 /home/clouduser/fno-dashboard/fno-dashboard/backend/ml/retrain_cron.py
"""
import os, sys, logging
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

logging.basicConfig(
    level   = logging.INFO,
    format  = "%(asctime)s %(levelname)s %(message)s",
    handlers= [
        logging.FileHandler(os.path.join(os.path.dirname(__file__), "retrain.log")),
        logging.StreamHandler(),
    ]
)
log = logging.getLogger(__name__)


def run():
    log.info("=" * 55)
    log.info("Nightly retrain started: %s", datetime.now())
    log.info("=" * 55)

    try:
        log.info("Step 1/3 — fetching historical data...")
        from ml.fetch_historical import run as fetch
        fetch()
    except Exception as e:
        log.error("Fetch failed: %s", e); return False

    try:
        log.info("Step 2/3 — building features...")
        from ml.feature_engineering import run as features
        features()
    except Exception as e:
        log.error("Feature engineering failed: %s", e); return False

    try:
        log.info("Step 3/3 — training model...")
        from ml.train import run as train
        train()
    except Exception as e:
        log.error("Training failed: %s", e); return False

    # Hot-swap model without server restart
    try:
        from calculations import MLSignalEngine
        # The ml singleton in main.py is the live one
        # We import main's ml instance and call reload_model()
        import importlib, main as main_module
        main_module.ml.reload_model()
        log.info("✅ Live model hot-swapped")
    except Exception as e:
        log.warning("Hot-swap failed (%s) — restart server to pick up new model", e)

    log.info("✅ Retrain complete: %s", datetime.now())
    return True


if __name__ == "__main__":
    sys.exit(0 if run() else 1)
