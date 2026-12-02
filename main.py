import asyncio
import logging
import os
import re
import tempfile
from pathlib import Path
from contextlib import asynccontextmanager

import yt_dlp
from fastapi import FastAPI, Request, HTTPException
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application, CommandHandler, MessageHandler, CallbackQueryHandler,
    ContextTypes, filters,
)

logging.basicConfig(
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    level=os.getenv("LOG_LEVEL", "INFO"),
)
log = logging.getLogger("tiktok-bot")

BOT_TOKEN = os.environ["BOT_TOKEN"].strip()
WEBHOOK_URL = os.environ["WEBHOOK_URL"].rstrip("/")
WEBHOOK_SECRET = os.environ["WEBHOOK_SECRET"].strip()
ALLOWED_USER_IDS_RAW = os.environ.get("ALLOWED_USER_IDS", "").strip()
if not ALLOWED_USER_IDS_RAW:
    raise RuntimeError("ALLOWED_USER_IDS est obligatoire (ex. 123456789).")
try:
    ALLOWED_USER_IDS = {int(v.strip()) for v in ALLOWED_USER_IDS_RAW.split(",") if v.strip()}
except ValueError as exc:
    raise RuntimeError("ALLOWED_USER_IDS doit contenir des identifiants Telegram numériques séparés par des virgules.") from exc
if not ALLOWED_USER_IDS:
    raise RuntimeError("ALLOWED_USER_IDS ne contient aucun identifiant valide.")
if " " in BOT_TOKEN or "@" in BOT_TOKEN or "token" in BOT_TOKEN.lower():
    raise RuntimeError("BOT_TOKEN semble être un texte d'exemple. Colle le vrai token fourni par @BotFather dans Render.")
MAX_FILE_MB = int(os.getenv("MAX_FILE_MB", "45"))
MAX_FILE_BYTES = MAX_FILE_MB * 1024 * 1024

# Accept TikTok links only. This is validation, not a way to bypass access controls.
TIKTOK_RE = re.compile(r"https?://(?:www\.|m\.|vm\.)?tiktok\.com/\S+", re.I)


def start_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("📥 Télécharger en qualité normale", callback_data="normal")],
        [InlineKeyboardButton("🎬 Télécharger en HD / meilleure qualité", callback_data="hd")],
    ])


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "👋 Envoie-moi un lien vers une vidéo TikTok publique, puis choisis la qualité.",
        reply_markup=None,
    )


async def handle_link(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text or ""
    match = TIKTOK_RE.search(text)
    if not match:
        await update.message.reply_text("Je reconnais uniquement les liens TikTok (https://www.tiktok.com/...).")
        return

    url = match.group(0).rstrip(".,)>]")
    context.user_data["pending_url"] = url
    await update.message.reply_text(
        "Lien reçu ! Choisis la qualité :",
        reply_markup=start_keyboard(),
    )


def download_tiktok(url: str, quality: str, output_dir: str) -> Path:
    # HD requests the best format offered by TikTok. Normal prefers <=720p when available.
    fmt = "best[height<=720]/best" if quality == "normal" else "best"
    opts = {
        "format": fmt,
        "outtmpl": str(Path(output_dir) / "%(id)s.%(ext)s"),
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
        "retries": 2,
        "socket_timeout": 20,
        "max_filesize": MAX_FILE_BYTES,
        "merge_output_format": "mp4",
    }
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=True)
        filename = Path(ydl.prepare_filename(info))
        # yt-dlp may remux/merge to mp4.
        mp4 = filename.with_suffix(".mp4")
        candidate = mp4 if mp4.exists() else filename
        if not candidate.exists():
            matches = list(Path(output_dir).glob("*"))
            if not matches:
                raise RuntimeError("Le fichier vidéo n'a pas été créé.")
            candidate = matches[0]
        if candidate.stat().st_size > MAX_FILE_BYTES:
            raise RuntimeError(f"Vidéo trop volumineuse (limite : {MAX_FILE_MB} Mo).")
        return candidate


async def quality_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    url = context.user_data.get("pending_url")
    if not url:
        await query.edit_message_text("Le lien a expiré. Envoie à nouveau ton lien TikTok.")
        return

    quality = query.data
    label = "normale" if quality == "normal" else "HD / meilleure qualité"
    status = await query.edit_message_text(f"⏳ Téléchargement en qualité {label}…")

    try:
        with tempfile.TemporaryDirectory(prefix="tiktok_") as tmp:
            video_path = await asyncio.to_thread(download_tiktok, url, quality, tmp)
            caption = "Téléchargé depuis un lien TikTok public."
            with video_path.open("rb") as video:
                await context.bot.send_video(
                    chat_id=query.message.chat_id,
                    video=video,
                    caption=caption,
                    supports_streaming=True,
                    read_timeout=120,
                    write_timeout=120,
                    connect_timeout=30,
                )
        await status.edit_text("✅ Terminé ! Envoie un autre lien quand tu veux.")
    except Exception as exc:
        log.exception("Download failed")
        message = str(exc)
        if "Unsupported URL" in message or "not available" in message.lower():
            message = "Cette vidéo n'est pas accessible au téléchargement."
        elif "File is larger" in message or "too large" in message.lower():
            message = f"La vidéo dépasse la limite de {MAX_FILE_MB} Mo de ce bot."
        else:
            message = "Impossible de récupérer cette vidéo. Vérifie que le lien est public et réessaie."
        await status.edit_text(f"❌ {message}")
    finally:
        context.user_data.pop("pending_url", None)


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Envoie un lien TikTok public, puis choisis Normal ou HD. "
        "Le bot ne contourne pas les comptes privés, les restrictions d'accès ou les protections. "
        "Télécharge uniquement les vidéos que tu as le droit d'enregistrer."
    )


telegram_app = Application.builder().token(BOT_TOKEN).build()
telegram_app.add_handler(CommandHandler("start", start))
telegram_app.add_handler(CommandHandler("help", help_command))
telegram_app.add_handler(CallbackQueryHandler(quality_callback, pattern="^(normal|hd)$"))
telegram_app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_link))


@asynccontextmanager
async def lifespan(app: FastAPI):
    await telegram_app.initialize()
    await telegram_app.start()
    await telegram_app.bot.set_webhook(
        url=f"{WEBHOOK_URL}/telegram/{WEBHOOK_SECRET}",
        secret_token=WEBHOOK_SECRET,
        allowed_updates=Update.ALL_TYPES,
    )
    log.info("Telegram webhook configured")
    yield
    await telegram_app.bot.delete_webhook()
    await telegram_app.stop()
    await telegram_app.shutdown()


api = FastAPI(title="TikTok Telegram Bot", lifespan=lifespan)


@api.get("/")
async def health():
    return {"status": "ok", "service": "tiktok-telegram-bot"}


@api.post("/telegram/{secret}")
async def telegram_webhook(secret: str, request: Request):
    if secret != WEBHOOK_SECRET:
        raise HTTPException(status_code=403, detail="Forbidden")
    telegram_secret = request.headers.get("X-Telegram-Bot-Api-Secret-Token")
    if telegram_secret != WEBHOOK_SECRET:
        raise HTTPException(status_code=403, detail="Invalid Telegram secret")
    data = await request.json()
    update = Update.de_json(data=data, bot=telegram_app.bot)
    user = update.effective_user
    if user is None or user.id not in ALLOWED_USER_IDS:
        log.warning("Update ignorée : utilisateur non autorisé (id=%s)", user.id if user else "inconnu")
        return {"ok": True}
    await telegram_app.process_update(update)
    return {"ok": True}
