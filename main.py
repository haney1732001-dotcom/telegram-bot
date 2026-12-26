import os, threading, asyncio
from datetime import datetime
from http.server import BaseHTTPRequestHandler, HTTPServer
import requests
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes

TOKEN = os.getenv("TELEGRAM_TOKEN")
CHAT_IDS = set()

def is_market_open():
    now = datetime.utcnow()
    if now.weekday() == 5:
        return False
    if now.weekday() == 6 and now.hour < 22:
        return False
    if now.weekday() == 4 and now.hour >= 22:
        return False
    return True

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"Bot is running")
    def log_message(self, *args):
        pass

def keep_alive():
    port = int(os.environ.get("PORT", 10000))
    threading.Thread(target=lambda: HTTPServer(("0.0.0.0", port), Handler).serve_forever(), daemon=True).start()

def get_closes(interval, range_):
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/GC=F?interval={interval}&range={range_}"
    r = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=15)
    d = r.json()["chart"]["result"][0]
    c = d["indicators"]["quote"][0]["close"]
    vols = d["indicators"]["quote"][0].get("volume", [])
    return [x for x in c if x is not None], [v or 0 for v in vols if v is not None]

def rsi_calc(closes, period=14):
    gains = losses = 0
    for i in range(-period, 0):
        diff = closes[i] - closes[i-1]
        if diff > 0: gains += diff
        else: losses += -diff
    if losses == 0: return 70
    return 100 - (100 / (1 + (gains/period)/(losses/period)))

def ema_calc(closes, period):
    return sum(closes[-period:]) / period

def get_signal_text():
    c15, v15 = get_closes("15m", "2d")
    c1h, _ = get_closes("1h", "5d")
    price = c15[-1]
    ema20_15 = ema_calc(c15, 20)
    ema50_15 = ema_calc(c15, 50)
    ema50_1h = ema_calc(c1h, 50)
    ema200_1h = ema_calc(c1h, 200)
    rsi15 = rsi_calc(c15)
    rsi1h = rsi_calc(c1h)
    diffs = [abs(c15[i]-c15[i-1]) for i in range(-14, 0)]
    atr = sum(diffs)/len(diffs)
    high = max(c15[-40:])
    low = min(c15[-40:])
    avg_vol = sum(v15[-20:])/20 if v15 else 1
    last_vol = v15[-1] if v15 else 0
    buy = sell = 0
    if price > ema50_1h: buy += 2
    else: sell += 2
    if price > ema200_1h: buy += 1
    else: sell += 1
    if ema20_15 > ema50_15: buy += 2
    else: sell += 2
    if 50 < rsi15 < 68 and rsi1h > 50: buy += 1
    if 32 < rsi15 < 50 and rsi1h < 50: sell += 1
    if abs(price-low) < atr*1.5: buy += 1
    if abs(price-high) < atr*1.5: sell += 1
    if c15[-1] > c15[-2]: buy += 1
    else: sell += 1
    if last_vol > avg_vol:
        if buy > sell: buy += 1
        else: sell += 1
    sl_dist = max(atr*1.5, 3)
    if buy >= sell and buy >= 5:
        direction = "🟢 BUY" if buy >= 7 else "🟡 BUY متوسط"
        sl = round(price - sl_dist, 1)
        tp1 = round(price + sl_dist*1.5, 1)
        tp2 = round(price + sl_dist*2.5, 1)
        score = buy
        reason = f"ترند صاعد، RSI 15د {rsi15:.0f} / ساعة {rsi1h:.0f}"
    elif sell > buy and sell >= 5:
        direction = "🔴 SELL" if sell >= 7 else "🟡 SELL متوسط"
        sl = round(price + sl_dist, 1)
        tp1 = round(price - sl_dist*1.5, 1)
        tp2 = round(price - sl_dist*2.5, 1)
        score = sell
        reason = f"ترند هابط، RSI 15د {rsi15:.0f} / ساعة {rsi1h:.0f}"
    else:
        direction = "⚪ انتظر"
        sl = round(low, 1)
        tp1 = round(high, 1)
        tp2 = round(high + atr, 1)
        score = max(buy, sell)
        reason = f"السوق متذبذب - BUY {buy}/10 | SELL {sell}/10"
    return f"""📊 GOLD: {price:.1f} ⏰

{direction}
💪 القوة: {score}/10
🎯 دخول: {price:.1f}
🛑 ستوب: {sl}
✅ هدف 1: {tp1}
✅ هدف 2: {tp2}

📈 {reason}
🔝 مقاومة: {high:.1f}
🔽 دعم: {low:.1f}
⚠️ مخاطرة 1% فقط
"""

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    CHAT_IDS.add(update.effective_chat.id)
    await update.message.reply_text("تم ✅ رح أبعتلك إشارة كل 10 دقايق لما القوة 6/10 وفوق\nاكتب /signal للتحليل هسا")

async def signal(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_market_open():
        await update.message.reply_text("🔴 السوق مسكر هسا (ويكند)\nبفتح ليلة الأحد على الاثنين 12:00 بالليل\nببعتلك إشارة أول ما يفتح ✅")
        return
    try: await update.message.reply_text(get_signal_text())
    except Exception as e: await update.message.reply_text(f"خطأ: {e}")

async def auto_signal(context: ContextTypes.DEFAULT_TYPE):
    if not CHAT_IDS: return
    if not is_market_open(): return
    try:
        text = get_signal_text()
        if "6/10" in text or "7/10" in text or "8/10" in text or "9/10" in text or "10/10" in text:
            for cid in list(CHAT_IDS):
                await context.bot.send_message(chat_id=cid, text=text)
    except Exception as e:
        print(f"Auto error: {e}")

def main():
    keep_alive()
    asyncio.set_event_loop(asyncio.new_event_loop())
    app = ApplicationBuilder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("signal", signal))
    app.job_queue.run_repeating(auto_signal, interval=600, first=10)
    print("Bot started...")
    app.run_polling()

if __name__ == "__main__":
    main()
