import os, threading, time
from datetime import datetime, timezone, timedelta
from http.server import BaseHTTPRequestHandler, HTTPServer
import requests
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes

TOKEN = os.getenv("TELEGRAM_TOKEN")
TZ = timezone(timedelta(hours=2))
CHAT_IDS = set()
SIGNALS_TODAY = 0
LAST_DAY = datetime.now(TZ).day
MAX_SIGNALS = 5

def get_data():
    try:
        r = requests.get("https://query1.finance.yahoo.com/v8/finance/chart/GC=F?range=1d&interval=15m", timeout=10).json()
        closes = r["chart"]["result"][0]["indicators"]["quote"][0]["close"]
        return [c for c in closes if c is not None]
    except:
        return []

def calc_rsi(closes, period=14):
    if len(closes) < period+1: return 50
    gains=[]; losses=[]
    for i in range(1, period+1):
        diff = closes[-i] - closes[-i-1]
        gains.append(max(diff,0)); losses.append(max(-diff,0))
    ag=sum(gains)/period; al=sum(losses)/period
    if al==0: return 100
    rs=ag/al
    return 100-(100/(1+rs))

def calc_ema(closes, period):
    k=2/(period+1); ema=closes[0]
    for p in closes[1:]:
        ema=p*k+ema*(1-k)
    return ema

def is_market_open():
    now = datetime.now(TZ)
    if now.weekday()==5: return False
    if now.weekday()==4 and now.hour>=23: return False
    if now.weekday()==6 and now.hour<1: return False
    return True

def make_signal():
    global SIGNALS_TODAY, LAST_DAY
    now = datetime.now(TZ)
    if now.day != LAST_DAY:
        LAST_DAY = now.day
        SIGNALS_TODAY = 0
    if SIGNALS_TODAY >= MAX_SIGNALS:
        return f"⏳ خلصت إشارات اليوم (5/5)\nبكرا بنكمل"
    closes=get_data()
    if len(closes)<30:
        return "⏳ ما في بيانات كافية، استنى"
    price=closes[-1]
    rsi=calc_rsi(closes)
    ema20=calc_ema(closes,20)
    ema50=calc_ema(closes,50) if len(closes)>=50 else ema20
    support=min(closes[-20:]); resistance=max(closes[-20:])
    score_buy=0
    if price>ema20: score_buy+=1
    if ema20>ema50: score_buy+=1
    if 50<rsi<70: score_buy+=1
    if price < support+4: score_buy+=1
    if closes[-1] > closes[-2]: score_buy+=1
    score_sell=0
    if price<ema20: score_sell+=1
    if ema20<ema50: score_sell+=1
    if 30<rsi<50: score_sell+=1
    if price > resistance-4: score_sell+=1
    if closes[-1] < closes[-2]: score_sell+=1
    if score_buy >= 3 and score_buy >= score_sell:
        SIGNALS_TODAY+=1
        return f"🟢 BUY - اشارة {SIGNALS_TODAY}/5\n\n💰 دخول: {round(price,1)}\n🛑 ستوب: {round(support-2,1)}\n🎯 هدف: {round(resistance,1)}\n📊 قوة: {score_buy}/5 | RSI: {round(rsi,1)}"
    if score_sell >= 3 and score_sell > score_buy:
        SIGNALS_TODAY+=1
        return f"🔴 SELL - اشارة {SIGNALS_TODAY}/5\n\n💰 دخول: {round(price,1)}\n🛑 ستوب: {round(resistance+2,1)}\n🎯 هدف: {round(support,1)}\n📊 قوة: {score_sell}/5 | RSI: {round(rsi,1)}"
    return f"⏳ ما في اشارة قوية هلا\n\n💰 سعر الذهب: {round(price,1)}\n📊 BUY: {score_buy}/5 | SELL: {score_sell}/5\n🔢 اشارات اليوم: {SIGNALS_TODAY}/5"

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    CHAT_IDS.add(update.effective_chat.id)
    await update.message.reply_text("✅ البوت شغال! 5 اشارات باليوم، ابعت /signal")

async def signal_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    CHAT_IDS.add(update.effective_chat.id)
    if not is_market_open():
        await update.message.reply_text("🔴 السوق مسكر هسا")
        return
    await update.message.reply_text(make_signal())

def run_server():
    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200); self.end_headers(); self.wfile.write(b"Bot is Live")
        def log_message(self, *a): pass
    HTTPServer(("0.0.0.0", int(os.environ.get("PORT", 10000))), H).serve_forever()

def auto_loop():
    while True:
        time.sleep(900)
        if CHAT_IDS and is_market_open():
            msg = make_signal()
            if "BUY" in msg or "SELL" in msg:
                for cid in list(CHAT_IDS):
                    try: requests.post(f"https://api.telegram.org/bot{TOKEN}/sendMessage", data={"chat_id": cid, "text": msg}, timeout=10)
                    except: pass

if __name__=="__main__":
    threading.Thread(target=run_server, daemon=True).start()
    threading.Thread(target=auto_loop, daemon=True).start()
    app = ApplicationBuilder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("signal", signal_cmd))
    app.run_polling()
