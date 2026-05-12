"""
URL Handler — detects links, fetches info, shows quality keyboard
"""
import re
import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes
from services.database import upsert_user, save_session, clear_session
from services.downloader import fetch_info, fmt_dur
from config import PLATFORMS, PLATFORM_ICONS, QUALITIES, SOCIAL_FORMATS

logger = logging.getLogger(__name__)

def detect_platform(url: str) -> str:
    url_l = url.lower()
    for p, domains in PLATFORMS.items():
        if any(d in url_l for d in domains):
            return p
    return "unknown"

def is_playlist_url(url: str) -> bool:
    return any(x in url.lower() for x in ["playlist?list=", "/playlist/", "/channel/", "/@", "/c/", "youtube.com/user/"])

def _quality_kb(extras: list = None) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton("🔮 8K/4K HDR", callback_data="dl_8k"),
         InlineKeyboardButton("📺 1080p",      callback_data="dl_1080")],
        [InlineKeyboardButton("🎬 720p HD",    callback_data="dl_720"),
         InlineKeyboardButton("📱 480p",        callback_data="dl_480")],
        [InlineKeyboardButton("💾 360p",        callback_data="dl_360"),
         InlineKeyboardButton("🗜 توفير",       callback_data="dl_save")],
        [InlineKeyboardButton("🎵 صوت MP3",    callback_data="dl_audio"),
         InlineKeyboardButton("✂️ مقطع مخصص",  callback_data="dl_clip")],
        [InlineKeyboardButton("⭕ فيديو دائري", callback_data="dl_note"),
         InlineKeyboardButton("🤖 ملخص ذكي",   callback_data="ai_summary")],
        [InlineKeyboardButton("📋 ترجمة",      callback_data="ai_subs"),
         InlineKeyboardButton("🚫 بدون إعلانات",callback_data="dl_nosponsor")],
    ]
    if extras:
        rows.extend(extras)
    rows.append([InlineKeyboardButton("❌ إلغاء", callback_data="cancel")])
    return InlineKeyboardMarkup(rows)

def _playlist_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("📁 تحميل كـ ZIP",   callback_data="pl_zip"),
         InlineKeyboardButton("📤 فيديوهات منفصلة", callback_data="pl_separate")],
        [InlineKeyboardButton("🎵 كل ملفات MP3",  callback_data="pl_audio")],
        [InlineKeyboardButton("❌ إلغاء",           callback_data="cancel")],
    ])

async def handle_url(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    url  = update.message.text.strip()

    if not re.match(r"https?://", url):
        await update.message.reply_text(
            "❌ أرسل رابطاً صحيحاً يبدأ بـ http أو https")
        return

    upsert_user(user.id, user.username or "")
    platform = detect_platform(url)
    icon = PLATFORM_ICONS.get(platform, "🌐")
    is_pl = is_playlist_url(url)

    status = await update.message.reply_text(
        f"{icon} جارٍ تحليل الرابط من *{platform.capitalize()}*...",
        parse_mode="Markdown")

    info = await fetch_info(url, playlist=is_pl)
    if not info:
        await status.edit_text("❌ تعذّر جلب معلومات الرابط. تأكد منه.")
        return

    # ── Playlist ──────────────────────────────────────────────────────────
    if is_pl or info.get("_type") == "playlist":
        entries = info.get("entries") or []
        count   = len(entries)
        name    = info.get("title") or info.get("channel") or "قائمة تشغيل"

        save_session(user.id, {
            "url": url, "type": "playlist",
            "title": name, "platform": platform, "count": count
        })

        text = (
            f"📚 *قائمة تشغيل مكتشفة!*\n\n"
            f"📋 الاسم: {name}\n"
            f"🎞 عدد الفيديوهات: {count}\n"
            f"🌐 المنصة: {platform.capitalize()}\n\n"
            f"كيف تريد تحميلها؟"
        )
        await status.edit_text(text, parse_mode="Markdown",
                               reply_markup=_playlist_kb())
        return

    # ── Single video ──────────────────────────────────────────────────────
    title     = (info.get("title") or "بدون عنوان")[:70]
    duration  = info.get("duration", 0)
    uploader  = info.get("uploader") or info.get("channel") or "غير معروف"
    views     = info.get("view_count", 0)
    likes     = info.get("like_count", 0)
    thumbnail = info.get("thumbnail")

    save_session(user.id, {
        "url": url, "type": "single",
        "title": title, "platform": platform,
        "duration": duration, "info": {
            "title": title,
            "description": info.get("description",""),
            "uploader": uploader,
            "duration": duration,
            "view_count": views,
            "tags": info.get("tags", []),
            "upload_date": info.get("upload_date",""),
        }
    })

    views_str = f"{views:,}" if views else "—"
    likes_str = f"{likes:,}" if likes else "—"

    caption = (
        f"{icon} *{title}*\n\n"
        f"👤 {uploader}\n"
        f"⏱ {fmt_dur(duration)}  "
        f"👁 {views_str}  "
        f"❤️ {likes_str}\n"
        f"🌐 {platform.capitalize()}\n\n"
        f"🎯 *اختر نوع التحميل:*"
    )

    kb = _quality_kb()
    try:
        await status.delete()
        if thumbnail:
            await update.message.reply_photo(
                photo=thumbnail, caption=caption,
                parse_mode="Markdown", reply_markup=kb)
        else:
            await update.message.reply_text(
                caption, parse_mode="Markdown", reply_markup=kb)
    except Exception:
        await status.edit_text(caption, parse_mode="Markdown", reply_markup=kb)
