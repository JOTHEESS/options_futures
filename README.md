# F&O Dashboard

A live Futures & Options dashboard for Indian markets (NIFTY / BANKNIFTY / FINNIFTY) powered by **Zerodha Kite Connect**, a **FastAPI** WebSocket backend, and a **React** dark-theme frontend.

---

## Stack

| Layer     | Technology                                  |
|-----------|---------------------------------------------|
| Backend   | Python 3.11+, FastAPI, uvicorn, kiteconnect |
| Maths     | scipy / numpy — Black-Scholes IV, Greeks, GEX |
| Live data | Zerodha KiteTicker WebSocket (FULL mode)    |
| Frontend  | React 18, Vite 5, no UI library             |
| Fonts     | IBM Plex Mono (data) + IBM Plex Sans (headers) |
| Theme     | Dark — bg `#060a0f`, calls green, puts red, ATM cyan |

---

## Features

- **Options Chain** — Sensibull-style calls left / strike centre / puts right, 15 rows (ATM ±7), with OI bar, GEX bar, IV, Delta, Bid/Ask
- **Order Flow Panel** — Buy qty, sell qty, net delta, buy/sell pressure bar, OI interpretation
- **Futures Strip** — Horizontal scroll showing all index + top stock futures
- **Summary Bar** — PCR, Net GEX, Gamma Flip, Max Pain, ATM IV, VIX, Net order delta
- **Gamma Panel** — Per-strike GEX bar chart with Gamma Flip & Max Pain markers
- **ML Signal Engine** — 4-metric direction signal (OI delta, order flow, GEX regime, PCR trend)
- **Live updates** — 1-second WebSocket broadcast from backend to all browser tabs

---

## Prerequisites

1. **Zerodha Kite Connect account** — create an app at [kite.trade/connect](https://kite.trade/connect)
2. **Daily access token** — generate via the login flow each morning (or automate with the KiteConnect session helper)
3. **Python 3.11+** and **Node.js 18+**

---

## Setup

### 1. Clone / unzip

```bash
cd fno-dashboard
```

### 2. Backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

#### Configure credentials

Open `backend/config.py` and set your values, **or** export environment variables:

```bash
export KITE_API_KEY="xxxxxxxxxxxxxxx"
export KITE_API_SECRET="xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx"
export KITE_ACCESS_TOKEN="xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx"
```

> **Tip — generate an access token from the CLI:**
> ```python
> from kiteconnect import KiteConnect
> kite = KiteConnect(api_key="YOUR_API_KEY")
> print(kite.login_url())          # open in browser, copy request_token
> data = kite.generate_session("REQUEST_TOKEN", api_secret="YOUR_SECRET")
> print(data["access_token"])      # paste into config.py
> ```

#### Start backend

```bash
python main.py
# Server starts on http://localhost:8000
# WebSocket at  ws://localhost:8000/ws
```

### 3. Frontend

```bash
cd ../frontend
npm install
npm run dev
# Open http://localhost:5173
```

---

## Project Structure

```
fno-dashboard/
├── backend/
│   ├── config.py          ← API keys, lot sizes, market hours
│   ├── requirements.txt
│   ├── calculations.py    ← Black-Scholes IV/Delta/Gamma, GEX, Max Pain, ML signal
│   ├── kite_ws.py         ← KiteTicker WebSocket handler (daemon thread)
│   ├── instruments.py     ← Kite REST: instruments, expiry dates, token lookup
│   └── main.py            ← FastAPI app, broadcast loop, WebSocket endpoint
│
└── frontend/
    ├── index.html
    ├── package.json
    ├── vite.config.js
    └── src/
        ├── main.jsx
        ├── App.jsx              ← Root layout, state management
        ├── index.css            ← Dark theme tokens, global styles
        ├── hooks/
        │   └── useWebSocket.js  ← Reconnecting WebSocket hook
        ├── utils/
        │   └── formatters.js    ← Number/string formatting utilities
        └── components/
            ├── Header.jsx        ← Controls: underlying, expiry, clock, status
            ├── SummaryBar.jsx    ← PCR, GEX, Gamma Flip, Max Pain, VIX…
            ├── OrderFlowPanel.jsx← Buy/sell qty, pressure bar, OI interpretation
            ├── FuturesStrip.jsx  ← Horizontal futures cards
            ├── OptionsChain.jsx  ← Full sensibull-style chain table
            ├── GammaPanel.jsx    ← Per-strike GEX bar chart
            └── MLSignal.jsx      ← Direction signal + 4 chips + history
```

---

## Key Calculations (backend/calculations.py)

| Metric        | Formula |
|---------------|---------|
| IV            | Newton-Raphson inversion of Black-Scholes, bisection fallback |
| Delta (call)  | N(d1) |
| Delta (put)   | N(d1) − 1 |
| Gamma         | N'(d1) / (S σ √T) |
| GEX per strike| Γ × OI × LotSize × Spot² × 0.01 |
| Net GEX       | Σ(Call GEX) − Σ(Put GEX) |
| Gamma Flip    | Linear interpolation across zero-crossing of cumulative GEX |
| Max Pain      | Strike minimising total option-writer payout at settlement |
| PCR (OI)      | Total Put OI / Total Call OI |

### OI Interpretation (4-quadrant)

| OI Change | Price Change | Interpretation  |
|-----------|-------------|-----------------|
| ↑         | ↑           | FRESH LONG      |
| ↑         | ↓           | FRESH SHORT     |
| ↓         | ↑           | SHORT COVER     |
| ↓         | ↓           | LONG UNWIND     |

### ML Signal Chips

| # | Metric          | BULL condition             | BEAR condition              |
|---|-----------------|----------------------------|-----------------------------|
| 1 | OI Delta        | FRESH LONG / SHORT COVER   | FRESH SHORT / LONG UNWIND   |
| 2 | Order Flow      | net buy qty > 0            | net buy qty < 0             |
| 3 | GEX Regime      | Positive GEX               | Negative GEX                |
| 4 | PCR Trend       | PCR rising                 | PCR falling                 |

Signal fires when **≥ 2 chips agree** on the same direction.
Confidence = (agreeing chips / 4) × 100%.

---

## REST Endpoints

| Method | Path                       | Description                       |
|--------|----------------------------|-----------------------------------|
| GET    | `/api/status`              | Server status + market open flag  |
| GET    | `/api/expiries/{underlying}` | Available expiry dates            |

## WebSocket Messages (client → server)

```jsonc
// Change underlying
{ "action": "set_underlying", "underlying": "NIFTY" }

// Change expiry
{ "action": "set_expiry", "expiry": "2024-10-31" }

// Request expiry list
{ "action": "get_expiries", "underlying": "BANKNIFTY" }
```

---

## Lot Sizes (update in config.py if SEBI revises)

| Symbol      | Lot Size |
|-------------|----------|
| NIFTY       | 75       |
| BANKNIFTY   | 30       |
| FINNIFTY    | 40       |
| MIDCPNIFTY  | 75       |

---

## Notes & Limitations

- **Access token expires daily** — you must re-generate each morning before market open.
- **Historical IV Rank** requires storing daily ATM IV; not implemented (shown as `—`).
- **Signal hit/miss** tracking requires a deferred price check; currently shown as `—`.
- Kite's free tier has rate limits; subscriptions to > 3000 tokens require a paid plan.
- The ML signal is rule-based, not a trained model — treat it as a confluence indicator.

---

## Environment Variables (alternative to config.py)

```bash
KITE_API_KEY=...
KITE_API_SECRET=...
KITE_ACCESS_TOKEN=...
```

Set in `.env` (if you add `python-dotenv` load at the top of `config.py`) or export directly in your shell / Docker environment.
