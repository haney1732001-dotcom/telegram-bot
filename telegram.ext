import os, time, requests
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes

TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("🤖 بوت التداول شغال على Testnet\n/price - سعر البيتكوين\n/status - حالة البوت")

async def price(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        r = requests.get("https://api.binance.com/api/v3/ticker/price?symbol=BTCUSDT", timeout=10)
        p = r.json()["price"]
        await update.message.reply_text(f"💰 سعر BTC/USDT: {p}$")
    except Exception as e:
        await update.message.reply_text(f"خطأ: {e}")

async def status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("✅ البوت شغال على Testnet\nالعملة: BTC/USDT\nالوضع: تجريبي")

def main():
    app = Application.builder().token(TELEGRAM_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("price", price))
    app.add_handler(CommandHandler("status", status))
    print("Bot started...")
    app.run_polling()

if __name__ == "__main__":
    main()
