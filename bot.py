import os
import re
import glob
import asyncio
import threading
from http.server import HTTPServer, BaseHTTPRequestHandler

import yt_dlp
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import CommandStart
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, FSInputFile


class SimpleHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"Bot is running!")

    def do_HEAD(self):
        self.send_response(200)
        self.end_headers()


def run_web():
    port = int(os.environ.get("PORT", 8080))
    server = HTTPServer(("0.0.0.0", port), SimpleHandler)
    server.serve_forever()


threading.Thread(target=run_web, daemon=True).start()

TOKEN = os.getenv("BOT_TOKEN")
bot = Bot(token=TOKEN)
dp = Dispatcher()

DOWNLOAD_DIR = "downloads"
os.makedirs(DOWNLOAD_DIR, exist_ok=True)

user_links = {}


def download_media(url: str, mode: str, prefix: str) -> str:
    outtmpl = os.path.join(DOWNLOAD_DIR, f"{prefix}.%(ext)s")

    if mode == "mp3":
        ydl_opts = {
            "format": "bestaudio/best",
            "outtmpl": outtmpl,
            "noplaylist": True,
            "quiet": True,
            "postprocessors": [
                {
                    "key": "FFmpegExtractAudio",
                    "preferredcodec": "mp3",
                    "preferredquality": "192",
                }
            ],
        }
    else:
        ydl_opts = {
            "format": "best[ext=mp4][filesize<48M]/bestvideo[height<=480][ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best",
            "outtmpl": outtmpl,
            "merge_output_format": "mp4",
            "noplaylist": True,
            "quiet": True,
        }

    ydl_opts["extractor_args"] = {
        "youtube": {
            "player_client": ["mweb", "tv_downgraded", "web_safari"]
        }
    }

    if os.path.exists("cookies.txt"):
        ydl_opts["cookiefile"] = "cookies.txt"

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        ydl.download([url])

    files = glob.glob(os.path.join(DOWNLOAD_DIR, f"{prefix}.*"))
    if not files:
        raise FileNotFoundError("Yuklangan fayl topilmadi.")
    return files[0]


@dp.message(CommandStart())
async def start_cmd(message: types.Message):
    await message.answer("Salom! Menga YouTube havolasini yuboring.")


@dp.message()
async def handle_msg(message: types.Message):
    text = str(message.text or message.caption or "")
    match = re.search(r"https?://\S+", text)

    if match and ("youtube.com" in match.group(0) or "youtu.be" in match.group(0)):
        url = match.group(0)
        user_links[message.from_user.id] = url

        kb = InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    InlineKeyboardButton(text="🎬 Video (MP4)", callback_data="dl_video"),
                    InlineKeyboardButton(text="🎵 Musiqa (MP3)", callback_data="dl_mp3"),
                ]
            ]
        )
        await message.answer("Qaysi formatda yuklab beray?", reply_markup=kb)
    else:
        await message.answer("Iltimos, to‘g‘ri YouTube havolasini yuboring.")


@dp.callback_query(F.data.in_({"dl_video", "dl_mp3"}))
async def process_download(callback: types.CallbackQuery):
    user_id = callback.from_user.id
    url = user_links.get(user_id)

    if not url:
        await callback.answer("Havola topilmadi, iltimos qaytadan yuboring.", show_alert=True)
        return

    mode = "mp3" if callback.data == "dl_mp3" else "video"
    await callback.answer()
    status_msg = await callback.message.edit_text("⏳ Yuklanmoqda, biroz kuting...")

    prefix = f"{user_id}_{callback.message.message_id}"

    try:
        file_path = await asyncio.to_thread(download_media, url, mode, prefix)
        size_mb = os.path.getsize(file_path) / (1024 * 1024)

        if size_mb > 49.5:
            await status_msg.edit_text(
                f"❌ Fayl hajmi {size_mb:.1f} MB — Telegram bot 50 MB dan katta fayl yubora olmaydi. "
                "MP3 formatini tanlab ko‘ring."
            )
            return

        media = FSInputFile(file_path)
        if mode == "mp3":
            await callback.message.answer_audio(media)
        else:
            await callback.message.answer_video(media)

        await status_msg.delete()

    except Exception as e:
        await status_msg.edit_text(f"❌ Yuklashda xatolik yuz berdi:\n`{e}`", parse_mode="Markdown")
    finally:
        for f in glob.glob(os.path.join(DOWNLOAD_DIR, f"{prefix}.*")):
            if os.path.exists(f):
                os.remove(f)


async def main():
    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
