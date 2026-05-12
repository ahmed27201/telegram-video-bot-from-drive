"""
Monitor Service — Background channel watcher
Polls registered channels every MONITOR_INTERVAL seconds,
sends new videos to subscribed users automatically.
"""
import asyncio
import logging
from telegram import Bot
from telegram.error import TelegramError
from config import MONITOR_INTERVAL, MAX_FILE_MB
from services.database import get_all_monitors, update_monitor_last
from services.downloader import get_latest_video, download_video, file_mb, fmt_size

logger = logging.getLogger(__name__)

async def monitor_loop(bot: Bot):
    """Infinite loop — runs as a background asyncio task."""
    logger.info("📡 Monitor loop started")
    while True:
        try:
            await _check_all(bot)
        except Exception as e:
            logger.error(f"monitor_loop error: {e}")
        await asyncio.sleep(MONITOR_INTERVAL)

async def _check_all(bot: Bot):
    monitors = get_all_monitors()
    if not monitors:
        return
    logger.info(f"🔍 Checking {len(monitors)} monitor(s)...")
    for m in monitors:
        try:
            await _check_one(bot, m)
            await asyncio.sleep(3)  # be polite to yt-dlp
        except Exception as e:
            logger.error(f"check monitor {m['id']}: {e}")

async def _check_one(bot: Bot, m):
    vid = await get_latest_video(m["channel_url"])
    if not vid:
        return
    if vid["id"] == m["last_vid"]:
        return  # nothing new

    # New video detected!
    logger.info(f"🆕 New video for uid={m['uid']}: {vid['title']}")
    update_monitor_last(m["id"], vid["id"])

    # Notify user first (instant)
    try:
        await bot.send_message(
            chat_id=m["uid"],
            text=(
                f"🔔 *فيديو جديد من {m['channel_name']}!*\n\n"
                f"🎬 {vid['title']}\n\n"
                f"⏳ جارٍ التحميل تلقائياً بجودة {m['quality']}p..."
            ),
            parse_mode="Markdown"
        )
    except TelegramError as e:
        logger.warning(f"notify send failed: {e}")
        return

    # Download
    path = await download_video(vid["url"], m["quality"])
    if not path or not path.exists():
        await bot.send_message(
            chat_id=m["uid"],
            text=f"❌ فشل تحميل الفيديو الجديد:\n{vid['title']}"
        )
        return

    mb = file_mb(path)
    if mb > MAX_FILE_MB:
        await bot.send_message(
            chat_id=m["uid"],
            text=(
                f"⚠️ الفيديو الجديد كبير جداً ({mb:.1f} MB).\n"
                f"🔗 رابط مباشر: {vid['url']}"
            )
        )
        path.unlink(missing_ok=True)
        return

    caption = (
        f"📡 *{m['channel_name']}*\n"
        f"🎬 {vid['title']}\n"
        f"📦 {fmt_size(path.stat().st_size)}"
    )
    try:
        with open(path, "rb") as f:
            await bot.send_video(
                chat_id=m["uid"],
                video=f,
                caption=caption,
                parse_mode="Markdown",
                supports_streaming=True
            )
    except TelegramError as e:
        logger.error(f"send monitored video: {e}")
        await bot.send_message(
            chat_id=m["uid"],
            text=f"❌ فشل إرسال الفيديو: {str(e)[:200]}"
        )
    finally:
        path.unlink(missing_ok=True)
        # cleanup parent tmp dir if empty
        try:
            path.parent.rmdir()
        except Exception:
            pass
