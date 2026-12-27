import os, threading, asyncio
from datetime import datetime
import pytz
from http.server import BaseHTTPRequestHandler, HTTPServer
import requests
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes

TOKEN = os.getenv("TELEGRAM_TOKEN")
TZ = pytz.timezone("Asia/Hebron")
CHAT_IDS = set()

def send_tg(msg, chat_id=None):
    ids = [chat_id] if chat_id else list(CHAT_IDS)
    for cid in ids:
        try:
            requests.post(f"https://api.telegram.org/bot{TOKEN}/sendMessage", data={"chat_id": cid, "text": msg}, timeout=10)
        except: pass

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
    closes=get_data()
    if len(closes)<30:
        return "⏳ ما في بيانات كافية، استنى"
    price=closes[-1]
    rsi=calc_rsi(closes)
    ema50=calc_ema(closes,20)
    ema200=calc_ema(closes,50) if len(closes)>=50 else ema50
    support=min(closes[-20:]); resistance=max(closes[-20:])
    if price>ema50 and ema50>ema200 and 50<rsi<68:
        return f"🟢 BUY - اشارة قوية\n\n💰 دخول: {round(price,1)}\n🛑 ستوب: {round(support-2,1)}\n🎯 هدف: {round(resistance,1)}\n📊 RSI: {round(rsi,1)}"
    if price<ema50 and ema50<ema200 and 32<rsi<50:
        return f"🔴 SELL - اشارة قوية\n\n💰 دخول: {round(price,1)}\n🛑 ستوب: {round(resistance+2,1)}\n🎯 هدف: {round(support,1)}\n📊 RSI: {round(rsi,1)}"
    return f"⏳ ما في اشارة هلا\n\n💰 سعر الذهب: {round(price,1)}\n📊 RSI: {round(rsi,1)} | EMA50: {round(ema50,1)}\n❌ الشروط مش مكتملة، استنى احسن من دخول غلط"

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    CHAT_IDS.add(update.effective_chat.id)
    await update.message.reply_text("✅ البوت شغال! ابعت /signal للاشارة")

async def signal_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    CHAT_IDS.add(update.effective_chat.id)
    if not is_market_open():
        await update.message.reply_text("🔴 السوق مسكر هسا (ويكند)\nبيفتح الاثنين 00:00 بتوقيت فلسطين")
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
        import time
        time.sleep(900)
        if CHAT_IDS and is_market_open():
            send_tg(make_signal())

if __name__=="__main__":
    threading.Thread(target=run_server, daemon=True).start()
    threading.Thread(target=auto_loop, daemon=True).start()
    app = ApplicationBuilder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("signal", signal_cmd))
    app.run_polling()
