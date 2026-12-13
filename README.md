# NIFTY 500 MTF + 15m ORB — Live Auto-Updating Trading Dashboard

A fresh, standalone **Nifty 500 Swing, Intraday & Order-Flow Confluence Engine** (strict `LTP < ₹2,000` default with optional price cap filter) featuring automatic live NSE market data updates.

## Live Dashboard

- **GitHub Pages**: `https://arvinarora-ops.github.io/nse-nifty500-mtf-orb/`
- **Live JSON Feed**: `https://raw.githubusercontent.com/arvinarora-ops/nse-nifty500-mtf-orb/main/mtf_orb_data.json`

## Key Features & Parameters

- **Automatic Live Data Sync**:
  - **GitHub Actions** automatically refreshes NSE market data every **15 minutes during NSE market hours (09:30–15:45 IST, Mon–Fri)** plus post-close settlement at 16:05 IST.
  - The dashboard auto-polls the live feed on page load, every **60 seconds** (with pause/resume toggle), whenever the browser tab regains focus, and on **Force Sync Now**.
  - Also supports **Custom JSON / Google Sheets CSV URL** in the **Feed & Sheets Bridge** tab and optional local live refresh via `python3 server.py`.
- **EMA 9 & EMA 21 Column**: Live numeric EMA 9 and EMA 21 with crossover badge (`9 > 21` / `9 < 21`), spread `%`, and instant timeframe switcher (`15m`, `1H`, `4H`, `Daily`).
- **Multi-Timeframe Trend (15m • 1H • 4H)**: Real 15-minute, Hourly (1H), and 4-Hourly (4H) trend signals computed from live Yahoo Finance intraday bars, plus Daily + Weekly MTF context.
- **15m ORB (09:15–09:30 IST)**: Exact opening range High/Low, breakout/breakdown alerts, and relative volume (`RVOL`).
- **Volume / Order Flow (Buy & Sell)**: Session Buy Volume, Sell Volume, and Net Order-Flow Delta computed from 5-minute intraday Bulk Volume Classification (CLV + directional delta).
- **% of Buyers / Sellers**: Dedicated visual buyer/seller split bar, exact percentage readout, and dominance bias (`STRONG BUYERS`, `BUYERS EDGE`, `BALANCED`, `SELLERS EDGE`, `STRONG SELLERS`).
- **Dhan Risk Position Sizing**: Dynamic `Capital (₹)` & `Risk %` calculator with per-stock Entry, Stop-Loss, Target 1 (1:2), Target 2 (1:3), Quantity, and Capital Deployed.
- **Interactive Multi-Timeframe Chart Modal**: Candlestick + Volume + EMA 9 / EMA 21 + 15m ORB High/Low levels across 15m, 1H, and 4H.

## Local Live Mode (Optional)

```bash
python3 server.py
```

Opens locally on `http://localhost:8766` with instant `/api/sync` Yahoo Finance refresh.
