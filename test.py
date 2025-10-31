# bot.py
import os
from dotenv import load_dotenv
import sys

# بارگذاری فایل .env
load_dotenv()

# دریافت توکن
TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")

# بررسی وجود توکن
if not TOKEN:
    print("❌ خطا: توکن تلگرام پیدا نشد! لطفاً بررسی کن که .env درست ساخته شده و TELEGRAM_TOKEN تعریف شده است.")
    sys.exit(1)

print("✅ توکن پیدا شد، ربات آماده اجراست!")

# ادامه کد ربات
# import telegram
# bot = telegram.Bot(token=TOKEN)
