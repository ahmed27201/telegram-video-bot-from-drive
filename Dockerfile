FROM python:3.11-slim

# ffmpeg مطلوب لدمج الصوت/الفيديو وضغط الملفات
RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# إنشاء مجلد مؤقت
RUN mkdir -p /tmp/vbot

CMD ["python", "main.py"]
