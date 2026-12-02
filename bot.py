import os
import asyncio
import uuid
import threading
from http.server import HTTPServer, BaseHTTPRequestHandler
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import CommandStart
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
import yt_dlp

# Render uchun kichik veb-server (bot o'chib qolmasligi uchun)
class SimpleHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"Bot is running 24/7!")

def run_web():
    port = int(os.environ.get("PORT", 8080))
    server = HTTPServer(("0.0.0.0", port), SimpleHandler)
    server.serve_forever()

threading.Thread(target=run_web, daemon=True).start()


TOKEN = "9144617051:AAFTTk0XVW-jD1E6iaRe8BqCJgTov5zOQ5o"

bot = Bot(token=TOKEN)
dp = Dispatcher()
user_links = {}

@dp.message(CommandStart())
async def start_cmd(message: types.Message):
    await message.answer("Salom! Menga YouTube video havolasini (link) yuboring. Men sizga video yoki musiqa (MP3) formatini tanlash imkonini beraman.")

@dp.message(F.text.contains("youtube.com") | F.text.contains("youtu.be"))
async def ask_format(message: types.Message):
    url = message.text.strip()
    req_id = str(uuid.uuid4())[:8]
    user_links[req_id] = url

    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="🎬 Video (MP4)", callback_data=f"vid_{req_id}"),
            InlineKeyboardButton(text="🎵 Musiqa (MP3)", callback_data=f"aud_{req_id}")
        ]
    ])
    await message.answer("Qaysi formatda yuklab olmoqchisiz?", reply_markup=keyboard)

@dp.callback_query(F.data.startswith("vid_") | F.data.startswith("aud_"))
async def process_download(callback: types.CallbackQuery):
    action, req_id = callback.data.split("_")
    url = user_links.get(req_id)

    if not url:
        await callback.answer("Havola eskirgan, iltimos qaytadan yuboring.", show_alert=True)
        return

    await callback.message.edit_text("⏳ Yuklanmoqda, biroz kuting...")
    file_id = str(uuid.uuid4())[:8]
    filename = ""

    try:
        if action == "vid":
            filename = f"{file_id}.mp4"
            ydl_opts = {
                'format': 'best[ext=mp4][filesize<50M]/best[ext=mp4]',
                'outtmpl': filename,
            }
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                ydl.download([url])

            video_file = types.FSInputFile(filename)
            await callback.message.answer_video(video_file, caption="Marhamat, videongiz! 🎬")

        elif action == "aud":
            filename = f"{file_id}.mp3"
            ydl_opts = {
                'format': 'bestaudio/best',
                'outtmpl': f"{file_id}.%(ext)s",
                'postprocessors': [{
                    'key': 'FFmpegExtractAudio',
                    'preferredcodec': 'mp3',
                    'preferredquality': '192',
                }],
            }
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                ydl.download([url])

            audio_file = types.FSInputFile(filename)
            await callback.message.answer_audio(audio_file, caption="Marhamat, musiqangiz! 🎵")

        if filename and os.path.exists(filename):
            os.remove(filename)
        await callback.message.delete()

    except Exception as e:
        await callback.message.edit_text(f"❌ Xatolik yuz berdi:\n{e}")
        if filename and os.path.exists(filename):
            os.remove(filename)

async def main():
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())