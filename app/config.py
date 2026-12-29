"""Cấu hình kết nối: biến môi trường hoặc file .env được ưu tiên, không có thì lấy từ giao diện."""
import os

from . import db

ENV = {
    "gemini_key": "GEMINI_API_KEY",
    "wp_url": "WP_URL",
    "wp_user": "WP_USER",
    "wp_password": "WP_APP_PASSWORD",
    "fb_page_id": "FB_PAGE_ID",
    "fb_token": "FB_PAGE_TOKEN",
    "yt_client_id": "YT_CLIENT_ID",
    "yt_client_secret": "YT_CLIENT_SECRET",
    "yt_refresh": "YT_REFRESH_TOKEN",
    "yt_privacy": "YT_PRIVACY",
}


def load_env_file(path=None):
    """Nạp .env (KEY=VALUE). Biến đã có sẵn trong hệ thống thì giữ nguyên."""
    path = path or db.ROOT / ".env"
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        if value:
            os.environ.setdefault(key.strip(), value)


def from_env(name):
    return os.environ.get(ENV.get(name, ""), "").strip()


def get(name, default=""):
    """Giá trị không bí mật."""
    return from_env(name) or db.get_setting(name) or default
