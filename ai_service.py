"""
AI Service — Video Summarization + Subtitle Translation
Uses Anthropic Claude API for smart content processing.
"""
import asyncio
import logging
import os
from pathlib import Path
from typing import Optional
import json

logger = logging.getLogger(__name__)

# ─── Summarization ────────────────────────────────────────────────────────────
async def summarize_video(info: dict) -> str:
    """
    Generate a smart Arabic summary from video metadata + description.
    Uses Claude API if key is available, falls back to structured summary.
    """
    title       = info.get("title", "")
    description = (info.get("description") or "")[:3000]
    channel     = info.get("uploader") or info.get("channel") or "غير معروف"
    duration    = info.get("duration", 0)
    tags        = ", ".join((info.get("tags") or [])[:10])
    views       = info.get("view_count", 0)
    upload_date = info.get("upload_date", "")

    api_key = os.getenv("ANTHROPIC_API_KEY", "")

    if api_key:
        try:
            import httpx
            prompt = f"""أنت مساعد ذكي. بناءً على بيانات الفيديو التالية، اكتب ملخصاً شاملاً باللغة العربية في 5-8 نقاط واضحة:

العنوان: {title}
القناة: {channel}
الوصف: {description}
الوسوم: {tags}

المطلوب:
1. ملخص الفيديو (2-3 جمل)
2. أبرز النقاط (5 نقاط كحد أقصى)
3. الجمهور المستهدف
4. التقييم العام (من 5)

أجب بصيغة JSON فقط بدون backticks."""

            async with httpx.AsyncClient(timeout=30) as client:
                r = await client.post(
                    "https://api.anthropic.com/v1/messages",
                    headers={
                        "x-api-key": api_key,
                        "anthropic-version": "2023-06-01",
                        "content-type": "application/json",
                    },
                    json={
                        "model": "claude-haiku-4-5-20251001",
                        "max_tokens": 800,
                        "messages": [{"role": "user", "content": prompt}]
                    }
                )
                if r.status_code == 200:
                    text = r.json()["content"][0]["text"]
                    data = json.loads(text)
                    points = "\n".join(f"  • {p}" for p in data.get("أبرز النقاط", []))
                    return (
                        f"🤖 *ملخص ذكي للفيديو*\n\n"
                        f"📝 {data.get('ملخص الفيديو','')}\n\n"
                        f"🎯 *أبرز النقاط:*\n{points}\n\n"
                        f"👥 {data.get('الجمهور المستهدف','')}\n"
                        f"⭐ التقييم: {data.get('التقييم العام','—')}/5"
                    )
        except Exception as e:
            logger.warning(f"AI summary failed: {e}")

    # ── Fallback: structured metadata summary ────────────────────────────────
    h, m, s = duration // 3600, (duration % 3600) // 60, duration % 60
    dur_str = f"{h}س {m}د" if h else f"{m}د {s}ث"
    views_str = f"{views:,}" if views else "غير معروف"
    date_str = f"{upload_date[:4]}/{upload_date[4:6]}/{upload_date[6:]}" if len(upload_date) == 8 else "—"

    desc_short = description[:400].strip().replace("\n", " ")
    if len(description) > 400:
        desc_short += "..."

    return (
        f"📋 *معلومات الفيديو*\n\n"
        f"🎬 *{title}*\n"
        f"👤 القناة: {channel}\n"
        f"⏱ المدة: {dur_str}\n"
        f"👁 المشاهدات: {views_str}\n"
        f"📅 تاريخ النشر: {date_str}\n\n"
        f"📝 *الوصف:*\n{desc_short or 'لا يوجد وصف'}"
    )

# ─── Subtitle download + translation ─────────────────────────────────────────
async def get_subtitles(url: str, lang: str = "ar") -> Optional[Path]:
    """
    Try to download subtitles (auto-generated or manual) in requested lang.
    Returns .srt path or None.
    """
    import yt_dlp
    import tempfile
    from config import TMP_DIR

    tmp = Path(tempfile.mkdtemp(dir=TMP_DIR))
    opts = {
        "quiet": True,
        "no_warnings": True,
        "writesubtitles": True,
        "writeautomaticsub": True,
        "subtitleslangs": [lang, "en"],
        "subtitlesformat": "srt",
        "skip_download": True,
        "outtmpl": str(tmp / "sub.%(ext)s"),
    }
    try:
        loop = asyncio.get_event_loop()
        with yt_dlp.YoutubeDL(opts) as ydl:
            await loop.run_in_executor(None, lambda: ydl.download([url]))
        subs = list(tmp.glob("*.srt"))
        if subs:
            return subs[0]
        # try vtt
        vtts = list(tmp.glob("*.vtt"))
        if vtts:
            # convert vtt -> srt with ffmpeg
            srt_out = tmp / "sub.srt"
            cmd = ["ffmpeg", "-y", "-i", str(vtts[0]), str(srt_out)]
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.DEVNULL,
                stderr=asyncio.subprocess.DEVNULL)
            await proc.wait()
            return srt_out if srt_out.exists() else None
    except Exception as e:
        logger.error(f"get_subtitles: {e}")
    return None

async def embed_subtitles(video: Path, sub: Path) -> Optional[Path]:
    """Burn subtitles into video."""
    out = video.parent / "with_subs.mp4"
    cmd = [
        "ffmpeg", "-y", "-i", str(video),
        "-vf", f"subtitles={str(sub)}:force_style='FontSize=18,PrimaryColour=&HFFFFFF'",
        "-c:a", "copy",
        str(out)
    ]
    proc = await asyncio.create_subprocess_exec(
        *cmd,
        stdout=asyncio.subprocess.DEVNULL,
        stderr=asyncio.subprocess.DEVNULL)
    await proc.wait()
    return out if out.exists() else None

# ─── Language codes ───────────────────────────────────────────────────────────
SUBTITLE_LANGS = {
    "ar": "🇸🇦 العربية",
    "en": "🇺🇸 الإنجليزية",
    "fr": "🇫🇷 الفرنسية",
    "de": "🇩🇪 الألمانية",
    "es": "🇪🇸 الإسبانية",
    "tr": "🇹🇷 التركية",
    "ru": "🇷🇺 الروسية",
    "ja": "🇯🇵 اليابانية",
    "zh": "🇨🇳 الصينية",
    "ko": "🇰🇷 الكورية",
}
