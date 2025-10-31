"""
bot.py
ربات تبدیل صوت به متن با قابلیت آپدیت و کنترل ادمین (اختصاصی برای آیدی 5222634768)

پیش‌نیازها:
- ffmpeg نصب و در PATH باشد.
- پکیج‌های زیر نصب شوند:
    pip install python-telegram-bot==20.3 pydub SpeechRecognition python-dotenv
"""

import os
import asyncio
import logging
import uuid
import subprocess
import sys
from pathlib import Path
from datetime import datetime

from telegram import Update
from telegram.ext import (
    ApplicationBuilder, CommandHandler, MessageHandler,
    ContextTypes, filters
)

import speech_recognition as sr
from pydub import AudioSegment
from dotenv import load_dotenv

# ---------- بارگذاری تنظیمات ----------
load_dotenv()

TELEGRAM_TOKEN = os.getenv("8057115393:AAHKu-N24lgIP-W62DoLiKDyVqVGaqcQJzg")
ADMIN_IDS = {5222634768}  # فقط تو دسترسی داری

TMP_DIR = Path("tmp")
TMP_DIR.mkdir(exist_ok=True)

# ---------- تنظیمات لاگ ----------
logging.basicConfig(format="%(asctime)s - %(levelname)s - %(message)s", level=logging.INFO)
logger = logging.getLogger(__name__)

# ---------- توابع کمکی ----------
def unique_temp_path(suffix: str):
    return str(TMP_DIR / f"{uuid.uuid4().hex}{suffix}")

def convert_to_wav(input_path: str) -> str:
    wav_path = unique_temp_path(".wav")
    audio = AudioSegment.from_file(input_path)
    audio = audio.set_frame_rate(16000).set_channels(1)
    audio.export(wav_path, format="wav")
    return wav_path

def transcribe_wav_chunks(wav_path: str, chunk_length_s: int = 60) -> str:
    recognizer = sr.Recognizer()
    sound = AudioSegment.from_wav(wav_path)
    duration_ms = len(sound)
    texts = []

    if duration_ms <= chunk_length_s * 1000:
        with sr.AudioFile(wav_path) as source:
            audio_data = recognizer.record(source)
            try:
                return recognizer.recognize_google(audio_data, language="fa-IR")
            except sr.UnknownValueError:
                return "[قابل تشخیص نبود]"
            except sr.RequestError:
                return "[خطا در ارتباط با سرویس تشخیص گفتار]"

    for i in range(0, duration_ms, chunk_length_s * 1000):
        start = i
        end = min(i + chunk_length_s * 1000, duration_ms)
        chunk = sound[start:end]
        chunk_path = unique_temp_path(".wav")
        chunk.export(chunk_path, format="wav")

        with sr.AudioFile(chunk_path) as source:
            audio_data = recognizer.record(source)
            try:
                text = recognizer.recognize_google(audio_data, language="fa-IR")
                texts.append(text)
            except sr.UnknownValueError:
                texts.append("[قابل تشخیص نبود]")
            except sr.RequestError:
                texts.append("[خطا در ارتباط با سرویس تشخیص گفتار]")
        try:
            os.remove(chunk_path)
        except Exception:
            pass

    return "\n".join(texts)

def transcribe_file(input_path: str) -> str:
    wav = None
    try:
        wav = convert_to_wav(input_path)
        text = transcribe_wav_chunks(wav, chunk_length_s=60)
        return text.strip() or "[متن قابل تشخیص نبود]"
    finally:
        if wav and os.path.exists(wav):
            try:
                os.remove(wav)
            except Exception:
                pass

# ---------- دستورات ربات ----------
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "👋 سلام! من ربات «تبدیل صوت به متن» هستم.\n"
        "کافیه ویس یا فایل صوتی بفرستی تا برات متنشو بفرستم.\n"
        "📌 پشتیبانی از ogg, mp3, m4a, wav"
    )

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("/start - شروع\n/help - راهنما\n/update - فقط مخصوص ادمین")

async def handle_voice_or_audio(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = update.message
    media = message.voice or message.audio

    if not media:
        await message.reply_text("لطفاً ویس یا فایل صوتی ارسال کنید.")
        return

    notify = await message.reply_text("⏳ در حال پردازش فایل صوتی... لطفاً صبر کنید.")

    file_id = media.file_id
    temp_path = unique_temp_path(".ogg")

    try:
        tg_file = await context.bot.get_file(file_id)
        await tg_file.download_to_drive(temp_path)
    except Exception as e:
        logger.exception("خطا در دانلود فایل")
        await notify.edit_text("❌ خطا در دانلود فایل از تلگرام.")
        return

    try:
        text = await asyncio.get_event_loop().run_in_executor(None, transcribe_file, temp_path)
    except Exception as e:
        logger.exception("خطا در پردازش فایل")
        text = "[خطا در پردازش فایل صوتی]"

    try:
        os.remove(temp_path)
    except Exception:
        pass

    if not text:
        text = "[متن قابل تشخیص نبود]"

    MAX_CHUNK = 3000
    if len(text) <= MAX_CHUNK:
        await notify.edit_text(f"🔊 متن استخراج‌شده:\n\n{text}")
    else:
        await notify.edit_text("✅ متن طولانی است؛ در چند بخش ارسال می‌کنم.")
        for i in range(0, len(text), MAX_CHUNK):
            await message.reply_text(text[i:i+MAX_CHUNK])

# ---------- دستور مخصوص ادمین ----------
async def update_code(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    if user.id not in ADMIN_IDS:
        await update.message.reply_text("🚫 شما مجوز اجرای این دستور را ندارید.")
        return

    await update.message.reply_text("🔄 در حال به‌روزرسانی کد از git...")
    try:
        result = subprocess.check_output(["git", "pull"], stderr=subprocess.STDOUT, text=True)
        await update.message.reply_text(f"✅ به‌روزرسانی انجام شد:\n{result}\nدر حال ری‌استارت ربات...")
        os.execv(sys.executable, [sys.executable] + sys.argv)
    except subprocess.CalledProcessError as e:
        await update.message.reply_text(f"⚠️ خطا در اجرای git pull:\n{e.output}")
    except Exception as e:
        await update.message.reply_text(f"❌ خطا در به‌روزرسانی: {e}")

# ---------- اجرای برنامه ----------
def main():
    if not TELEGRAM_TOKEN:
        logger.error("❌ توکن تلگرام تنظیم نشده است.")
        return

    app = ApplicationBuilder().token(TELEGRAM_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("update", update_code))
    app.add_handler(MessageHandler(filters.VOICE | filters.AUDIO, handle_voice_or_audio))

    logger.info("🤖 ربات در حال اجراست...")
    app.run_polling()

if __name__ == "__main__":
    main()
