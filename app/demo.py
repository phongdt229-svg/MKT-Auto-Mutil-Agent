"""Chế độ chạy thử (--demo) và cho kiểm thử: AI và kênh đăng đều giả, không gọi ra ngoài."""
import shutil
import struct
import subprocess
import time
import wave
from pathlib import Path

from . import ai, channels

DELAY = 0.0


def fake_claude_json(prompt, job_id=None):
    time.sleep(DELAY)
    if prompt.startswith("[TASK:director]"):
        text = prompt.split("YÊU CẦU MỚI:")[1].split("\n")[0].strip()
        daily = "mỗi ngày" in text.lower()
        return {"action": "create_schedule" if daily else "create_job", "topic": text, "time": "08:00",
                "channels": ["wordpress", "facebook"], "video": "video" in text.lower(), "reply": "(chạy thử)"}
    if prompt.startswith("[TASK:content]"):
        topic = prompt.split("Chủ đề: ")[1].split("\n")[0]
        return {"web": {"title": f"[Thử] {topic}", "seo_description": "Bài chạy thử", "category": "Tin tức",
                        "html": f"<h2>{topic}</h2><p>Nội dung chạy thử {job_id}, không đăng đi đâu cả.</p>",
                        "image_prompt": "photo"},
                "facebook": f"[Thử] {topic}"}
    if prompt.startswith("[TASK:script]"):
        return {"scenes": [{"narration": f"Đây là cảnh số {i} của video chạy thử.", "image_prompt": "x"}
                           for i in (1, 2, 3)],
                "youtube": {"title": "Video thử", "description": "Thử", "tags": []},
                "tiktok_caption": "#thu"}
    return {"content": [], "script": []}


def fake_research(prompt, job_id=None):
    time.sleep(DELAY)
    return "Tài liệu chạy thử.", [{"url": "https://example.com/", "title": "Nguồn thử"}], ""


def fake_image(prompt, path, aspect="9:16", job_id=None):
    time.sleep(DELAY)
    out = Path(path).with_suffix(".png")
    size = "540x960" if aspect == "9:16" else "960x540"
    subprocess.run([shutil.which("ffmpeg"), "-y", "-loglevel", "error", "-f", "lavfi", "-i",
                    f"color=c=0x2b3752:s={size}", "-frames:v", "1", str(out)], check=True)
    return out


def fake_speech(text, path, job_id=None):
    with wave.open(str(path), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(24000)
        f.writeframes(struct.pack("<h", 0) * 36000)
    return Path(path)


def install():
    ai.claude_json = fake_claude_json
    ai.research = fake_research
    ai.image = fake_image
    ai.speech = fake_speech
    channels.wp_publish = lambda content, sources: ("1", "https://example.com/bai-thu")
    channels.fb_publish = lambda message, link=None: ("2", "https://example.com/fb-thu")
    channels.yt_publish = lambda video, meta: ("3", "https://example.com/yt-thu")
    channels.DELETE.update({c: (lambda remote_id: None) for c in channels.DELETE})
    channels.STATS.clear()
