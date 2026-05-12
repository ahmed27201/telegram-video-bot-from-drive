"""
╔══════════════════════════════════════════════════════════════╗
║   Advanced Telegram Video Downloader Bot — Main Entry Point  ║
║   Features: AI Summary · Clip Extraction · SponsorBlock      ║
║             Playlist ZIP · Note Video · Monitor · Search     ║
╚══════════════════════════════════════════════════════════════╝
"""
import asyncio
import logging
import os
from telegram import Update
from telegram.ext import (
    Application, CommandHandler, MessageHandler,
    CallbackQueryHandler, ContextTypes, filters,
)

from config import BOT_TOKEN, TMP_DIR
from services.database import init_db
from services.monitor import monitor_loop
from handlers.commands import (
    cmd_start, cmd_help, cmd_platforms, cmd_history,
    cmd_stats, cmd_monitor, cmd_monitors,
    cmd_search, handle_del_monitor, handle_search_pick,
)
from handlers.url_handler import handle_url
from handlers.callback_handler import (
    handle_callback, handle_compress, handle_clip_input,
)

logging.basicConfig(
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)
os.makedirs(TMP_DIR, exist_ok=True)

# ─── Inline callback router ───────────────────────────────────────────────────
async def master_callback(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    data = update.callback_query.data

    # command-panel shortcuts
    if data == "cmd_platforms": await cmd_platforms(update, ctx); return
    if data == "cmd_help":      await cmd_help(update, ctx);      return
    if data == "cmd_monitors":  await cmd_monitors(update, ctx);  return
    if data == "cmd_stats":     await cmd_stats(update, ctx);     return

    # delete monitor
    if data.startswith("del_monitor_"):
        await handle_del_monitor(update, ctx); return

    # search result pick
    if data.startswith("search_pick_"):
        await handle_search_pick(update, ctx); return

    # compress
    if data == "do_compress":
        await handle_compress(update, ctx); return

    # everything else (dl_*, pl_*, ai_*, sub_*, fmt_*, cancel)
    await handle_callback(update, ctx)

# ─── Text router — decides between URL and clip-time input ───────────────────
async def text_router(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    from services.database import get_session
    uid     = update.effective_user.id
    session = get_session(uid)
    if session and session.get("awaiting") in ("clip_start", "clip_end"):
        await handle_clip_input(update, ctx)
    else:
        await handle_url(update, ctx)

# ─── Post-init: start monitor background task ─────────────────────────────────
async def post_init(app: Application):
    asyncio.create_task(monitor_loop(app.bot))
    logger.info("✅ Monitor loop scheduled.")

# ─── Build and run ────────────────────────────────────────────────────────────
def main():
    init_db()
    logger.info("✅ Database initialized.")

    app = (
        Application.builder()
        .token(BOT_TOKEN)
        .post_init(post_init)
        .build()
    )

    # Commands
    app.add_handler(CommandHandler("start",     cmd_start))
    app.add_handler(CommandHandler("help",      cmd_help))
    app.add_handler(CommandHandler("platforms", cmd_platforms))
    app.add_handler(CommandHandler("history",   cmd_history))
    app.add_handler(CommandHandler("stats",     cmd_stats))
    app.add_handler(CommandHandler("monitor",   cmd_monitor))
    app.add_handler(CommandHandler("monitors",  cmd_monitors))
    app.add_handler(CommandHandler("search",    cmd_search))

    # Inline buttons — single master router
    app.add_handler(CallbackQueryHandler(master_callback))

    # Text messages (URLs + clip-time inputs)
    app.add_handler(MessageHandler(
        filters.TEXT & ~filters.COMMAND, text_router))

    logger.info("🤖 البوت يعمل...")
    app.run_polling(drop_pending_updates=True, allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()
