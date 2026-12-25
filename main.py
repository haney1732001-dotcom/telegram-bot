
import os, threading, asyncio
from http.server import BaseHTTPRequestHandler, HTTPServer
import requests
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes

TOKEN = os.getenv("TELEGRAM_TOKEN")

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

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("أهلاً! البوت شغال ✅\nاكتب /signal للتحليل")

async def signal(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        url = "https://query1.finance.yahoo.com/v8/finance/chart/GC=F?interval=15m&range=2d"
        r = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=15)
        data = r.json()["chart"]["result"][0]
        closes = data["indicators"]["quote"][0]["close"]
        closes = [c for c in closes if c is not None]
        price = closes[-1]
        # EMA 20
        ema20 = sum(closes[-20:]) / 20
        # RSI 14 بسيط
        gains = losses = 0
        for i in range(-14, 0):
            diff = closes[i] - closes[i-1]
            if diff > 0: gains += diff
            else: losses += -diff
        rsi = 100 - (100 / (1 + (gains/14) / (losses/14 + 0.0001))) if losses > 0 else 70
        high = max(closes[-20:])
        low = min(closes[-20:])

        if price > ema20 and rsi < 70:
            direction = "🟢 BUY شراء"
            entry = price
            sl = round(price - 5, 1)
            tp1 = round(price + 6, 1)
            tp2 = round(price + 12, 1)
            reason = f"السعر فوق EMA20 ({ema20:.1f}) و RSI {rsi:.0f} يعني زخم صاعد"
        elif price < ema20 and rsi > 30:
            direction = "🔴 SELL بيع"
            entry = price
            sl = round(price + 5, 1)
            tp1 = round(price - 6, 1)
            tp2 = round(price - 12, 1)
            reason = f"السعر تحت EMA20 ({ema20:.1f}) و RSI {rsi:.0f} يعني زخم هابط"
        else:
            direction = "⚪ انتظر - لا تدخل"
            entry = price
            sl = round(low, 1)
            tp1 = round(high, 1)
            tp2 = round(high + 5, 1)
            reason = f"السوق متذبذب، RSI {rsi:.0f}"

        msg = f"""📊 GOLD: {price:.1f}

{direction}
🎯 دخول: {entry:.1f}
🛑 ستوب: {sl}
✅ هدف 1: {tp1}
✅ هدف 2: {tp2}

📈 تحليل: {reason}
🔝 مقاومة: {high:.1f}
🔽 دعم: {low:.1f}
"""
        await update.message.reply_text(msg)
    except Exception as e:
        await update.message.reply_text(f"خطأ: {e}")

def main():
    keep_alive()
    asyncio.set_event_loop(asyncio.new_event_loop())
    app = ApplicationBuilder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("signal", signal))
    print("Bot started...")
    app.run_polling()

if __name__ == "__main__":
    main()
