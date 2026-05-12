"""
Callback Handler — processes all InlineKeyboard button presses
Covers: download qualities, clip, note, social format, AI features, playlists
"""
import asyncio
import logging
import zipfile
from pathlib import Path
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes
from telegram.constants import ChatAction

from services.database import (get_session, clear_session, save_session,
                                log_download)
from services.downloader import (download_video, download_clip, download_audio,
                                 download_note_video, download_playlist,
                                 convert_social_format, compress_video,
                                 file_mb, fmt_size)
from services.ai_service import summarize_video, get_subtitles, embed_subtitles, SUBTITLE_LANGS
from config import MAX_FILE_MB, QUALITIES, SOCIAL_FORMATS

logger = logging.getLogger(__name__)

# ─── helpers ─────────────────────────────────────────────────────────────────
async def _edit(msg, text, kb=None, md=True):
    try:
        kw = {"parse_mode": "Markdown"} if md else {}
        if kb:
            kw["reply_markup"] = kb
        if msg.caption is not None:
            await msg.edit_caption(caption=text[:1024], **kw)
        else:
            await msg.edit_text(text[:4096], **kw)
    except Exception:
        pass

async def _send_video(msg, path: Path, caption: str, note=False):
    with open(path, "rb") as f:
        if note:
            await msg.reply_video_note(video_note=f)
        else:
            await msg.reply_video(video=f, caption=caption,
                                  parse_mode="Markdown",
                                  supports_streaming=True)

async def _send_audio(msg, path: Path, caption: str, title: str):
    with open(path, "rb") as f:
        await msg.reply_audio(audio=f, caption=caption,
                              parse_mode="Markdown", title=title[:64])

def _over_limit(path: Path) -> bool:
    return file_mb(path) > MAX_FILE_MB

# ─── Main dispatcher ──────────────────────────────────────────────────────────
async def handle_callback(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q    = update.callback_query
    data = q.data
    uid  = update.effective_user.id
    await q.answer()

    # ── Cancel ────────────────────────────────────────────────────────────
    if data == "cancel":
        clear_session(uid)
        await _edit(q.message, "❌ تم الإلغاء.")
        return

    # ── AI Summary ───────────────────────────────────────────────────────
    if data == "ai_summary":
        session = get_session(uid)
        if not session:
            await _edit(q.message, "❌ انتهت الجلسة، أعد إرسال الرابط."); return
        await _edit(q.message, "🤖 جارٍ التحليل الذكي للفيديو...")
        from services.ai_service import summarize_video
        summary = await summarize_video(session.get("info", {}))
        await q.message.reply_text(summary, parse_mode="Markdown")
        await _edit(q.message, "✅ تم إنشاء الملخص الذكي.")
        return

    # ── Subtitles language picker ─────────────────────────────────────────
    if data == "ai_subs":
        kb = InlineKeyboardMarkup([
            [InlineKeyboardButton(v, callback_data=f"sub_{k}")]
            for k, v in SUBTITLE_LANGS.items()
        ] + [[InlineKeyboardButton("❌ إلغاء", callback_data="cancel")]])
        await _edit(q.message, "🌍 اختر لغة الترجمة:", kb=kb)
        return

    if data.startswith("sub_"):
        lang    = data[4:]
        session = get_session(uid)
        if not session:
            await _edit(q.message, "❌ انتهت الجلسة."); return
        url   = session["url"]
        title = session.get("title", "فيديو")
        await _edit(q.message, f"📥 جارٍ جلب ترجمة {SUBTITLE_LANGS.get(lang,lang)}...")
        sub = await get_subtitles(url, lang)
        if not sub:
            await q.message.reply_text(
                "⚠️ لا تتوفر ترجمة لهذه اللغة أو الفيديو.\n"
                "جرب لغة أخرى أو تأكد من توفر الترجمة على المنصة.")
            await _edit(q.message, "🎯 *اختر نوع التحميل:*")
            return
        # Ask: embed or send as file?
        save_session(uid, {**session, "sub_path": str(sub), "sub_lang": lang})
        kb = InlineKeyboardMarkup([
            [InlineKeyboardButton("🔤 دمج في الفيديو", callback_data="sub_embed"),
             InlineKeyboardButton("📄 ملف .srt منفصل", callback_data="sub_file")],
            [InlineKeyboardButton("❌ إلغاء", callback_data="cancel")],
        ])
        await _edit(q.message, "✅ تم جلب الترجمة. كيف تريدها؟", kb=kb)
        return

    if data in ("sub_embed", "sub_file"):
        session = get_session(uid)
        sub_path = Path(session.get("sub_path", ""))
        url   = session["url"]
        title = session.get("title", "فيديو")
        if data == "sub_file":
            if sub_path.exists():
                with open(sub_path, "rb") as f:
                    await q.message.reply_document(document=f, filename=f"{title}.srt",
                                                   caption="📄 ملف الترجمة")
            await _edit(q.message, "✅ تم إرسال ملف الترجمة.")
            return
        # embed: download video first then burn subs
        await _edit(q.message, "⏳ جارٍ تحميل الفيديو ودمج الترجمة...")
        vid = await download_video(url, "720")
        if not vid:
            await q.message.reply_text("❌ فشل تحميل الفيديو."); return
        result = await embed_subtitles(vid, sub_path)
        if not result:
            await q.message.reply_text("❌ فشل دمج الترجمة."); return
        if _over_limit(result):
            await q.message.reply_text(f"❌ الملف كبير ({file_mb(result):.1f} MB). جرب 480p.")
            return
        await _edit(q.message, "📤 جارٍ الإرسال...")
        await _send_video(q.message, result,
                          f"🎬 *{title}*\n🔤 مع الترجمة المدمجة")
        _cleanup(result)
        return

    # ── Clip: ask for times ───────────────────────────────────────────────
    if data == "dl_clip":
        session = get_session(uid)
        if not session:
            await _edit(q.message, "❌ انتهت الجلسة."); return
        dur = session.get("duration", 0)
        save_session(uid, {**session, "awaiting": "clip_start"})
        await _edit(q.message,
            f"✂️ *تحميل مقطع مخصص*\n\n"
            f"⏱ مدة الفيديو: {_fmt(dur)}\n\n"
            f"أرسل وقت *البداية* بصيغة `1:30` أو `90` (ثانية):")
        return

    # ── Note video ────────────────────────────────────────────────────────
    if data == "dl_note":
        session = get_session(uid)
        if not session:
            await _edit(q.message, "❌ انتهت الجلسة."); return
        await _edit(q.message, "⭕ جارٍ إنشاء الفيديو الدائري (max 59s)...")
        path = await download_note_video(session["url"])
        if not path:
            await q.message.reply_text("❌ فشل إنشاء الفيديو الدائري."); return
        await q.message.chat.send_action(ChatAction.UPLOAD_VIDEO)
        with open(path, "rb") as f:
            await q.message.reply_video_note(video_note=f)
        _cleanup(path)
        await _edit(q.message, "✅ تم إرسال الفيديو الدائري!")
        return

    # ── Social format convert ─────────────────────────────────────────────
    if data.startswith("fmt_"):
        target  = data[4:]
        session = get_session(uid)
        src_str = session.get("downloaded_path")
        if not src_str or not Path(src_str).exists():
            await _edit(q.message, "❌ يجب تحميل الفيديو أولاً."); return
        await _edit(q.message, f"🔄 جارٍ التحويل إلى {SOCIAL_FORMATS[target]['label']}...")
        out = await convert_social_format(Path(src_str), target)
        if not out:
            await q.message.reply_text("❌ فشل التحويل."); return
        if _over_limit(out):
            await q.message.reply_text(f"❌ الملف كبير ({file_mb(out):.1f} MB)."); return
        await _send_video(q.message, out,
                          f"🎬 تم التحويل إلى {SOCIAL_FORMATS[target]['label']}")
        _cleanup(out)
        return

    # ── No-sponsor download ───────────────────────────────────────────────
    if data == "dl_nosponsor":
        session = get_session(uid)
        if not session:
            await _edit(q.message, "❌ انتهت الجلسة."); return
        await _edit(q.message, "🚫 جارٍ التحميل مع حذف الإعلانات...")
        path = await download_video(session["url"], "720", skip_sponsors=True)
        await _finish_single(q, uid, session, path, "720", nosponsor=True)
        return

    # ── Playlist callbacks ────────────────────────────────────────────────
    if data.startswith("pl_"):
        await _handle_playlist(q, uid, data)
        return

    # ── Standard quality download ─────────────────────────────────────────
    if data.startswith("dl_"):
        quality = data[3:]
        session = get_session(uid)
        if not session:
            await _edit(q.message, "❌ انتهت الجلسة، أعد إرسال الرابط."); return

        label = QUALITIES.get(quality, {}).get("label", quality)
        await _edit(q.message, f"⏳ جارٍ التحميل بجودة {label}...")
        await q.message.chat.send_action(ChatAction.UPLOAD_VIDEO)

        if quality == "audio":
            path = await download_audio(session["url"])
        else:
            path = await download_video(session["url"], quality)

        await _finish_single(q, uid, session, path, quality)
        return

# ─── Playlist handler ─────────────────────────────────────────────────────────
async def _handle_playlist(q, uid: int, data: str):
    session = get_session(uid)
    if not session:
        await _edit(q.message, "❌ انتهت الجلسة."); return
    url   = session["url"]
    title = session.get("title", "قائمة تشغيل")
    mode  = data[3:]  # zip | separate | audio

    quality = "audio" if mode == "audio" else "720"
    await _edit(q.message, f"📚 جارٍ تحميل قائمة التشغيل ({session.get('count',0)} فيديو)...")

    if mode == "audio":
        paths = await download_playlist(url, "audio")
    else:
        paths = await download_playlist(url, quality)

    if not paths:
        await q.message.reply_text("❌ فشل تحميل القائمة."); return

    if mode == "zip":
        # pack into zip
        zip_path = paths[0].parent / "playlist.zip"
        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
            for p in paths:
                zf.write(p, p.name)
        mb = file_mb(zip_path)
        if mb > MAX_FILE_MB:
            await q.message.reply_text(
                f"❌ حجم ZIP كبير جداً ({mb:.1f} MB).\n"
                "جرب تحميل الفيديوهات بشكل منفصل أو بجودة أقل.")
        else:
            with open(zip_path, "rb") as f:
                await q.message.reply_document(
                    document=f, filename=f"{title}.zip",
                    caption=f"📁 *{title}*\n{len(paths)} ملف مضغوط",
                    parse_mode="Markdown")
        _cleanup(zip_path)
    else:
        # send separately
        sent = 0
        for p in paths:
            if file_mb(p) > MAX_FILE_MB:
                await q.message.reply_text(f"⚠️ {p.name} كبير جداً، تم تخطيه.")
                continue
            try:
                with open(p, "rb") as f:
                    if mode == "audio":
                        await q.message.reply_audio(audio=f, title=p.stem[:64])
                    else:
                        await q.message.reply_video(video=f, supports_streaming=True)
                sent += 1
                await asyncio.sleep(1)
            except Exception as e:
                logger.error(f"send playlist item: {e}")
        await q.message.reply_text(f"✅ تم إرسال {sent}/{len(paths)} ملف.")

    for p in paths:
        _cleanup(p)
    clear_session(uid)

# ─── Finish single download ───────────────────────────────────────────────────
async def _finish_single(q, uid, session, path, quality, nosponsor=False):
    if not path or not path.exists():
        await q.message.reply_text("❌ فشل التحميل. المنصة قد تكون محمية أو الرابط منتهٍ.")
        clear_session(uid)
        return

    mb   = file_mb(path)
    title = session.get("title", "فيديو")

    if mb > MAX_FILE_MB:
        # offer compress
        kb = InlineKeyboardMarkup([
            [InlineKeyboardButton("🗜 ضغط الملف", callback_data="do_compress"),
             InlineKeyboardButton("❌ إلغاء",      callback_data="cancel")],
        ])
        save_session(uid, {**session, "downloaded_path": str(path)})
        await _edit(q.message,
            f"⚠️ حجم الملف ({mb:.1f} MB) يتجاوز الحد ({MAX_FILE_MB} MB).\n"
            "هل تريد ضغطه أو إلغاء؟", kb=kb)
        return

    sponsor_note = "\n🚫 تم حذف الإعلانات" if nosponsor else ""
    caption = (
        f"✅ *{title}*\n"
        f"📦 {fmt_size(path.stat().st_size)} · "
        f"🎯 {QUALITIES.get(quality,{}).get('label', quality)}"
        f"{sponsor_note}"
    )

    # offer social format conversion after sending
    save_session(uid, {**session, "downloaded_path": str(path)})

    if quality == "audio":
        await _send_audio(q.message, path, caption, title)
    else:
        await _send_video(q.message, path, caption)

        # Offer social format conversion
        fmt_kb = InlineKeyboardMarkup([
            [InlineKeyboardButton(v["label"], callback_data=f"fmt_{k}")]
            for k, v in SOCIAL_FORMATS.items()
        ] + [[InlineKeyboardButton("✅ اكتفيت شكراً", callback_data="cancel")]])
        await q.message.reply_text(
            "🔄 *هل تريد تحويله لصيغة أخرى؟*",
            parse_mode="Markdown", reply_markup=fmt_kb)
        return

    log_download(uid, session["url"], title, session.get("platform",""),
                 quality, mb)
    _cleanup(path)
    clear_session(uid)
    await _edit(q.message, "✅ تم التحميل بنجاح!")

# ─── Compress callback ────────────────────────────────────────────────────────
async def handle_compress(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q   = update.callback_query
    uid = update.effective_user.id
    await q.answer()
    session = get_session(uid)
    src = Path(session.get("downloaded_path",""))
    if not src.exists():
        await _edit(q.message, "❌ الملف لم يعد موجوداً."); return
    await _edit(q.message, "🗜 جارٍ ضغط الفيديو...")
    out = await compress_video(src, target_mb=MAX_FILE_MB - 2)
    if not out:
        await q.message.reply_text("❌ فشل الضغط."); return
    mb = file_mb(out)
    if mb > MAX_FILE_MB:
        await q.message.reply_text(f"❌ لا يزال كبيراً ({mb:.1f} MB). جرب جودة أقل.")
        return
    await _send_video(q.message, out,
                      f"🗜 مضغوط: {fmt_size(out.stat().st_size)}")
    _cleanup(out)
    _cleanup(src)
    clear_session(uid)

# ─── Clip text input handler ──────────────────────────────────────────────────
async def handle_clip_input(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    """Handles text input when bot is awaiting clip start/end times."""
    from services.downloader import parse_time
    uid  = update.effective_user.id
    text = update.message.text.strip()
    session = get_session(uid)
    if not session:
        return
    awaiting = session.get("awaiting")

    if awaiting == "clip_start":
        t = parse_time(text)
        if t is None:
            await update.message.reply_text("❌ صيغة غير صحيحة. أرسل مثلاً `1:30` أو `90`")
            return
        save_session(uid, {**session, "clip_start": t, "awaiting": "clip_end"})
        await update.message.reply_text(
            f"✅ البداية: {_fmt(t)}\n\nالآن أرسل وقت *النهاية*:", parse_mode="Markdown")
        return

    if awaiting == "clip_end":
        t = parse_time(text)
        if t is None:
            await update.message.reply_text("❌ صيغة غير صحيحة."); return
        start = session["clip_start"]
        if t <= start:
            await update.message.reply_text("❌ وقت النهاية يجب أن يكون بعد البداية."); return
        save_session(uid, {**session, "clip_end": t, "awaiting": None})
        msg = await update.message.reply_text(
            f"✂️ جارٍ استخراج المقطع من {_fmt(start)} إلى {_fmt(t)}...")
        path = await download_clip(session["url"], start, t)
        if not path:
            await msg.edit_text("❌ فشل استخراج المقطع."); return
        mb = file_mb(path)
        if mb > MAX_FILE_MB:
            await msg.edit_text(f"❌ المقطع كبير ({mb:.1f} MB). جرب نطاقاً أقصر."); return
        with open(path, "rb") as f:
            await update.message.reply_video(
                video=f, supports_streaming=True,
                caption=f"✂️ *{session['title']}*\n⏱ {_fmt(start)} ← {_fmt(t)}",
                parse_mode="Markdown")
        _cleanup(path)
        clear_session(uid)
        await msg.delete()

# ─── utils ────────────────────────────────────────────────────────────────────
def _fmt(s: int) -> str:
    m, sec = s // 60, s % 60
    return f"{m}:{sec:02d}"

def fmt_size(b: int) -> str:
    for u in ["B","KB","MB","GB"]:
        if b < 1024: return f"{b:.1f} {u}"
        b /= 1024
    return f"{b:.1f} TB"

def _cleanup(path: Path):
    try:
        path.unlink(missing_ok=True)
        path.parent.rmdir()
    except Exception:
        pass
