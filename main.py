"""
Telegram Bot (Aiogram 3.x) - YouTube/Instagram Downloader
Qidiruv yo'q — faqat link.
"""

import logging
import os
import sqlite3
import asyncio
import tempfile
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, FSInputFile
import yt_dlp
from dotenv import load_dotenv

load_dotenv()

# ----------------- SOZLAMALAR -----------------
BOT_TOKEN = os.getenv("BOT_TOKEN") or "8084434922:AAHdkvb-owuYpDo61BO2bFshOrN6yFyCTg8"
REQUIRED_CHANNEL = os.getenv("REQUIRED_CHANNEL") or "@tezbot_uz"
ADMIN_ID = int(os.getenv("ADMIN_ID") or 7587243374)
# ----------------------------------------------

logging.basicConfig(level=logging.INFO)
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

DB_PATH = "users.db"

# ------------------ DATABASE ------------------

def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            username TEXT,
            first_name TEXT,
            last_name TEXT,
            joined_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.commit()
    conn.close()

def add_user(user: types.User):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("INSERT OR IGNORE INTO users (user_id, username, first_name, last_name) VALUES (?, ?, ?, ?)",
              (user.id, user.username, user.first_name, user.last_name))
    conn.commit()
    conn.close()

def get_all_user_ids():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT user_id FROM users")
    rows = c.fetchall()
    conn.close()
    return [r[0] for r in rows]

def get_users_count():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT COUNT(*) FROM users")
    cnt = c.fetchone()[0]
    conn.close()
    return cnt

# ------------------ OBUNA TEKSHIRISH ------------------

async def is_subscribed(user_id: int) -> bool:
    try:
        member = await bot.get_chat_member(REQUIRED_CHANNEL, user_id)
        return member.status in ["creator", "administrator", "member", "restricted"]
    except:
        return False

async def get_sub_keyboard():
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="📢 Kanalga obuna bo‘lish",
                    url=f"https://t.me/{REQUIRED_CHANNEL.replace('@', '')}"
                )
            ],
            [
                InlineKeyboardButton(text="♻️ Tekshirish", callback_data="check_sub")
            ]
        ]
    )

# ------------------ DOWNLOAD FUNKSIYA ------------------

def download_media(url: str, out_dir: str, audio_only=False):
    ydl_opts = {
        "outtmpl": os.path.join(out_dir, "%(title).200s.%(ext)s"),
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
        "ignoreerrors": True,
        "ffmpeg_location": os.getcwd(),
    }

    if audio_only:
        ydl_opts.update({
            "format": "bestaudio/best",
            "postprocessors": [{
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": "192",
            }],
        })
    else:
        ydl_opts.update({
            "format": "bestvideo+bestaudio/best",
            "merge_output_format": "mp4",
        })

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)
            if not info:
                return None

            files = os.listdir(out_dir)
            if not files:
                return None

            paths = [os.path.join(out_dir, f) for f in files]
            return max(paths, key=os.path.getctime)

    except Exception as e:
        print("Download error:", e)
        return None

# ------------------ HANDLERLAR ------------------

@dp.message(Command("start"))
async def cmd_start(message: types.Message):
    add_user(message.from_user)

    if not await is_subscribed(message.from_user.id):
        await message.answer(
            "Salom 👋\nBotdan foydalanish uchun kanalga obuna bo‘ling:",
            reply_markup=await get_sub_keyboard()
        )
        return

    await message.answer(
        "Salom! 👋\n"
        "Menga Instagram yoki YouTube link yuboring — men videoni yuklab beraman.\n"
        "❌ Qidiruv yo‘q — faqat link!"
    )


@dp.callback_query(F.data == "check_sub")
async def check_sub(callback: types.CallbackQuery):
    if await is_subscribed(callback.from_user.id):
        await callback.message.edit_text("✅ Obuna tasdiqlandi! Endi botdan foydalanishingiz mumkin.")
    else:
        await callback.answer("❌ Hali obuna bo‘lmagansiz!", show_alert=True)


@dp.message(Command("help"))
async def cmd_help(message: types.Message):
    await message.answer(
        "/start - Boshlash\n"
        "/broadcast <matn> - Admin\n"
        "/users_count - Admin\n\n"
        "Foydalanish: YouTube yoki Instagram link yuboring."
    )

# ------------------ ADMIN BROADCAST ------------------

@dp.message(Command("broadcast"))
async def cmd_broadcast(message: types.Message):
    if message.from_user.id != ADMIN_ID:
        return

    parts = message.text.split(" ", 1)
    if len(parts) < 2:
        await message.answer("Matn kiriting: /broadcast Salom")
        return

    text = parts[1]
    users = get_all_user_ids()
    sent = 0

    await message.answer(f"Yuborilmoqda... ({len(users)} foydalanuvchi)")

    for uid in users:
        try:
            await bot.send_message(uid, text)
            sent += 1
            await asyncio.sleep(0.05)
        except:
            pass

    await message.answer(f"Yuborildi: {sent}")

# ------------------ ADMIN STATS ------------------

@dp.message(Command("users_count"))
async def cmd_users_count(message: types.Message):
    if message.from_user.id != ADMIN_ID:
        return
    await message.answer(f"Foydalanuvchilar soni: {get_users_count()}")

# ------------------ LINK QABUL QILISH ------------------

@dp.message()
async def process_message(message: types.Message):

    if not await is_subscribed(message.from_user.id):
        await message.answer(
            "Iltimos, kanalga obuna bo‘ling 👇",
            reply_markup=await get_sub_keyboard()
        )
        return

    url = message.text
    if not url.startswith("http"):
        await message.answer("❌ Faqat Instagram yoki YouTube link yuboring.")
        return

    status = await message.answer("⏳ Yuklanmoqda...")

    with tempfile.TemporaryDirectory() as tmpdir:
        loop = asyncio.get_event_loop()

        path = await loop.run_in_executor(None, download_media, url, tmpdir, False)

        if path and os.path.exists(path):
            # Katta bo‘lsa — audio
            if os.path.getsize(path) > 49 * 1024 * 1024:
                await status.edit_text("⚠️ Video katta, audio yuklanmoqda...")
                audio = await loop.run_in_executor(None, download_media, url, tmpdir, True)

                if audio and os.path.exists(audio):
                    await message.answer_document(FSInputFile(audio), caption="🎵 Audio")
                else:
                    await status.edit_text("❌ Yuklab bo‘lmadi.")
            else:
                await message.answer_video(FSInputFile(path), caption="🎬 Video")

            await status.delete()
        else:
            await status.edit_text("❌ Yuklab bo‘lmadi.")

# ------------------ START BOT ------------------

async def main():
    init_db()
    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
