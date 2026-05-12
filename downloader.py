"""
Downloader Service
Wraps yt-dlp with: clip extraction, SponsorBlock, quality presets,
note-video crop, social format conversion, playlist support.
"""
import asyncio
import os
import re
import json
import subprocess
import tempfile
import logging
from pathlib import Path
from typing import Optional
import yt_dlp
from config import TMP_DIR, QUALITIES, MAX_FILE_MB

logger = logging.getLogger(__name__)
os.makedirs(TMP_DIR, exist_ok=True)

# ─── Common yt-dlp base opts ────────────────────────────────────────────────
def _base_opts(out_tpl: str, extra: dict = None) -> dict:
    opts = {
        "outtmpl": out_tpl,
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "socket_timeout": 30,
        "retries": 3,
        "concurrent_fragment_downloads": 4,
        "extractor_args": {
            "tiktok": {"api_hostname": "api22-normal-c-useast2a.tiktokv.com"}
        },
        "http_headers": {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            )
        },
    }
    if extra:
        opts.update(extra)
    return opts

# ─── Info fetcher ────────────────────────────────────────────────────────────
async def fetch_info(url: str, playlist: bool = False) -> Optional[dict]:
    opts = {
        "quiet": True,
        "no_warnings": True,
        "noplaylist": not playlist,
        "socket_timeout": 20,
        "playlistend": 50,
    }
    try:
        loop = asyncio.get_event_loop()
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = await loop.run_in_executor(
                None, lambda: ydl.extract_info(url, download=False))
        return info
    except Exception as e:
        logger.error(f"fetch_info: {e}")
        return None

# ─── Build format selector ──────────────────────────────────────────────────
def _build_format(quality: str) -> str:
    if quality == "audio":
        return "bestaudio/best"
    if quality == "save":
        return "worst[ext=mp4]/worst"
    h = quality if quality.isdigit() else "1080"
    return (
        f"bestvideo[height<={h}][ext=mp4]+bestaudio[ext=m4a]"
        f"/bestvideo[height<={h}]+bestaudio"
        f"/best[height<={h}][ext=mp4]/best[height<={h}]/best"
    )

# ─── SponsorBlock helper ─────────────────────────────────────────────────────
def _sponsorblock_opts() -> dict:
    return {
        "sponsorblock_remove": ["sponsor", "intro", "outro", "selfpromo"],
        "postprocessors": [{"key": "SponsorBlock"}, {"key": "ModifyChapters",
                            "remove_sponsor_segments": ["sponsor","intro","outro","selfpromo"],
                            "force_keyframes": True}],
    }

# ─── 1. Standard download ────────────────────────────────────────────────────
async def download_video(url: str, quality: str = "720",
                         skip_sponsors: bool = False) -> Optional[Path]:
    """Download single video, return file path or None."""
    tmp = Path(tempfile.mkdtemp(dir=TMP_DIR))
    out = str(tmp / "video.%(ext)s")

    extra = {"format": _build_format(quality)}
    if quality == "audio":
        extra["postprocessors"] = [{
            "key": "FFmpegExtractAudio",
            "preferredcodec": "mp3",
            "preferredquality": "192",
        }]
    else:
        extra["merge_output_format"] = "mp4"

    if skip_sponsors:
        sb = _sponsorblock_opts()
        extra["sponsorblock_remove"] = sb["sponsorblock_remove"]
        extra.setdefault("postprocessors", []).extend(sb["postprocessors"])

    opts = _base_opts(out, extra)
    try:
        loop = asyncio.get_event_loop()
        with yt_dlp.YoutubeDL(opts) as ydl:
            await loop.run_in_executor(None, lambda: ydl.download([url]))
        files = list(tmp.iterdir())
        return files[0] if files else None
    except Exception as e:
        logger.error(f"download_video: {e}")
        return None

# ─── 2. Clip extraction (start_sec → end_sec) ────────────────────────────────
async def download_clip(url: str, start_sec: int, end_sec: int,
                        quality: str = "720") -> Optional[Path]:
    """Download only [start_sec, end_sec] segment using yt-dlp sections."""
    tmp = Path(tempfile.mkdtemp(dir=TMP_DIR))
    out = str(tmp / "clip.%(ext)s")

    extra = {
        "format": _build_format(quality),
        "merge_output_format": "mp4",
        "download_ranges": yt_dlp.utils.download_range_func(
            None, [(start_sec, end_sec)]
        ),
        "force_keyframes_at_cuts": True,
    }
    opts = _base_opts(out, extra)
    try:
        loop = asyncio.get_event_loop()
        with yt_dlp.YoutubeDL(opts) as ydl:
            await loop.run_in_executor(None, lambda: ydl.download([url]))
        files = list(tmp.iterdir())
        return files[0] if files else None
    except Exception as e:
        logger.error(f"download_clip: {e}")
        return None

# ─── 3. Playlist download ────────────────────────────────────────────────────
async def download_playlist(url: str, quality: str = "720",
                            max_items: int = 25) -> list[Path]:
    """Download playlist, return list of file paths."""
    tmp = Path(tempfile.mkdtemp(dir=TMP_DIR))
    out = str(tmp / "%(playlist_index)03d_%(title).60s.%(ext)s")

    extra = {
        "format": _build_format(quality),
        "merge_output_format": "mp4",
        "noplaylist": False,
        "playlistend": max_items,
    }
    opts = _base_opts(out, extra)
    try:
        loop = asyncio.get_event_loop()
        with yt_dlp.YoutubeDL(opts) as ydl:
            await loop.run_in_executor(None, lambda: ydl.download([url]))
        return sorted(tmp.iterdir())
    except Exception as e:
        logger.error(f"download_playlist: {e}")
        return []

# ─── 4. Audio-only (music recognition ready) ─────────────────────────────────
async def download_audio(url: str, bitrate: str = "192") -> Optional[Path]:
    tmp = Path(tempfile.mkdtemp(dir=TMP_DIR))
    out = str(tmp / "audio.%(ext)s")
    extra = {
        "format": "bestaudio/best",
        "postprocessors": [{
            "key": "FFmpegExtractAudio",
            "preferredcodec": "mp3",
            "preferredquality": bitrate,
        }],
    }
    opts = _base_opts(out, extra)
    try:
        loop = asyncio.get_event_loop()
        with yt_dlp.YoutubeDL(opts) as ydl:
            await loop.run_in_executor(None, lambda: ydl.download([url]))
        files = list(tmp.iterdir())
        return files[0] if files else None
    except Exception as e:
        logger.error(f"download_audio: {e}")
        return None

# ─── 5. Note-video (circular) — crop to 1:1 square ───────────────────────────
async def download_note_video(url: str) -> Optional[Path]:
    """Download + crop to square for Telegram video note (max 60s)."""
    tmp = Path(tempfile.mkdtemp(dir=TMP_DIR))
    raw = tmp / "raw.mp4"
    out = tmp / "note.mp4"

    extra = {
        "format": "bestvideo[height<=480][ext=mp4]+bestaudio[ext=m4a]/best[height<=480]",
        "merge_output_format": "mp4",
        "outtmpl": str(raw),
    }
    opts = _base_opts(str(raw), extra)
    try:
        loop = asyncio.get_event_loop()
        with yt_dlp.YoutubeDL(opts) as ydl:
            await loop.run_in_executor(None, lambda: ydl.download([url]))

        if not raw.exists():
            return None

        # ffmpeg: crop to square, scale 384x384, max 59s
        cmd = [
            "ffmpeg", "-y", "-i", str(raw),
            "-t", "59",
            "-vf", "crop='min(iw,ih)':'min(iw,ih)',scale=384:384",
            "-c:v", "libx264", "-crf", "28", "-preset", "fast",
            "-c:a", "aac", "-b:a", "96k",
            str(out)
        ]
        proc = await asyncio.create_subprocess_exec(
            *cmd, stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL)
        await proc.wait()
        return out if out.exists() else None
    except Exception as e:
        logger.error(f"download_note_video: {e}")
        return None

# ─── 6. Social format conversion ─────────────────────────────────────────────
async def convert_social_format(src: Path, target: str) -> Optional[Path]:
    """Resize/pad video for story/reel/square/wide."""
    from config import SOCIAL_FORMATS
    fmt = SOCIAL_FORMATS.get(target)
    if not fmt:
        return None
    w, h = fmt["w"], fmt["h"]
    out = src.parent / f"social_{target}.mp4"
    # scale + pad with blur background
    vf = (
        f"scale={w}:{h}:force_original_aspect_ratio=decrease,"
        f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:black"
    )
    cmd = [
        "ffmpeg", "-y", "-i", str(src),
        "-vf", vf,
        "-c:v", "libx264", "-crf", "23", "-preset", "fast",
        "-c:a", "aac", "-b:a", "128k",
        str(out)
    ]
    proc = await asyncio.create_subprocess_exec(
        *cmd, stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL)
    await proc.wait()
    return out if out.exists() else None

# ─── 7. "Save" mode — aggressive compress ─────────────────────────────────────
async def compress_video(src: Path, target_mb: float = 15.0) -> Optional[Path]:
    """Re-encode to target_mb size using 2-pass CRF approach."""
    out = src.parent / "compressed.mp4"
    # Estimate bitrate from target size and duration
    probe_cmd = [
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "csv=p=0", str(src)
    ]
    try:
        res = await asyncio.create_subprocess_exec(
            *probe_cmd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL)
        stdout, _ = await res.communicate()
        duration = float(stdout.decode().strip() or "60")
        bitrate = int((target_mb * 8 * 1024) / duration)  # kbps
        bitrate = max(300, min(bitrate, 4000))

        cmd = [
            "ffmpeg", "-y", "-i", str(src),
            "-vf", "scale='min(iw,1280)':-2",
            "-c:v", "libx264", "-b:v", f"{bitrate}k",
            "-c:a", "aac", "-b:a", "64k",
            str(out)
        ]
        proc = await asyncio.create_subprocess_exec(
            *cmd, stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL)
        await proc.wait()
        return out if out.exists() else None
    except Exception as e:
        logger.error(f"compress_video: {e}")
        return None

# ─── 8. Monitor — get latest video from channel ───────────────────────────────
async def get_latest_video(channel_url: str) -> Optional[dict]:
    """Return info of the most recent video from a channel."""
    opts = {
        "quiet": True,
        "no_warnings": True,
        "noplaylist": False,
        "playlistend": 1,
        "extract_flat": True,
    }
    try:
        loop = asyncio.get_event_loop()
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = await loop.run_in_executor(
                None, lambda: ydl.extract_info(channel_url, download=False))
        entries = info.get("entries", [])
        if entries:
            e = entries[0]
            return {
                "id": e.get("id"),
                "title": e.get("title", ""),
                "url": e.get("url") or f"https://youtube.com/watch?v={e.get('id','')}",
            }
    except Exception as e:
        logger.error(f"get_latest_video: {e}")
    return None

# ─── Utilities ────────────────────────────────────────────────────────────────
def parse_time(t: str) -> Optional[int]:
    """Parse '1:30' or '90' → seconds."""
    t = t.strip()
    if re.match(r"^\d+$", t):
        return int(t)
    m = re.match(r"^(\d+):(\d{2})$", t)
    if m:
        return int(m.group(1)) * 60 + int(m.group(2))
    return None

def file_mb(path: Path) -> float:
    return path.stat().st_size / (1024 * 1024)

def fmt_size(b: int) -> str:
    for u in ["B", "KB", "MB", "GB"]:
        if b < 1024: return f"{b:.1f} {u}"
        b /= 1024
    return f"{b:.1f} TB"

def fmt_dur(s: int) -> str:
    if not s: return "—"
    h, m, sec = s // 3600, (s % 3600) // 60, s % 60
    return f"{h:02d}:{m:02d}:{sec:02d}" if h else f"{m:02d}:{sec:02d}"
