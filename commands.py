"""
Commands Handler — /start /help /monitor /history /search /stats
"""
import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes
from services.database import (upsert_user, get_history, get_stats,
                                add_monitor, get_monitors, delete_monitor,
                                count_monitors)
from services.downloader import fetch_info, get_latest_video, fmt_dur
from config import MAX_MONITORS, PLATFORM_ICONS, YOUTUBE_API_KEY
import httpx

logger = logging.getLogger(__name__)

# ─── /start ──────────────────────────────────────────────────────────────────
async def cmd_start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    upsert_user(user.id, user.username or "")
    name = user.first_name or "صديقي"
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton("📋 المنصات", callback_data="cmd_platforms"),
         InlineKeyboardButton("📖 المساعدة", callback_data="cmd_help")],
        [InlineKeyboardButton("📡 قنواتي المراقبة", callback_data="cmd_monitors"),
         InlineKeyboardButton("📊 إحصائياتي", callback_data="cmd_stats")],
    ])
    await update.message.reply_text(
        f"👋 أهلاً *{name}!*\n\n"
        "🎬 *بوت تحميل الفيديوهات المتطور*\n\n"
        "✨ *الإمكانيات:*\n"
        "• تحميل من +1000 موقع بدون علامة مائية\n"
        "• ✂️ استخراج مقاطع مخصصة\n"
        "• 🤖 تلخيص ذكي بالذكاء الاصطناعي\n"
        "• 📋 تحميل قوائم التشغيل كـ ZIP\n"
        "• ⭕ فيديو دائري لتيليغرام\n"
        "• 🚫 حذف إعلانات صناع المحتوى\n"
        "• 📡 مراقبة القنوات تلقائياً\n"
        "• 🔤 دمج الترجمات\n"
        "• 📱 تحويل لصيغ ستوري/ريلز\n\n"
        "📨 *أرسل رابط أي فيديو للبدء!*",
        parse_mode="Markdown", reply_markup=kb
    )

# ─── /help ───────────────────────────────────────────────────────────────────
async def cmd_help(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    obj = update.message or update.callback_query.message
    await obj.reply_text(
        "📖 *دليل الاستخدام الكامل*\n\n"
        "1️⃣ أرسل رابط فيديو أو قائمة تشغيل\n"
        "2️⃣ ستظهر معلومات الفيديو تلقائياً\n"
        "3️⃣ اختر الجودة أو الميزة المطلوبة\n\n"
        "🎯 *خيارات التحميل:*\n"
        "• 8K/4K/1080p/720p/480p/360p — جودات متنوعة\n"
        "• 🗜 وضع التوفير — ضغط لأصغر حجم\n"
        "• 🎵 صوت MP3 فقط\n"
        "• ✂️ مقطع مخصص — حدد البداية والنهاية\n"
        "• ⭕ فيديو دائري — للرسائل الدائرية\n"
        "• 🚫 بدون إعلانات — يحذف سبونسر بلوك\n\n"
        "🤖 *ميزات الذكاء الاصطناعي:*\n"
        "• ملخص ذكي للمحتوى\n"
        "• ترجمة بـ 10 لغات مختلفة\n\n"
        "📡 *مراقبة القنوات:*\n"
        "• `/monitor <رابط_القناة>` — إضافة قناة للمراقبة\n"
        "• `/monitors` — عرض قنواتك\n\n"
        "🔍 *البحث:*\n"
        "• `/search <كلمة البحث>` — بحث داخل البوت\n\n"
        "📊 *أخرى:*\n"
        "• `/history` — آخر 10 تحميلات\n"
        "• `/stats` — إحصائياتك\n"
        "• `/platforms` — المنصات المدعومة",
        parse_mode="Markdown"
    )

# ─── /platforms ───────────────────────────────────────────────────────────────
async def cmd_platforms(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    from config import PLATFORMS
    obj = update.message or update.callback_query.message
    lines = "\n".join(
        f"{PLATFORM_ICONS.get(p,'▪️')} *{p.capitalize()}*"
        for p in PLATFORMS
    )
    await obj.reply_text(
        f"🌐 *المنصات المدعومة مباشرةً:*\n\n{lines}\n\n"
        "_وأكثر من 1000 موقع آخر عبر yt-dlp!_",
        parse_mode="Markdown"
    )

# ─── /history ────────────────────────────────────────────────────────────────
async def cmd_history(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    uid  = update.effective_user.id
    rows = get_history(uid, limit=10)
    if not rows:
        await update.message.reply_text("📭 لا يوجد سجل تحميل بعد.")
        return
    lines = []
    for i, r in enumerate(rows, 1):
        icon = PLATFORM_ICONS.get(r["platform"], "🌐")
        lines.append(f"{i}. {icon} `{r['title'][:40]}` — {r['quality']} — {r['size_mb']:.1f}MB")
    await update.message.reply_text(
        "📜 *آخر 10 تحميلات:*\n\n" + "\n".join(lines),
        parse_mode="Markdown"
    )

# ─── /stats ───────────────────────────────────────────────────────────────────
async def cmd_stats(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    uid  = update.effective_user.id
    s    = get_stats(uid)
    mon  = count_monitors(uid)
    await update.message.reply_text(
        f"📊 *إحصائياتك:*\n\n"
        f"📥 إجمالي التحميلات: *{s['total_dl']}*\n"
        f"💾 إجمالي البيانات: *{s['total_mb']:.1f} MB*\n"
        f"📡 قنوات مراقبة: *{mon}/{5}*",
        parse_mode="Markdown"
    )

# ─── /monitor <url> ───────────────────────────────────────────────────────────
async def cmd_monitor(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    uid  = update.effective_user.id
    args = ctx.args
    if not args:
        await update.message.reply_text(
            "❌ استخدام: `/monitor <رابط_القناة>`\n"
            "مثال: `/monitor https://youtube.com/@mkbhd`",
            parse_mode="Markdown"); return

    url = args[0]
    if count_monitors(uid) >= MAX_MONITORS:
        await update.message.reply_text(
            f"⚠️ وصلت للحد الأقصى ({MAX_MONITORS} قنوات).\n"
            "احذف قناة قبل إضافة أخرى."); return

    msg = await update.message.reply_text("🔍 جارٍ التحقق من القناة...")
    latest = await get_latest_video(url)
    if not latest:
        await msg.edit_text("❌ لم أستطع الوصول إلى القناة. تأكد من الرابط."); return

    # get channel name
    info = await fetch_info(url, playlist=True)
    channel_name = (info or {}).get("channel") or (info or {}).get("uploader") or url[:40]

    add_monitor(uid, url, channel_name, latest["id"], "720")
    await msg.edit_text(
        f"✅ *تمت إضافة القناة للمراقبة!*\n\n"
        f"📺 {channel_name}\n"
        f"🎬 آخر فيديو: _{latest['title'][:60]}_\n\n"
        f"سأُخطرك فور نشر فيديو جديد وأحمّله تلقائياً! 🔔",
        parse_mode="Markdown"
    )

# ─── /monitors ────────────────────────────────────────────────────────────────
async def cmd_monitors(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    uid  = update.effective_user.id
    rows = get_monitors(uid)
    if not rows:
        await update.message.reply_text(
            "📭 لا توجد قنوات مراقبة.\n"
            "أضف قناة بـ `/monitor <رابط>`", parse_mode="Markdown"); return

    kb_rows = []
    text = "📡 *قنوات المراقبة:*\n\n"
    for r in rows:
        text += f"• *{r['channel_name']}*\n"
        kb_rows.append([
            InlineKeyboardButton(f"🗑 حذف {r['channel_name'][:20]}",
                                 callback_data=f"del_monitor_{r['id']}")
        ])
    await update.message.reply_text(text, parse_mode="Markdown",
                                    reply_markup=InlineKeyboardMarkup(kb_rows))

async def handle_del_monitor(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q   = update.callback_query
    uid = update.effective_user.id
    await q.answer()
    mid = int(q.data.split("_")[-1])
    delete_monitor(mid, uid)
    await q.message.edit_text("✅ تم حذف القناة من المراقبة.")

# ─── /search <query> ─────────────────────────────────────────────────────────
async def cmd_search(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    args = ctx.args
    if not args:
        await update.message.reply_text(
            "🔍 استخدام: `/search <كلمة البحث>`\n"
            "مثال: `/search أفضل طريقة تعلم البرمجة`",
            parse_mode="Markdown"); return

    query = " ".join(args)
    msg   = await update.message.reply_text(f"🔍 جارٍ البحث عن: _{query}_...",
                                            parse_mode="Markdown")

    results = await _youtube_search(query)
    if not results:
        await msg.edit_text("❌ لم يُعثر على نتائج."); return

    kb_rows = []
    text = f"🔍 *نتائج البحث عن:* _{query}_\n\n"
    for i, r in enumerate(results[:5], 1):
        dur = fmt_dur(r.get("duration", 0))
        text += f"*{i}.* {r['title'][:55]}\n👤 {r['channel']} · ⏱ {dur}\n\n"
        kb_rows.append([
            InlineKeyboardButton(f"📥 {i}. {r['title'][:30]}...",
                                 callback_data=f"search_pick_{r['id']}")
        ])
    kb_rows.append([InlineKeyboardButton("❌ إغلاق", callback_data="cancel")])
    # cache results
    ctx.user_data["search_results"] = {r["id"]: r for r in results}
    await msg.edit_text(text, parse_mode="Markdown",
                        reply_markup=InlineKeyboardMarkup(kb_rows))

async def handle_search_pick(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    """User picked a search result — treat as URL submission."""
    q    = update.callback_query
    vid_id = q.data.split("_")[-1]
    await q.answer()
    url = f"https://youtube.com/watch?v={vid_id}"
    # inject URL as a fake message for url_handler
    update.message = q.message
    # Re-use URL handler
    from handlers.url_handler import handle_url
    class FakeMsg:
        text = url
        async def reply_text(self, *a, **kw):
            return await q.message.reply_text(*a, **kw)
        async def reply_photo(self, *a, **kw):
            return await q.message.reply_photo(*a, **kw)
    update._message = FakeMsg()
    # simpler: just fetch + show
    from services.downloader import fetch_info
    from services.database import save_session
    info = await fetch_info(url)
    if not info:
        await q.message.reply_text("❌ فشل جلب معلومات الفيديو."); return
    title = (info.get("title") or "")[:70]
    save_session(update.effective_user.id, {
        "url": url, "type": "single", "title": title,
        "platform": "youtube", "duration": info.get("duration", 0),
        "info": {"title": title, "description": info.get("description",""),
                 "uploader": info.get("uploader",""), "duration": info.get("duration",0),
                 "view_count": info.get("view_count",0), "tags": info.get("tags",[]),
                 "upload_date": info.get("upload_date","")}
    })
    from handlers.url_handler import _quality_kb
    caption = (
        f"🔴 *{title}*\n\n"
        f"👤 {info.get('uploader','')}\n"
        f"⏱ {fmt_dur(info.get('duration',0))}\n\n"
        f"🎯 *اختر جودة التحميل:*"
    )
    thumb = info.get("thumbnail")
    if thumb:
        await q.message.reply_photo(photo=thumb, caption=caption,
                                    parse_mode="Markdown", reply_markup=_quality_kb())
    else:
        await q.message.reply_text(caption, parse_mode="Markdown",
                                   reply_markup=_quality_kb())

# ─── YouTube search (yt-dlp fallback, no API key needed) ─────────────────────
async def _youtube_search(query: str) -> list:
    import asyncio, yt_dlp
    opts = {
        "quiet": True, "no_warnings": True,
        "extract_flat": True, "playlistend": 5,
    }
    search_url = f"ytsearch5:{query}"
    try:
        loop = asyncio.get_event_loop()
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = await loop.run_in_executor(
                None, lambda: ydl.extract_info(search_url, download=False))
        results = []
        for e in (info.get("entries") or []):
            results.append({
                "id":       e.get("id",""),
                "title":    e.get("title",""),
                "channel":  e.get("uploader") or e.get("channel",""),
                "duration": e.get("duration", 0),
                "thumbnail":e.get("thumbnail",""),
            })
        return results
    except Exception as e:
        logger.error(f"youtube_search: {e}")
        return []
