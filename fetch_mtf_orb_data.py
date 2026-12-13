#!/usr/bin/env python3
"""
Nifty 500 MTF (15m / 1H / 4H / Daily / Weekly) + 15m ORB + EMA 9/21 + Order Flow Fetcher.

Zero external dependencies (Python 3 standard library only).
Pulls live Yahoo Finance intraday (5m -> resampled 15m, 60m -> resampled 4H) and
daily/weekly OHLCV data for Nifty 500 (^CRSLDX), Nifty 50 (^NSEI), and a curated
liquid Nifty 500 universe, computing:
  - Live LTP, Day Change %, Day Open/High/Low
  - EMA 9 & EMA 21 on 15m, 1H, 4H, and Daily timeframes + crossover & spread %
  - Multi-Timeframe (MTF) Trends: 15-Minute, Hourly (1H), 4-Hourly (4H), Daily, Weekly
  - 15m Opening Range Breakout (09:15-09:30 IST High/Low, breakout state, RVOL)
  - Intraday Volume / Order Flow: Buy Volume, Sell Volume, Net Delta (from 5m bar delta)
  - % of Buyers vs % of Sellers + dominance classification
  - 8-Factor Confluence Score + Swing/Intraday Entry, Stop-Loss, T1, T2 levels
  - Compact 15m & 1H OHLCV series for interactive Candlestick + EMA 9/21 + ORB charts
"""

import concurrent.futures
import datetime
import json
import math
import os
import socket
import sys
import time
import urllib.parse
import urllib.request

socket.setdefaulttimeout(10)

IST = datetime.timezone(datetime.timedelta(hours=5, minutes=30))
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

# Curated liquid Nifty 500 universe (includes all stocks from the original Gemini
# Nifty 500 MTF + 15m ORB dashboard plus broad liquid Nifty 500 names under ₹2,000)
UNIVERSE = [
    # Original dashboard core symbols
    ("SUZLON.NS", "Suzlon Energy", "Renewables"),
    ("ANGELONE.NS", "Angel One", "Capital Markets"),
    ("DEEPAKFERT.NS", "Deepak Fertilisers", "Chemicals"),
    ("KALYANKJIL.NS", "Kalyan Jewellers", "Consumer Disc."),
    ("MAXHEALTH.NS", "Max Healthcare", "Healthcare"),
    ("BEL.NS", "Bharat Electronics", "Defence"),
    ("BHEL.NS", "Bharat Heavy Electricals", "Capital Goods"),
    ("SAIL.NS", "Steel Authority of India", "Metals"),
    ("ETERNAL.NS", "Eternal (Zomato)", "Consumer Tech"),
    ("TATASTEEL.NS", "Tata Steel", "Metals"),
    ("LAURUSLABS.NS", "Laurus Labs", "Pharma"),
    ("ACE.NS", "Action Construction Equip.", "Capital Goods"),
    ("HINDALCO.NS", "Hindalco Industries", "Metals"),
    ("NMDC.NS", "NMDC", "Mining"),
    ("CDSL.NS", "Central Depository Services", "Capital Markets"),
    ("BANKINDIA.NS", "Bank of India", "PSU Banking"),
    ("JUBLFOOD.NS", "Jubilant FoodWorks", "QSR"),
    ("PFC.NS", "Power Finance Corp", "Power Finance"),
    ("ADANIPORTS.NS", "Adani Ports & SEZ", "Infrastructure"),
    ("TATAPOWER.NS", "Tata Power", "Power"),
    ("RECLTD.NS", "REC Limited", "Power Finance"),
    ("GODFRYPHLP.NS", "Godfrey Phillips", "FMCG"),
    ("CANBK.NS", "Canara Bank", "PSU Banking"),
    ("APLAPOLLO.NS", "APL Apollo Tubes", "Metals & Tubes"),
    ("NHPC.NS", "NHPC", "Power"),
    ("M&M.NS", "Mahindra & Mahindra", "Automobiles"),
    ("SBIN.NS", "State Bank of India", "PSU Banking"),
    ("COALINDIA.NS", "Coal India", "Mining"),
    ("PERSISTENT.NS", "Persistent Systems", "IT Services"),
    ("ICICIBANK.NS", "ICICI Bank", "Banking"),
    ("NTPC.NS", "NTPC", "Power"),
    ("RELIANCE.NS", "Reliance Industries", "Energy & Telecom"),
    # Banking & PSU Banking
    ("HDFCBANK.NS", "HDFC Bank", "Banking"),
    ("AXISBANK.NS", "Axis Bank", "Banking"),
    ("KOTAKBANK.NS", "Kotak Mahindra Bank", "Banking"),
    ("INDUSINDBK.NS", "IndusInd Bank", "Banking"),
    ("FEDERALBNK.NS", "Federal Bank", "Banking"),
    ("IDFCFIRSTB.NS", "IDFC First Bank", "Banking"),
    ("AUBANK.NS", "AU Small Finance Bank", "Banking"),
    ("BANDHANBNK.NS", "Bandhan Bank", "Banking"),
    ("RBLBANK.NS", "RBL Bank", "Banking"),
    ("BANKBARODA.NS", "Bank of Baroda", "PSU Banking"),
    ("PNB.NS", "Punjab National Bank", "PSU Banking"),
    ("UNIONBANK.NS", "Union Bank of India", "PSU Banking"),
    ("INDIANB.NS", "Indian Bank", "PSU Banking"),
    ("IOB.NS", "Indian Overseas Bank", "PSU Banking"),
    # Financial Services & Capital Markets
    ("JIOFIN.NS", "Jio Financial Services", "Financial Services"),
    ("SHRIRAMFIN.NS", "Shriram Finance", "Financial Services"),
    ("CHOLAFIN.NS", "Cholamandalam Inv & Fin", "Financial Services"),
    ("HDFCLIFE.NS", "HDFC Life Insurance", "Financial Services"),
    ("SBILIFE.NS", "SBI Life Insurance", "Financial Services"),
    ("ICICIPRULI.NS", "ICICI Prudential Life", "Financial Services"),
    ("ICICIGI.NS", "ICICI Lombard General", "Financial Services"),
    ("SBICARD.NS", "SBI Cards", "Financial Services"),
    ("LICI.NS", "LIC of India", "Financial Services"),
    ("LTF.NS", "L&T Finance", "Financial Services"),
    ("ABCAPITAL.NS", "Aditya Birla Capital", "Financial Services"),
    ("MANAPPURAM.NS", "Manappuram Finance", "Financial Services"),
    ("PNBHOUSING.NS", "PNB Housing Finance", "Financial Services"),
    ("POONAWALLA.NS", "Poonawalla Fincorp", "Financial Services"),
    ("IEX.NS", "Indian Energy Exchange", "Capital Markets"),
    ("HUDCO.NS", "HUDCO", "Power Finance"),
    ("IREDA.NS", "IREDA", "Renewables"),
    ("IRFC.NS", "Indian Railway Finance", "Railways"),
    # Defence, Railways & Capital Goods
    ("RVNL.NS", "Rail Vikas Nigam", "Railways"),
    ("IRCTC.NS", "IRCTC", "Railways"),
    ("NBCC.NS", "NBCC (India)", "Infrastructure"),
    ("BDL.NS", "Bharat Dynamics", "Defence"),
    ("COCHINSHIP.NS", "Cochin Shipyard", "Defence"),
    ("CGPOWER.NS", "CG Power & Industrial", "Capital Goods"),
    ("CROMPTON.NS", "Crompton Greaves Cons.", "Consumer Durables"),
    ("HAVELLS.NS", "Havells India", "Consumer Durables"),
    ("VOLTAS.NS", "Voltas", "Consumer Durables"),
    ("EXIDEIND.NS", "Exide Industries", "Automobiles"),
    # Energy, Power & Oil/Gas
    ("ONGC.NS", "ONGC", "Energy & Telecom"),
    ("BPCL.NS", "Bharat Petroleum", "Energy & Telecom"),
    ("IOC.NS", "Indian Oil Corp", "Energy & Telecom"),
    ("GAIL.NS", "GAIL (India)", "Energy & Telecom"),
    ("POWERGRID.NS", "Power Grid Corp", "Power"),
    ("ADANIPOWER.NS", "Adani Power", "Power"),
    ("ADANIGREEN.NS", "Adani Green Energy", "Renewables"),
    ("PETRONET.NS", "Petronet LNG", "Energy & Telecom"),
    ("IGL.NS", "Indraprastha Gas", "Energy & Telecom"),
    ("TORNTPOWER.NS", "Torrent Power", "Power"),
    ("SJVN.NS", "SJVN", "Renewables"),
    # Metals & Mining
    ("JSWSTEEL.NS", "JSW Steel", "Metals"),
    ("JINDALSTEL.NS", "Jindal Steel & Power", "Metals"),
    ("VEDL.NS", "Vedanta", "Metals"),
    ("NATIONALUM.NS", "NALCO", "Metals"),
    ("HINDCOPPER.NS", "Hindustan Copper", "Metals"),
    # IT Services & Consumer Tech
    ("INFY.NS", "Infosys", "IT Services"),
    ("WIPRO.NS", "Wipro", "IT Services"),
    ("HCLTECH.NS", "HCL Technologies", "IT Services"),
    ("TECHM.NS", "Tech Mahindra", "IT Services"),
    ("KPITTECH.NS", "KPIT Technologies", "IT Services"),
    ("BSOFT.NS", "Birlasoft", "IT Services"),
    ("PAYTM.NS", "One97 Comm. (Paytm)", "Consumer Tech"),
    ("POLICYBZR.NS", "PB Fintech", "Consumer Tech"),
    ("NYKAA.NS", "FSN E-Commerce (Nykaa)", "Consumer Tech"),
    ("DELHIVERY.NS", "Delhivery", "Logistics"),
    # Pharma & Healthcare
    ("SUNPHARMA.NS", "Sun Pharmaceutical", "Pharma"),
    ("CIPLA.NS", "Cipla", "Pharma"),
    ("DRREDDY.NS", "Dr. Reddy's Labs", "Pharma"),
    ("AUROPHARMA.NS", "Aurobindo Pharma", "Pharma"),
    ("BIOCON.NS", "Biocon", "Pharma"),
    ("ZYDUSLIFE.NS", "Zydus Lifesciences", "Pharma"),
    ("FORTIS.NS", "Fortis Healthcare", "Healthcare"),
    # Auto, Infra, Telecom, FMCG, Realty, Chemicals
    ("TMPV.NS", "Tata Motors Passenger", "Automobiles"),
    ("ASHOKLEY.NS", "Ashok Leyland", "Automobiles"),
    ("MOTHERSON.NS", "Samvardhana Motherson", "Automobiles"),
    ("SONACOMS.NS", "Sona BLW Precision", "Automobiles"),
    ("BHARTIARTL.NS", "Bharti Airtel", "Energy & Telecom"),
    ("INDUSTOWER.NS", "Indus Towers", "Energy & Telecom"),
    ("ITC.NS", "ITC", "FMCG"),
    ("DABUR.NS", "Dabur India", "FMCG"),
    ("MARICO.NS", "Marico", "FMCG"),
    ("GODREJCP.NS", "Godrej Consumer", "FMCG"),
    ("TATACONSUM.NS", "Tata Consumer Products", "FMCG"),
    ("VBL.NS", "Varun Beverages", "FMCG"),
    ("DLF.NS", "DLF", "Realty"),
    ("LODHA.NS", "Macrotech Developers", "Realty"),
    ("GMRAIRPORT.NS", "GMR Airports", "Infrastructure"),
    ("TATACHEM.NS", "Tata Chemicals", "Chemicals"),
    ("UPL.NS", "UPL", "Chemicals"),
]


def fetch_yahoo_chart(symbol, interval, range_str, retries=2):
    encoded = urllib.parse.quote(symbol, safe="")
    url = (
        f"https://query1.finance.yahoo.com/v8/finance/chart/{encoded}"
        f"?interval={interval}&range={range_str}&includePrePost=false"
    )
    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(
                url,
                headers={
                    "User-Agent": USER_AGENT,
                    "Accept": "application/json",
                },
            )
            with urllib.request.urlopen(req, timeout=9) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            res = data.get("chart", {}).get("result")
            if not res:
                return None
            return res[0]
        except Exception:
            if attempt < retries:
                time.sleep(0.35 * (attempt + 1))
    return None


def parse_bars(chart_obj):
    if not chart_obj:
        return []
    ts_list = chart_obj.get("timestamp") or []
    quote = (chart_obj.get("indicators", {}).get("quote") or [{}])[0]
    opens = quote.get("open") or []
    highs = quote.get("high") or []
    lows = quote.get("low") or []
    closes = quote.get("close") or []
    vols = quote.get("volume") or []

    bars = []
    for i, ts in enumerate(ts_list):
        if i >= len(closes):
            break
        o = opens[i] if i < len(opens) else None
        h = highs[i] if i < len(highs) else None
        l = lows[i] if i < len(lows) else None
        c = closes[i]
        v = vols[i] if i < len(vols) else 0
        if c is None:
            continue
        o = c if o is None else o
        h = max(o, c) if h is None else h
        l = min(o, c) if l is None else l
        v = 0 if v is None else max(0, int(v))
        bars.append({"t": int(ts), "o": float(o), "h": float(h), "l": float(l), "c": float(c), "v": v})
    return bars


def calc_ema_series(values, period):
    if not values:
        return []
    k = 2.0 / (period + 1)
    out = [float(values[0])]
    for val in values[1:]:
        out.append(float(val) * k + out[-1] * (1.0 - k))
    return out


def calc_rsi(closes, period=14):
    if len(closes) < period + 1:
        return 50.0
    gains = []
    losses = []
    for i in range(1, len(closes)):
        diff = closes[i] - closes[i - 1]
        gains.append(max(diff, 0.0))
        losses.append(max(-diff, 0.0))
    avg_gain = sum(gains[:period]) / period
    avg_loss = sum(losses[:period]) / period
    for i in range(period, len(gains)):
        avg_gain = (avg_gain * (period - 1) + gains[i]) / period
        avg_loss = (avg_loss * (period - 1) + losses[i]) / period
    if avg_loss == 0:
        return 100.0
    rs = avg_gain / avg_loss
    return round(100.0 - (100.0 / (1.0 + rs)), 1)


def calc_atr(bars, period=14):
    if len(bars) < 2:
        return 0.0
    trs = []
    for i in range(1, len(bars)):
        h = bars[i]["h"]
        l = bars[i]["l"]
        pc = bars[i - 1]["c"]
        trs.append(max(h - l, abs(h - pc), abs(l - pc)))
    if not trs:
        return 0.0
    if len(trs) <= period:
        return sum(trs) / len(trs)
    atr = sum(trs[:period]) / period
    for tr in trs[period:]:
        atr = (atr * (period - 1) + tr) / period
    return atr


def resample_to_15m(bars_5m):
    """Aggregate 5m IST bars into exact 15m NSE candles (09:15, 09:30, 09:45...)."""
    buckets = {}
    order = []
    for b in bars_5m:
        dt = datetime.datetime.fromtimestamp(b["t"], IST)
        # Align to 15-minute slots starting at :00, :15, :30, :45
        slot_min = (dt.minute // 15) * 15
        slot_dt = dt.replace(minute=slot_min, second=0, microsecond=0)
        key = int(slot_dt.timestamp())
        if key not in buckets:
            buckets[key] = {
                "t": key,
                "o": b["o"],
                "h": b["h"],
                "l": b["l"],
                "c": b["c"],
                "v": b["v"],
            }
            order.append(key)
        else:
            cur = buckets[key]
            cur["h"] = max(cur["h"], b["h"])
            cur["l"] = min(cur["l"], b["l"])
            cur["c"] = b["c"]
            cur["v"] += b["v"]
    return [buckets[k] for k in order]


def resample_to_4h(bars_60m):
    """
    Aggregate NSE 60m bars into authentic 4-hour trading-session candles.
    NSE session runs 09:15-15:30 IST (7 hourly bars):
      Block A: 09:15-13:15 (first 4 hourly bars of the day)
      Block B: 13:15-15:30 (remaining hourly bars of the day)
    """
    buckets = {}
    order = []
    for b in bars_60m:
        dt = datetime.datetime.fromtimestamp(b["t"], IST)
        block = 0 if (dt.hour < 13 or (dt.hour == 13 and dt.minute < 15)) else 1
        key = (dt.date().isoformat(), block)
        if key not in buckets:
            buckets[key] = {
                "t": b["t"],
                "o": b["o"],
                "h": b["h"],
                "l": b["l"],
                "c": b["c"],
                "v": b["v"],
            }
            order.append(key)
        else:
            cur = buckets[key]
            cur["h"] = max(cur["h"], b["h"])
            cur["l"] = min(cur["l"], b["l"])
            cur["c"] = b["c"]
            cur["v"] += b["v"]
    return [buckets[k] for k in order]


def resample_to_weekly(bars_daily):
    buckets = {}
    order = []
    for b in bars_daily:
        dt = datetime.datetime.fromtimestamp(b["t"], IST)
        iso = dt.isocalendar()
        key = (iso[0], iso[1])
        if key not in buckets:
            buckets[key] = {
                "t": b["t"],
                "o": b["o"],
                "h": b["h"],
                "l": b["l"],
                "c": b["c"],
                "v": b["v"],
            }
            order.append(key)
        else:
            cur = buckets[key]
            cur["h"] = max(cur["h"], b["h"])
            cur["l"] = min(cur["l"], b["l"])
            cur["c"] = b["c"]
            cur["v"] += b["v"]
    return [buckets[k] for k in order]


def evaluate_tf_trend(bars):
    """Compute EMA 9, EMA 21, spread %, and BULL / BEAR / NEUT trend for a timeframe."""
    if not bars:
        return {
            "trend": "NEUT",
            "ema9": 0.0,
            "ema21": 0.0,
            "spreadPct": 0.0,
            "priceVsEma9": 0.0,
            "slope9": 0.0,
        }
    closes = [b["c"] for b in bars]
    e9 = calc_ema_series(closes, 9)
    e21 = calc_ema_series(closes, 21)
    c = closes[-1]
    cur9 = e9[-1]
    cur21 = e21[-1]
    prev9 = e9[-2] if len(e9) >= 2 else cur9
    spread_pct = ((cur9 - cur21) / cur21 * 100.0) if cur21 else 0.0
    price_vs_9 = ((c - cur9) / cur9 * 100.0) if cur9 else 0.0
    slope9 = ((cur9 - prev9) / prev9 * 100.0) if prev9 else 0.0

    # Strict trend classification:
    # BULL: Close > EMA 21 and EMA 9 > EMA 21 (or strong close above both with rising EMA 9)
    # BEAR: Close < EMA 21 and EMA 9 < EMA 21 (or weak close below both with falling EMA 9)
    if c > cur21 and cur9 > cur21:
        trend = "BULL"
    elif c < cur21 and cur9 < cur21:
        trend = "BEAR"
    elif c > cur9 and cur9 >= cur21 * 0.999 and slope9 > 0:
        trend = "BULL"
    elif c < cur9 and cur9 <= cur21 * 1.001 and slope9 < 0:
        trend = "BEAR"
    else:
        trend = "NEUT"

    return {
        "trend": trend,
        "ema9": round(cur9, 2),
        "ema21": round(cur21, 2),
        "spreadPct": round(spread_pct, 2),
        "priceVsEma9": round(price_vs_9, 2),
        "slope9": round(slope9, 3),
    }


def compute_order_flow(intraday_bars, fallback_day_bar=None):
    """
    Estimate Buy Volume, Sell Volume, Net Order-Flow Delta, and Buyer/Seller %
    from latest-session 5m (or 15m) intraday OHLCV bars via Bulk Volume Classification
    combined with candle directional weighting.
    """
    if not intraday_bars:
        if fallback_day_bar and fallback_day_bar["v"] > 0:
            rng = fallback_day_bar["h"] - fallback_day_bar["l"]
            pos = ((fallback_day_bar["c"] - fallback_day_bar["l"]) / rng) if rng > 0 else 0.5
            buy_ratio = max(0.08, min(0.92, 0.7 * pos + 0.3 * (1.0 if fallback_day_bar["c"] >= fallback_day_bar["o"] else 0.0)))
            tot = int(fallback_day_bar["v"])
            bv = int(round(tot * buy_ratio))
            sv = tot - bv
            bp = round(buy_ratio * 100.0, 1)
            return {
                "buyVol": bv,
                "sellVol": sv,
                "totalVol": tot,
                "netDelta": bv - sv,
                "buyerPct": bp,
                "sellerPct": round(100.0 - bp, 1),
                "barsUsed": 1,
            }
        return {
            "buyVol": 0,
            "sellVol": 0,
            "totalVol": 0,
            "netDelta": 0,
            "buyerPct": 50.0,
            "sellerPct": 50.0,
            "barsUsed": 0,
        }

    # Filter to latest trading session (IST date)
    last_date = datetime.datetime.fromtimestamp(intraday_bars[-1]["t"], IST).date()
    session_bars = [
        b for b in intraday_bars
        if datetime.datetime.fromtimestamp(b["t"], IST).date() == last_date
    ]

    buy_vol = 0.0
    sell_vol = 0.0
    prev_c = session_bars[0]["o"]

    for b in session_bars:
        v = b["v"]
        if v <= 0:
            prev_c = b["c"]
            continue
        rng = b["h"] - b["l"]
        if rng > 1e-9:
            clv = (b["c"] - b["l"]) / rng  # Close Location Value in [0, 1]
            candle_dir = 1.0 if b["c"] > b["o"] else (0.0 if b["c"] < b["o"] else (1.0 if b["c"] >= prev_c else 0.0))
            buy_frac = 0.72 * clv + 0.28 * candle_dir
        else:
            buy_frac = 0.70 if b["c"] > prev_c else (0.30 if b["c"] < prev_c else 0.50)

        buy_frac = max(0.05, min(0.95, buy_frac))
        buy_vol += v * buy_frac
        sell_vol += v * (1.0 - buy_frac)
        prev_c = b["c"]

    total_vol = buy_vol + sell_vol
    if total_vol <= 0 and fallback_day_bar and fallback_day_bar["v"] > 0:
        return compute_order_flow([], fallback_day_bar)

    bv = int(round(buy_vol))
    sv = int(round(sell_vol))
    tot = bv + sv
    buyer_pct = round((bv / tot) * 100.0, 1) if tot > 0 else 50.0
    seller_pct = round(100.0 - buyer_pct, 1)

    return {
        "buyVol": bv,
        "sellVol": sv,
        "totalVol": tot,
        "netDelta": bv - sv,
        "buyerPct": buyer_pct,
        "sellerPct": seller_pct,
        "barsUsed": len(session_bars),
    }


def fetch_index(yahoo_sym, label):
    chart = fetch_yahoo_chart(yahoo_sym, "1d", "1mo")
    if not chart:
        return {"name": label, "symbol": yahoo_sym, "price": 0.0, "chgPct": 0.0, "prevClose": 0.0}
    meta = chart.get("meta") or {}
    bars = parse_bars(chart)
    price = meta.get("regularMarketPrice") or (bars[-1]["c"] if bars else 0.0)
    prev = meta.get("chartPreviousClose") or meta.get("previousClose")
    if len(bars) >= 2:
        prev = bars[-2]["c"]
    elif not prev:
        prev = price
    chg_pct = ((price - prev) / prev * 100.0) if prev else 0.0
    return {
        "name": label,
        "symbol": yahoo_sym,
        "price": round(float(price), 2),
        "prevClose": round(float(prev), 2),
        "chgPct": round(float(chg_pct), 2),
    }


def process_stock(item):
    yahoo_sym, name, sector = item
    sym = yahoo_sym.replace(".NS", "")

    chart_5m = fetch_yahoo_chart(yahoo_sym, "5m", "5d")
    chart_60m = fetch_yahoo_chart(yahoo_sym, "60m", "3mo")
    chart_1d = fetch_yahoo_chart(yahoo_sym, "1d", "1y")

    bars_5m = parse_bars(chart_5m)
    bars_60m = parse_bars(chart_60m)
    bars_1d = parse_bars(chart_1d)

    if not bars_1d or len(bars_1d) < 30:
        return None

    bars_15m = resample_to_15m(bars_5m) if bars_5m else []
    bars_4h = resample_to_4h(bars_60m) if bars_60m else []
    bars_1w = resample_to_weekly(bars_1d)

    # Determine live LTP and previous daily close
    meta_5m = (chart_5m or {}).get("meta") or {}
    meta_1d = (chart_1d or {}).get("meta") or {}

    ltp = float(
        meta_5m.get("regularMarketPrice")
        or (bars_15m[-1]["c"] if bars_15m else None)
        or meta_1d.get("regularMarketPrice")
        or bars_1d[-1]["c"]
    )

    # Previous trading day close (exclude today's partial daily bar if present)
    last_bar_date = datetime.datetime.fromtimestamp(bars_1d[-1]["t"], IST).date()
    prev_close = bars_1d[-2]["c"] if len(bars_1d) >= 2 else bars_1d[-1]["o"]
    chg_pct = ((ltp - prev_close) / prev_close * 100.0) if prev_close else 0.0

    # Multi-Timeframe (MTF) Evaluations
    tf_15m = evaluate_tf_trend(bars_15m) if len(bars_15m) >= 10 else evaluate_tf_trend(bars_60m[-40:])
    tf_1h = evaluate_tf_trend(bars_60m)
    tf_4h = evaluate_tf_trend(bars_4h)
    tf_daily = evaluate_tf_trend(bars_1d)

    # Original Daily (EMA 20 & EMA 36) + Weekly Trend context
    d_closes = [b["c"] for b in bars_1d]
    d_ema20 = calc_ema_series(d_closes, 20)[-1]
    d_ema36 = calc_ema_series(d_closes, 36)[-1]
    daily_mtf_bull = ltp > d_ema20 and ltp > d_ema36 and d_ema20 >= d_ema36 * 0.995
    daily_mtf_bear = ltp < d_ema20 and ltp < d_ema36 and d_ema20 <= d_ema36 * 1.005

    w_closes = [b["c"] for b in bars_1w]
    w_ema9 = calc_ema_series(w_closes, 9)[-1] if w_closes else ltp
    w_ema21 = calc_ema_series(w_closes, 21)[-1] if w_closes else ltp
    weekly_bull = ltp > w_ema21 and w_ema9 >= w_ema21 * 0.995
    weekly_bear = ltp < w_ema21 and w_ema9 <= w_ema21 * 1.005

    dw_trend = "BULL" if (daily_mtf_bull and weekly_bull) else ("BEAR" if (daily_mtf_bear and weekly_bear) else "NEUT")

    # 15m Opening Range Breakout (09:15-09:30 IST candle of latest session)
    orb_high = bars_1d[-1]["h"]
    orb_low = bars_1d[-1]["l"]
    orb_date = last_bar_date.isoformat()
    orb_vol = 0
    if bars_15m:
        latest_15m_date = datetime.datetime.fromtimestamp(bars_15m[-1]["t"], IST).date()
        orb_date = latest_15m_date.isoformat()
        session_15m = [
            b for b in bars_15m
            if datetime.datetime.fromtimestamp(b["t"], IST).date() == latest_15m_date
        ]
        if session_15m:
            # First candle of session (09:15-09:30 IST)
            first_c = session_15m[0]
            orb_high = first_c["h"]
            orb_low = first_c["l"]
            orb_vol = first_c["v"]

    if ltp > orb_high:
        orb_status = "BULL"
    elif ltp < orb_low:
        orb_status = "BEAR"
    else:
        orb_status = "INSIDE"

    orb_range_pct = ((orb_high - orb_low) / orb_low * 100.0) if orb_low > 0 else 0.0

    # Relative Volume (RVOL) vs 20-day average daily volume
    hist_vols = [b["v"] for b in bars_1d[-21:-1] if b["v"] > 0]
    avg_vol_20 = (sum(hist_vols) / len(hist_vols)) if hist_vols else max(1, bars_1d[-1]["v"])
    session_vol = bars_1d[-1]["v"]

    # Order Flow (Buy / Sell Volume & % Buyers / Sellers) from 5m bars
    order_flow = compute_order_flow(bars_5m, bars_1d[-1])
    if order_flow["totalVol"] > session_vol:
        session_vol = order_flow["totalVol"]

    # Adjust RVOL cleanly (if intraday partial session, compare against time-of-day pace when session < 25 bars)
    bars_used = order_flow["barsUsed"]
    if 0 < bars_used < 70:
        session_progress = max(0.12, min(1.0, bars_used / 75.0))
        expected_vol = avg_vol_20 * session_progress
        rvol = (session_vol / expected_vol) if expected_vol > 0 else 1.0
    else:
        rvol = (session_vol / avg_vol_20) if avg_vol_20 > 0 else 1.0
    rvol = round(min(9.99, max(0.05, rvol)), 2)

    # Order flow label
    bp = order_flow["buyerPct"]
    if bp >= 60.0:
        flow_bias = "STRONG BUYERS"
    elif bp >= 53.0:
        flow_bias = "BUYERS EDGE"
    elif bp <= 40.0:
        flow_bias = "STRONG SELLERS"
    elif bp <= 47.0:
        flow_bias = "SELLERS EDGE"
    else:
        flow_bias = "BALANCED"

    # MTF Intraday Alignment (15m + 1H + 4H)
    mtf_list = [tf_15m["trend"], tf_1h["trend"], tf_4h["trend"]]
    bull_tfs = sum(1 for x in mtf_list if x == "BULL")
    bear_tfs = sum(1 for x in mtf_list if x == "BEAR")
    if bull_tfs == 3:
        mtf_summary = "3/3 BULL"
    elif bear_tfs == 3:
        mtf_summary = "3/3 BEAR"
    elif bull_tfs >= 2:
        mtf_summary = f"{bull_tfs}/3 BULL"
    elif bear_tfs >= 2:
        mtf_summary = f"{bear_tfs}/3 BEAR"
    else:
        mtf_summary = "MIXED"

    # 8-Parameter Confluence Engine (Bullish Score / 8)
    factors = {
        "ema9gt21": tf_15m["ema9"] > tf_15m["ema21"],
        "tf15mBull": tf_15m["trend"] == "BULL",
        "tf1hBull": tf_1h["trend"] == "BULL",
        "tf4hBull": tf_4h["trend"] == "BULL",
        "dwMtfBull": dw_trend == "BULL" or daily_mtf_bull,
        "orbBreak": orb_status == "BULL",
        "rvolConfirm": rvol >= 1.2,
        "buyerDom": bp >= 55.0,
    }
    confluence = sum(1 for v in factors.values() if v)

    bear_factors = {
        "ema9lt21": tf_15m["ema9"] < tf_15m["ema21"],
        "tf15mBear": tf_15m["trend"] == "BEAR",
        "tf1hBear": tf_1h["trend"] == "BEAR",
        "tf4hBear": tf_4h["trend"] == "BEAR",
        "dwMtfBear": dw_trend == "BEAR" or daily_mtf_bear,
        "orbBear": orb_status == "BEAR",
        "rvolConfirm": rvol >= 1.2,
        "sellerDom": order_flow["sellerPct"] >= 55.0,
    }
    bear_confluence = sum(1 for v in bear_factors.values() if v)

    # Entry, Stop-Loss, T1 (1:2 R:R), T2 (1:3 R:R)
    atr_1d = calc_atr(bars_1d[-25:], 14)
    rsi_14 = calc_rsi(d_closes[-30:], 14)

    entry = round(ltp, 2)
    if orb_status == "BEAR" and bear_confluence > confluence:
        side = "SHORT"
        raw_sl = max(orb_high, ltp + max(atr_1d * 0.6, ltp * 0.012))
        sl = round(min(raw_sl, ltp * 1.035), 2)
        risk = max(sl - entry, entry * 0.008)
        t1 = round(entry - 2.0 * risk, 2)
        t2 = round(entry - 3.0 * risk, 2)
    else:
        side = "LONG"
        # Prefer ORB Low as SL if within sensible intraday/swing risk band (0.8%..3.8%)
        min_sl = ltp * 0.962
        max_sl = ltp * 0.992
        candidate_sl = orb_low if orb_low < ltp else (ltp - max(atr_1d * 0.65, ltp * 0.015))
        sl = round(max(min_sl, min(max_sl, candidate_sl)), 2)
        risk = max(entry - sl, entry * 0.008)
        t1 = round(entry + 2.0 * risk, 2)
        t2 = round(entry + 3.0 * risk, 2)

    # Compact chart series (last 40 bars of 15m and last 40 bars of 1H)
    def compact_chart(bars, limit=40):
        subset = bars[-limit:]
        if not subset:
            return []
        closes_all = [b["c"] for b in bars]
        e9_all = calc_ema_series(closes_all, 9)[-len(subset):]
        e21_all = calc_ema_series(closes_all, 21)[-len(subset):]
        out = []
        for idx, b in enumerate(subset):
            dt = datetime.datetime.fromtimestamp(b["t"], IST)
            out.append([
                dt.strftime("%d %b %H:%M"),
                round(b["o"], 2),
                round(b["h"], 2),
                round(b["l"], 2),
                round(b["c"], 2),
                int(b["v"]),
                round(e9_all[idx], 2),
                round(e21_all[idx], 2),
            ])
        return out

    return {
        "symbol": sym,
        "yahooSymbol": yahoo_sym,
        "name": name,
        "sector": sector,
        "ltp": round(ltp, 2),
        "prevClose": round(prev_close, 2),
        "chgPct": round(chg_pct, 2),
        "under2000": ltp < 2000.0,
        "rsi14": rsi_14,
        "atrPct": round((atr_1d / ltp * 100.0), 2) if ltp > 0 else 0.0,
        # EMA 9 & EMA 21 across timeframes
        "ema": {
            "m15": {"e9": tf_15m["ema9"], "e21": tf_15m["ema21"], "spreadPct": tf_15m["spreadPct"], "bull": tf_15m["ema9"] > tf_15m["ema21"]},
            "h1": {"e9": tf_1h["ema9"], "e21": tf_1h["ema21"], "spreadPct": tf_1h["spreadPct"], "bull": tf_1h["ema9"] > tf_1h["ema21"]},
            "h4": {"e9": tf_4h["ema9"], "e21": tf_4h["ema21"], "spreadPct": tf_4h["spreadPct"], "bull": tf_4h["ema9"] > tf_4h["ema21"]},
            "d1": {"e9": tf_daily["ema9"], "e21": tf_daily["ema21"], "spreadPct": tf_daily["spreadPct"], "bull": tf_daily["ema9"] > tf_daily["ema21"]},
        },
        # Multi-Timeframe Trends (15m, 1H, 4H + Daily/Weekly context)
        "mtf": {
            "m15": tf_15m["trend"],
            "h1": tf_1h["trend"],
            "h4": tf_4h["trend"],
            "daily": "BULL" if daily_mtf_bull else ("BEAR" if daily_mtf_bear else "NEUT"),
            "weekly": "BULL" if weekly_bull else ("BEAR" if weekly_bear else "NEUT"),
            "dw": dw_trend,
            "bullCount": bull_tfs,
            "bearCount": bear_tfs,
            "summary": mtf_summary,
        },
        # 15m ORB (09:15-09:30 IST)
        "orb": {
            "date": orb_date,
            "high": round(orb_high, 2),
            "low": round(orb_low, 2),
            "status": orb_status,
            "rangePct": round(orb_range_pct, 2),
            "vol": int(orb_vol),
        },
        # Volume & Order Flow (Buy/Sell Volume + % Buyers/Sellers)
        "rvol": rvol,
        "avgVol20": int(round(avg_vol_20)),
        "orderFlow": {
            "buyVol": order_flow["buyVol"],
            "sellVol": order_flow["sellVol"],
            "totalVol": order_flow["totalVol"],
            "netDelta": order_flow["netDelta"],
            "buyerPct": order_flow["buyerPct"],
            "sellerPct": order_flow["sellerPct"],
            "bias": flow_bias,
            "barsUsed": order_flow["barsUsed"],
        },
        # Confluence & Trade Setup
        "confluence": confluence,
        "bearConfluence": bear_confluence,
        "factors": factors,
        "setup": {
            "side": side,
            "entry": entry,
            "sl": sl,
            "t1": t1,
            "t2": t2,
            "riskPct": round(abs(entry - sl) / entry * 100.0, 2) if entry > 0 else 1.5,
        },
        # Compact chart bars for interactive modal
        "charts": {
            "m15": compact_chart(bars_15m, 36),
            "h1": compact_chart(bars_60m, 36),
            "h4": compact_chart(bars_4h, 36),
        },
    }


def main():
    out_path = sys.argv[1] if len(sys.argv) > 1 else "mtf_orb_data.json"
    t0 = time.time()

    print(f"[fetch_mtf_orb_data] Fetching indices + {len(UNIVERSE)} Nifty 500 symbols...", flush=True)
    nifty500 = fetch_index("^CRSLDX", "NIFTY 500")
    nifty50 = fetch_index("^NSEI", "NIFTY 50")

    stocks = []
    failed = []

    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as pool:
        fut_map = {pool.submit(process_stock, item): item[0] for item in UNIVERSE}
        for fut in concurrent.futures.as_completed(fut_map):
            sym = fut_map[fut]
            try:
                res = fut.result()
                if res:
                    stocks.append(res)
                else:
                    failed.append(sym)
            except Exception as exc:
                failed.append(f"{sym}:{exc}")

    # Sort primarily by confluence desc, then buyerPct desc, then % chg desc
    stocks.sort(key=lambda s: (s["confluence"], s["mtf"]["bullCount"], s["orderFlow"]["buyerPct"], s["chgPct"]), reverse=True)

    now_ist = datetime.datetime.now(IST)
    session_date = stocks[0]["orb"]["date"] if stocks else now_ist.date().isoformat()

    # Check if NSE market is currently live (Mon-Fri 09:15-15:30 IST)
    is_weekday = now_ist.weekday() < 5
    hm = now_ist.hour * 60 + now_ist.minute
    market_live = is_weekday and (9 * 60 + 15 <= hm <= 15 * 60 + 35)

    payload = {
        "meta": {
            "fetchedAt": now_ist.strftime("%d %b %Y, %I:%M:%S %p IST"),
            "fetchedEpoch": int(time.time()),
            "sessionDate": session_date,
            "marketStatus": "LIVE MARKET" if market_live else "POST-MARKET / EOD",
            "totalFetched": len(stocks),
            "under2000Count": sum(1 for s in stocks if s["under2000"]),
            "failedCount": len(failed),
            "source": "NSE Live Intraday Feed (Yahoo Finance 5m/15m/1H/4H/1D OHLCV)",
            "orderFlowMethod": "5-minute Intraday Bulk Volume Classification (CLV + Bar Direction Delta)",
            "elapsedSec": round(time.time() - t0, 1),
        },
        "indices": {
            "nifty500": nifty500,
            "nifty50": nifty50,
        },
        "stocks": stocks,
    }

    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, separators=(",", ":"))

    print(
        f"[fetch_mtf_orb_data] Done in {payload['meta']['elapsedSec']}s — "
        f"{len(stocks)} stocks ({payload['meta']['under2000Count']} < ₹2,000), "
        f"{len(failed)} failed -> {out_path}",
        flush=True,
    )
    if failed:
        print(f"[fetch_mtf_orb_data] Failed symbols: {failed[:15]}", flush=True)


if __name__ == "__main__":
    main()
