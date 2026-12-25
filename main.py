import os
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
import requests
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes

TOKEN = os.getenv("TELEGRAM_TOKEN")

# سيرفر وهمي مجاني عشان Render ما يفشل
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
        r = requests.get("https://query1.finance.yahoo.com/v8/finance/chart/GC=F", headers={"User-Agent": "Mozilla/5.0"}, timeout=10)
        price = r.json()["chart"]["result"][0]["meta"]["regularMarketPrice"]
        await update.message.reply_text(f"📊 GOLD الآن: {price}\n\n✅ إشارة: انتظر كسر واضح، لا تدخل عشوائي")
    except Exception as e:
        await update.message.reply_text(f"خطأ بجلب السعر: {e}")

def main():
    keep_alive(asyncio.set_event_loop(asyncio.new_event_loop)
               keep_alive()
    app = ApplicationBuilder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("signal", signal))
    print("Bot started...")
    app.run_polling()

if __name__ == "__main__":
    main()
