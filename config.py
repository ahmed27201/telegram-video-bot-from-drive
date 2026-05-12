"""
╔══════════════════════════════════════════════════════╗
║   Advanced Telegram Video Bot  - Config              ║
╚══════════════════════════════════════════════════════╝
"""
import os

# ─── Bot ─────────────────────────────────────────────
BOT_TOKEN        = os.getenv("BOT_TOKEN", "YOUR_BOT_TOKEN_HERE")
ANTHROPIC_KEY    = os.getenv("ANTHROPIC_API_KEY", "")   # للتلخيص الذكي
YOUTUBE_API_KEY  = os.getenv("YOUTUBE_API_KEY", "")     # للبحث داخل البوت

# ─── Limits ──────────────────────────────────────────
MAX_FILE_MB      = 50          # حد تيليغرام المجاني
MAX_PLAYLIST     = 25          # أقصى عدد في قائمة تشغيل
MONITOR_INTERVAL = 600         # ثوانٍ بين كل فحص للقنوات (10 دق)
MAX_MONITORS     = 5           # أقصى قنوات مراقبة لكل مستخدم

# ─── Paths ───────────────────────────────────────────
TMP_DIR          = "/tmp/vbot"
DB_PATH          = "bot_data.db"

# ─── Quality presets ─────────────────────────────────
QUALITIES = {
    "8k":    {"label": "🔮 8K Ultra",         "vcodec": "bestvideo[height<=4320]"},
    "4k":    {"label": "💎 4K HDR",            "vcodec": "bestvideo[height<=2160]"},
    "1080":  {"label": "📺 Full HD 1080p",     "vcodec": "bestvideo[height<=1080]"},
    "720":   {"label": "🎬 HD 720p",           "vcodec": "bestvideo[height<=720]"},
    "480":   {"label": "📱 480p متوسطة",       "vcodec": "bestvideo[height<=480]"},
    "360":   {"label": "💾 360p منخفضة",       "vcodec": "bestvideo[height<=360]"},
    "save":  {"label": "🗜 وضع التوفير",       "vcodec": "worstvideo"},
    "audio": {"label": "🎵 صوت MP3",          "vcodec": None},
    "clip":  {"label": "✂️ مقطع مخصص",        "vcodec": "bestvideo[height<=1080]"},
    "note":  {"label": "⭕ فيديو دائري",       "vcodec": "bestvideo[height<=360]"},
}

# ─── Supported social platforms ──────────────────────
PLATFORMS = {
    "youtube":     ["youtube.com", "youtu.be"],
    "tiktok":      ["tiktok.com", "vm.tiktok.com"],
    "instagram":   ["instagram.com", "instagr.am"],
    "twitter":     ["twitter.com", "x.com", "t.co"],
    "facebook":    ["facebook.com", "fb.watch", "fb.com"],
    "reddit":      ["reddit.com", "redd.it"],
    "twitch":      ["twitch.tv", "clips.twitch.tv"],
    "vimeo":       ["vimeo.com"],
    "dailymotion": ["dailymotion.com", "dai.ly"],
    "pinterest":   ["pinterest.com", "pin.it"],
    "bilibili":    ["bilibili.com", "b23.tv"],
    "snapchat":    ["snapchat.com"],
}

PLATFORM_ICONS = {
    "youtube": "🔴", "tiktok": "⬛", "instagram": "📸",
    "twitter": "🐦", "facebook": "🔵", "reddit": "🟠",
    "twitch": "💜", "vimeo": "🔵", "dailymotion": "🔵",
    "pinterest": "📌", "bilibili": "💙", "snapchat": "💛",
    "unknown": "🌐",
}

# ─── Target formats for "story/reel" conversion ──────
SOCIAL_FORMATS = {
    "story":  {"w": 1080, "h": 1920, "label": "📱 ستوري (9:16)"},
    "square": {"w": 1080, "h": 1080, "label": "⬛ مربع (1:1)"},
    "reel":   {"w": 1080, "h": 1920, "label": "🎞 ريلز (9:16)"},
    "wide":   {"w": 1920, "h": 1080, "label": "🖥 عريض (16:9)"},
}
