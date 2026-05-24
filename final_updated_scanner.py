"""
Advanced NSE SMC Positional Scanner
Upgraded single-file version
"""

import warnings
warnings.filterwarnings("ignore")

import time
from datetime import datetime

import numpy as np
import pandas as pd
import yfinance as yf


# =========================================================
# CONFIG
# =========================================================

STOCKS = [
("HDFCBANK","HDFCBANK.NS"),
("ICICIBANK","ICICIBANK.NS"),
("SBIN","SBIN.NS"),
("AXISBANK","AXISBANK.NS"),
("KOTAKBANK","KOTAKBANK.NS"),
("INDUSINDBK","INDUSINDBK.NS"),
("BANDHANBNK","BANDHANBNK.NS"),
("FEDERALBNK","FEDERALBNK.NS"),
("IDFCFIRSTB","IDFCFIRSTB.NS"),
("PNB","PNB.NS"),
("BANKBARODA","BANKBARODA.NS"),
("AUBANK","AUBANK.NS"),
("RBLBANK","RBLBANK.NS"),
("CANBK","CANBK.NS"),
("BAJFINANCE","BAJFINANCE.NS"),
("BAJAJFINSV","BAJAJFINSV.NS"),
("CHOLAFIN","CHOLAFIN.NS"),
("MUTHOOTFIN","MUTHOOTFIN.NS"),
("MANAPPURAM","MANAPPURAM.NS"),
("M&MFIN","M&MFIN.NS"),
("SHRIRAMFIN","SHRIRAMFIN.NS"),
("LICHSGFIN","LICHSGFIN.NS"),
("PFC","PFC.NS"),
("RECLTD","RECLTD.NS"),
("POONAWALLA","POONAWALLA.NS"),
("IEX","IEX.NS"),
("BSE","BSE.NS"),
("MCX","MCX.NS"),
("ANGELONE","ANGELONE.NS"),
("CDSL","CDSL.NS"),
("CAMS","CAMS.NS"),
("PAYTM","PAYTM.NS"),
("HDFCAMC","HDFCAMC.NS"),
("ICICIPRULI","ICICIPRULI.NS"),
("SBILIFE","SBILIFE.NS"),
("HDFCLIFE","HDFCLIFE.NS"),
("ICICIGI","ICICIGI.NS"),
("LICI","LICI.NS"),
("TCS","TCS.NS"),
("INFY","INFY.NS"),
("WIPRO","WIPRO.NS"),
("HCLTECH","HCLTECH.NS"),
("TECHM","TECHM.NS"),
("LTIM","LTIM.NS"),
("MPHASIS","MPHASIS.NS"),
("PERSISTENT","PERSISTENT.NS"),
("COFORGE","COFORGE.NS"),
("LTTS","LTTS.NS"),
("OFSS","OFSS.NS"),
("BSOFT","BSOFT.NS"),
("MARUTI","MARUTI.NS"),
("M&M","M&M.NS"),
("TATAMOTORS","TATAMOTORS.NS"),
("BAJAJ-AUTO","BAJAJ-AUTO.NS"),
("HEROMOTOCO","HEROMOTOCO.NS"),
("EICHERMOT","EICHERMOT.NS"),
("TVSMOTOR","TVSMOTOR.NS"),
("ASHOKLEY","ASHOKLEY.NS"),
("MOTHERSON","MOTHERSON.NS"),
("BOSCHLTD","BOSCHLTD.NS"),
("BALKRISIND","BALKRISIND.NS"),
("MRF","MRF.NS"),
("EXIDEIND","EXIDEIND.NS"),
("APOLLOTYRE","APOLLOTYRE.NS"),
("ESCORTS","ESCORTS.NS"),
("BHARATFORG","BHARATFORG.NS"),
("TIINDIA","TIINDIA.NS"),
("RELIANCE","RELIANCE.NS"),
("ONGC","ONGC.NS"),
("GAIL","GAIL.NS"),
("IOC","IOC.NS"),
("BPCL","BPCL.NS"),
("HINDPETRO","HINDPETRO.NS"),
("PETRONET","PETRONET.NS"),
("GUJGASLTD","GUJGASLTD.NS"),
("IGL","IGL.NS"),
("MGL","MGL.NS"),
("ATGL","ATGL.NS"),
("OIL","OIL.NS"),
("COALINDIA","COALINDIA.NS"),
("TATASTEEL","TATASTEEL.NS"),
("JSWSTEEL","JSWSTEEL.NS"),
("HINDALCO","HINDALCO.NS"),
("VEDL","VEDL.NS"),
("JINDALSTEL","JINDALSTEL.NS"),
("NMDC","NMDC.NS"),
("SAIL","SAIL.NS"),
("NATIONALUM","NATIONALUM.NS"),
("HINDCOPPER","HINDCOPPER.NS"),
("APLAPOLLO","APLAPOLLO.NS"),
("RATNAMANI","RATNAMANI.NS"),
("SUNPHARMA","SUNPHARMA.NS"),
("DRREDDY","DRREDDY.NS"),
("CIPLA","CIPLA.NS"),
("DIVISLAB","DIVISLAB.NS"),
("LUPIN","LUPIN.NS"),
("AUROPHARMA","AUROPHARMA.NS"),
("BIOCON","BIOCON.NS"),
("ALKEM","ALKEM.NS"),
("TORNTPHARM","TORNTPHARM.NS"),
("ZYDUSLIFE","ZYDUSLIFE.NS"),
("GLENMARK","GLENMARK.NS"),
("IPCALAB","IPCALAB.NS"),
("GRANULES","GRANULES.NS"),
("LAURUSLABS","LAURUSLABS.NS"),
("SYNGENE","SYNGENE.NS"),
("ABBOTINDIA","ABBOTINDIA.NS"),
("GLAND","GLAND.NS"),
("METROPOLIS","METROPOLIS.NS"),
("LALPATHLAB","LALPATHLAB.NS"),
("MAXHEALTH","MAXHEALTH.NS"),
("APOLLOHOSP","APOLLOHOSP.NS"),
("FORTIS","FORTIS.NS"),
("HINDUNILVR","HINDUNILVR.NS"),
("ITC","ITC.NS"),
("NESTLEIND","NESTLEIND.NS"),
("BRITANNIA","BRITANNIA.NS"),
("DABUR","DABUR.NS"),
("MARICO","MARICO.NS"),
("GODREJCP","GODREJCP.NS"),
("TATACONSUM","TATACONSUM.NS"),
("COLPAL","COLPAL.NS"),
("UBL","UBL.NS"),
("MCDOWELL-N","MCDOWELL-N.NS"),
("VBL","VBL.NS"),
("PGHH","PGHH.NS"),
("ULTRACEMCO","ULTRACEMCO.NS"),
("GRASIM","GRASIM.NS"),
("AMBUJACEM","AMBUJACEM.NS"),
("SHREECEM","SHREECEM.NS"),
("ACC","ACC.NS"),
("DALBHARAT","DALBHARAT.NS"),
("RAMCOCEM","RAMCOCEM.NS"),
("INDIACEM","INDIACEM.NS"),
("NTPC","NTPC.NS"),
("POWERGRID","POWERGRID.NS"),
("TATAPOWER","TATAPOWER.NS"),
("ADANIPOWER","ADANIPOWER.NS"),
("ADANIGREEN","ADANIGREEN.NS"),
("ADANIENSOL","ADANIENSOL.NS"),
("JSWENERGY","JSWENERGY.NS"),
("NHPC","NHPC.NS"),
("TORNTPOWER","TORNTPOWER.NS"),
("CESC","CESC.NS"),
("BHARTIARTL","BHARTIARTL.NS"),
("IDEA","IDEA.NS"),
("INDUSTOWER","INDUSTOWER.NS"),
("LT","LT.NS"),
("GMRAIRPORT","GMRAIRPORT.NS"),
("IRB","IRB.NS"),
("NCC","NCC.NS"),
("DLF","DLF.NS"),
("OBEROIRLTY","OBEROIRLTY.NS"),
("GODREJPROP","GODREJPROP.NS"),
("PRESTIGE","PRESTIGE.NS"),
("BRIGADE","BRIGADE.NS"),
("LODHA","LODHA.NS"),
("HAVELLS","HAVELLS.NS"),
("VOLTAS","VOLTAS.NS"),
("CROMPTON","CROMPTON.NS"),
("WHIRLPOOL","WHIRLPOOL.NS"),
("DIXON","DIXON.NS"),
("AMBER","AMBER.NS"),
("POLYCAB","POLYCAB.NS"),
("KEI","KEI.NS"),
("PIDILITIND","PIDILITIND.NS"),
("SRF","SRF.NS"),
("TATACHEM","TATACHEM.NS"),
("AARTIIND","AARTIIND.NS"),
("PIIND","PIIND.NS"),
("UPL","UPL.NS"),
("COROMANDEL","COROMANDEL.NS"),
("CHAMBLFERT","CHAMBLFERT.NS"),
("GNFC","GNFC.NS"),
("DEEPAKNTR","DEEPAKNTR.NS"),
("NAVINFLUOR","NAVINFLUOR.NS"),
("ATUL","ATUL.NS"),
("BAYERCROP","BAYERCROP.NS"),
("BALRAMCHIN","BALRAMCHIN.NS"),
("ASTRAL","ASTRAL.NS"),
("ZEEL","ZEEL.NS"),
("PVRINOX","PVRINOX.NS"),
("SUNTV","SUNTV.NS"),
("TRENT","TRENT.NS"),
("DMART","DMART.NS"),
("ZOMATO","ZOMATO.NS"),
("NYKAA","NYKAA.NS"),
("INDIAMART","INDIAMART.NS"),
("NAUKRI","NAUKRI.NS"),
("INDHOTEL","INDHOTEL.NS"),
("JUBLFOOD","JUBLFOOD.NS"),
("DEVYANI","DEVYANI.NS"),
("CONCOR","CONCOR.NS"),
("ADANIPORTS","ADANIPORTS.NS"),
("SIEMENS","SIEMENS.NS"),
("ABB","ABB.NS"),
("BHEL","BHEL.NS"),
("CUMMINSIND","CUMMINSIND.NS"),
("THERMAX","THERMAX.NS"),
("BEL","BEL.NS"),
("HAL","HAL.NS"),
("CGPOWER","CGPOWER.NS"),
("KAYNES","KAYNES.NS"),
("ADANIENT","ADANIENT.NS"),
("ABCAPITAL","ABCAPITAL.NS"),
("ABFRL","ABFRL.NS"),


]


# =========================================================
# FETCH
# =========================================================

def fetch_ohlcv(symbol, days=120):

    ticker = yf.Ticker(symbol)

    df = ticker.history(
        period=f"{days}d",
        interval="1d",
        auto_adjust=True
    )

    if df.empty:
        return None

    df = df[["Open", "High", "Low", "Close", "Volume"]].copy()

    df.columns = [
        "open",
        "high",
        "low",
        "close",
        "volume"
    ]

    return df.dropna()


# =========================================================
# RSI
# =========================================================

def calculate_rsi(series, period=14):

    delta = series.diff()

    gain = delta.where(delta > 0, 0)

    loss = (-delta.where(delta < 0, 0))

    avg_gain = gain.rolling(period).mean()

    avg_loss = loss.rolling(period).mean()

    rs = avg_gain / avg_loss

    rsi = 100 - (100 / (1 + rs))

    return rsi


# =========================================================
# ATR
# =========================================================

def calculate_atr(df, period=14):

    high_low = df["high"] - df["low"]

    high_close = np.abs(
        df["high"] - df["close"].shift()
    )

    low_close = np.abs(
        df["low"] - df["close"].shift()
    )

    tr = pd.concat(
        [high_low, high_close, low_close],
        axis=1
    ).max(axis=1)

    atr = tr.rolling(period).mean()

    return atr


# =========================================================
# WEEKLY BIAS
# =========================================================

def compute_weekly_bias(symbol):

    try:

        ticker = yf.Ticker(symbol)

        df = ticker.history(
            period="1y",
            interval="1wk",
            auto_adjust=True
        )

        if len(df) < 20:
            return "NEUTRAL"

        close = df["Close"]

        ema20 = close.ewm(span=20).mean()

        ema50 = close.ewm(span=50).mean()

        latest = close.iloc[-1]

        if latest > ema20.iloc[-1] and ema20.iloc[-1] > ema50.iloc[-1]:
            return "BULL"

        if latest < ema20.iloc[-1] and ema20.iloc[-1] < ema50.iloc[-1]:
            return "BEAR"

        return "NEUTRAL"

    except:
        return "NEUTRAL"


# =========================================================
# MARKET REGIME
# =========================================================

def market_regime():

    try:

        ticker = yf.Ticker("^NSEI")

        df = ticker.history(
            period="3mo",
            interval="1d",
            auto_adjust=True
        )

        close = df["Close"]

        ema20 = close.ewm(span=20).mean()

        latest = close.iloc[-1]

        if latest > ema20.iloc[-1]:
            return "BULL"

        return "BEAR"

    except:
        return "NEUTRAL"


# =========================================================
# SMC ENGINE
# =========================================================

def compute_smc(df):

    closes = df["close"].values
    highs = df["high"].values
    lows = df["low"].values
    opens = df["open"].values

    signals = []

    smc_score = 0

    # RSI
    rsi_series = calculate_rsi(df["close"])

    rsi = rsi_series.iloc[-1]

    if pd.isna(rsi):
        rsi = 50

    # ATR
    atr_series = calculate_atr(df)

    atr = atr_series.iloc[-1]

    if pd.isna(atr):
        atr = 0

    # EMA
    ema20 = df["close"].ewm(span=20).mean().iloc[-1]

    ema50 = df["close"].ewm(span=50).mean().iloc[-1]

    current_price = closes[-1]

    ema_distance = (
        (current_price - ema20)
        / ema20
    ) * 100

    # BOS
    recent_high = max(highs[-10:-1])

    recent_low = min(lows[-10:-1])

    if closes[-1] > recent_high:

        smc_score += 25

        signals.append("BOS↑")

    if closes[-1] < recent_low:

        smc_score -= 25

        signals.append("BOS↓")

    # Trend
    if ema20 > ema50:

        smc_score += 15

        signals.append("Trend Bull")

    else:

        smc_score -= 15

        signals.append("Trend Bear")

    # RSI
    if rsi > 72:

        smc_score -= 10

        signals.append("RSI HOT")

    elif 40 <= rsi <= 60:

        smc_score += 8

        signals.append("Healthy RSI")

    # Extended
    if ema_distance > 8:

        smc_score -= 20

        signals.append("Extended")

    # ATR Compression
    recent_atr = atr_series.iloc[-5:].mean()

    old_atr = atr_series.iloc[-15:-5].mean()

    if not pd.isna(recent_atr) and not pd.isna(old_atr):

        if recent_atr < old_atr * 0.8:

            smc_score += 12

            signals.append("Compression")

    # Final score
    smc_score = max(
        -100,
        min(100, round(smc_score))
    )

    return {
        "score": smc_score,
        "signals": signals,
        "rsi": round(float(rsi), 2),
        "atr": round(float(atr), 2),
        "close": round(float(current_price), 2),
        "emaDistance": round(float(ema_distance), 2)
    }


# =========================================================
# CATEGORY ENGINE
# =========================================================

def classify(score):

    if score >= 70:
        return "🔥 STRONG POSITIONAL BUY"

    if score >= 50:
        return "⚡ BTST"

    if score >= 35:
        return "📈 SWING"

    if score <= -70:
        return "🔻 BEAR PUT SPREAD"

    return "❌ NO TRADE"


# =========================================================
# MAIN SCAN
# =========================================================

def run():

    print("\n==============================")
    print(" ADVANCED NSE SMC SCANNER ")
    print("==============================\n")

    regime = market_regime()

    results = []

    for sym, yf_sym in STOCKS:

        try:

            print(f"Scanning {sym}...")

            df = fetch_ohlcv(yf_sym)

            if df is None:
                continue

            smc = compute_smc(df)

            weekly = compute_weekly_bias(yf_sym)

            score = smc["score"]

            # Weekly alignment
            if weekly == "BULL" and score > 0:
                score += 15

            if weekly == "BEAR" and score < 0:
                score -= 15

            # Weak market penalty
            if regime == "BEAR" and score > 0:
                score -= 10

            score = max(-100, min(100, score))

            entry = smc["close"]

            atr = smc["atr"]

            sl = round(entry - (atr * 1.5), 2)

            t1 = round(entry * 1.03, 2)

            t2 = round(entry * 1.05, 2)

            risk = entry - sl

            if risk <= 0:
                rr = 0
            else:
                rr = round((t2 - entry) / risk, 2)

            category = classify(score)

            confidence = 50

            if weekly == "BULL":
                confidence += 10

            if rr >= 2:
                confidence += 10

            if 40 <= smc["rsi"] <= 60:
                confidence += 10

            confidence = max(0, min(100, confidence))

            results.append({
                "Stock": sym,
                "Score": score,
                "Category": category,
                "Price": entry,
                "RSI": smc["rsi"],
                "Entry": entry,
                "SL": sl,
                "T1": t1,
                "T2": t2,
                "RR": rr,
                "Confidence": confidence,
                "Signals": ", ".join(smc["signals"]),
                "Weekly": weekly
            })

            time.sleep(0.2)

        except Exception as e:

            print(f"Error {sym}: {e}")

    if not results:
        print("No results")
        return

    final = pd.DataFrame(results)

    final = final.sort_values(
        by="Score",
        ascending=False
    )

    print("\n")
    print(final.to_string(index=False))

    csv_name = f"smc_scan_{datetime.now().strftime('%Y%m%d_%H%M')}.csv"

    final.to_csv(csv_name, index=False)

    print(f"\nSaved: {csv_name}")


# =========================================================
# ENTRY
# =========================================================

if __name__ == "__main__":

    run()
