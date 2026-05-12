# 🎬 Advanced Telegram Video Downloader Bot

بوت تيليغرام متطور ومتكامل لتحميل الفيديوهات بميزات ذكاء اصطناعي وخيارات متقدمة.

---

## 🗂 هيكل المشروع

```
advanced-bot/
├── main.py                    # نقطة الدخول الرئيسية
├── config.py                  # الإعدادات والثوابت
├── requirements.txt
├── Dockerfile
├── render.yaml
├── handlers/
│   ├── url_handler.py         # معالجة الروابط وعرض المعلومات
│   ├── callback_handler.py    # معالجة أزرار الكيبورد الكاملة
│   └── commands.py            # كل أوامر البوت
└── services/
    ├── database.py            # SQLite — الجلسات، السجل، المراقبة
    ├── downloader.py          # yt-dlp wrapper بكل الميزات
    ├── ai_service.py          # تلخيص ذكي + ترجمة
    └── monitor.py             # مراقبة القنوات في الخلفية
```

---

## ✨ الميزات الكاملة

### 🎯 خيارات التحميل
| الميزة | الوصف |
|--------|-------|
| 🔮 8K/4K HDR | أعلى جودة مع دعم HDR |
| 📺 1080p/720p/480p/360p | جودات متعددة |
| 🗜 وضع التوفير | ضغط ذكي لأصغر حجم |
| 🎵 صوت MP3 | استخراج الصوت بجودة 192kbps |
| ✂️ مقطع مخصص | تحديد البداية والنهاية بالدقيقة |
| ⭕ فيديو دائري | للرسائل الدائرية في تيليغرام (max 59s) |
| 🚫 بدون إعلانات | SponsorBlock — يحذف الإعلانات المدمجة |

### 🤖 الذكاء الاصطناعي
| الميزة | الوصف |
|--------|-------|
| 📋 ملخص ذكي | تلخيص محتوى الفيديو بالعربية (Claude AI) |
| 🔤 الترجمة | 10 لغات + دمج في الفيديو أو ملف SRT |

### 📚 قوائم التشغيل
| الميزة | الوصف |
|--------|-------|
| 📁 ZIP | تحميل القائمة كاملة مضغوطة |
| 📤 منفصل | إرسال كل فيديو على حدة بالترتيب |
| 🎵 MP3 جماعي | كل مقاطع القائمة صوتاً فقط |

### 🔄 تحويل الصيغ
| الصيغة | المقاسات |
|--------|---------|
| 📱 ستوري | 1080×1920 (9:16) |
| ⬛ مربع | 1080×1080 (1:1) |
| 🎞 ريلز | 1080×1920 (9:16) |
| 🖥 عريض | 1920×1080 (16:9) |

### 📡 المراقبة التلقائية
- إضافة قناة يوتيوب أو أي منصة للمراقبة
- يفحص القنوات كل 10 دقائق تلقائياً
- يرسل الفيديو الجديد فور نشره مع إشعار فوري
- حد أقصى 5 قنوات لكل مستخدم

### 🔍 البحث الداخلي
- بحث عن الفيديوهات من داخل البوت بدون مغادرة التطبيق
- يعرض 5 نتائج مع عنوان الفيديو، القناة، المدة
- اختيار مباشر وتحميل بجودة مخصصة

---

## 🚀 خطوات الإعداد

### 1. الحصول على التوكنات

**BOT_TOKEN (مطلوب):**
1. افتح @BotFather في تيليغرام
2. أرسل `/newbot` واتبع التعليمات
3. احفظ الـ TOKEN

**ANTHROPIC_API_KEY (اختياري — للتلخيص الذكي):**
1. اذهب إلى [console.anthropic.com](https://console.anthropic.com)
2. أنشئ API Key (لديك رصيد مجاني عند التسجيل)

### 2. تشغيل محلي

```bash
git clone <your-repo>
cd advanced-bot

# تثبيت المتطلبات
pip install -r requirements.txt

# تثبيت ffmpeg
# Ubuntu: sudo apt install ffmpeg
# macOS:  brew install ffmpeg
# Windows: https://ffmpeg.org/download.html

# تعيين المتغيرات
export BOT_TOKEN="your_token"
export ANTHROPIC_API_KEY="your_key"  # اختياري

# تشغيل
python main.py
```

---

## ☁️ الاستضافة المجانية (أفضل الخيارات)

### 🥇 Render.com (الأفضل — Worker لا ينام أبداً)
```
1. ارفع الكود على GitHub
2. اذهب إلى render.com → New → Blueprint
3. اربط الـ Repository — سيقرأ render.yaml تلقائياً
4. أضف المتغيرات:
   BOT_TOKEN = your_token
   ANTHROPIC_API_KEY = your_key  (اختياري)
5. Deploy ✅
```

### 🥈 Railway.app
```
1. railway.app → New Project → GitHub Repo
2. أضف في Variables:
   BOT_TOKEN=...
3. يكتشف Dockerfile تلقائياً ✅
```

### 🥉 Koyeb.com
```
1. koyeb.com → Create Service → GitHub
2. Builder: Dockerfile
3. أضف Environment Variables
4. Deploy ✅
```

### 🔁 Fly.io (يدعم الـ Disk لقاعدة البيانات)
```bash
fly launch
fly secrets set BOT_TOKEN=your_token
fly deploy
```

---

## ⚙️ المتغيرات البيئية

| المتغير | الوصف | مطلوب |
|---------|-------|--------|
| `BOT_TOKEN` | توكن البوت | ✅ |
| `ANTHROPIC_API_KEY` | للتلخيص الذكي بـ Claude | ❌ |
| `YOUTUBE_API_KEY` | لبحث أسرع (اختياري) | ❌ |

---

## 📱 الأوامر المتاحة

```
/start      - الصفحة الرئيسية
/help       - دليل الاستخدام الكامل
/platforms  - المنصات المدعومة (+1000)
/search     - بحث داخلي في يوتيوب
/monitor    - إضافة قناة للمراقبة التلقائية
/monitors   - عرض وإدارة قنواتك
/history    - آخر 10 تحميلات
/stats      - إحصائياتك الشخصية
```

---

## 🌐 المنصات المدعومة

| المنصة | الحالة | ملاحظات |
|--------|--------|---------|
| YouTube | ✅ كامل | بما فيها Shorts وLive |
| TikTok | ✅ بدون علامة مائية | |
| Instagram | ✅ عام فقط | Reels وPosts |
| Twitter/X | ✅ كامل | |
| Facebook | ✅ عام فقط | |
| Reddit | ✅ كامل | |
| Twitch | ✅ Clips | |
| Vimeo | ✅ كامل | |
| Dailymotion | ✅ كامل | |
| Bilibili | ✅ كامل | |
| +1000 موقع | ✅ عبر yt-dlp | |

---

## 🔧 إضافة قائمة بيضاء (اختياري)

في `config.py` أضف:
```python
ALLOWED_USERS = [123456789]  # Telegram User IDs
```

في `handlers/url_handler.py` أضف في البداية:
```python
from config import ALLOWED_USERS
if ALLOWED_USERS and update.effective_user.id not in ALLOWED_USERS:
    await update.message.reply_text("⛔ غير مصرح.")
    return
```

---

## ⚠️ ملاحظات مهمة

- الحد الأقصى للإرسال عبر تيليغرام: **50 MB** (مجاناً)
- بعض المنصات تمنع التحميل للمحتوى الخاص
- استخدم البوت للمحتوى الذي تملك حق تحميله
- SponsorBlock يعمل فقط مع يوتيوب

---

## 🛠 استكشاف الأخطاء

| المشكلة | الحل |
|---------|------|
| `ffmpeg not found` | ثبّت ffmpeg (راجع الخطوات أعلاه) |
| فشل التحميل من Instagram | تأكد أن الحساب عام |
| فيديو خاص | لا يمكن تحميل المحتوى الخاص |
| الملف كبير جداً | استخدم خيار 🗜 ضغط الملف |
| البوت لا يستجيب | تحقق من BOT_TOKEN في المتغيرات |
