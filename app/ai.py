"""Hai nguồn AI: Claude Code cài trên máy (gói Pro) và Gemini API."""
import base64
import json
import os
import re
import shutil
import subprocess
import time
from datetime import datetime
from pathlib import Path

from . import db, http, security

SYSTEM = "You are a worker inside an automated Vietnamese content office. Follow the task in the user message and reply with exactly what it asks for."

DEFAULT_MODELS = {
    "claude": "sonnet",
    "research_by": "claude",  # "claude" (gói Pro) hoặc "gemini" (cần bật thanh toán)
    "research": "gemini-3.8-flash",
    "image": "gemini-3.1-flash-lite-image",
    "tts": "gemini-3.8-flash-tts",
    "voice": "Kore",
}

# Giá ước tính (USD), lấy theo tài liệu công cụ
PRICE_IMAGE = 0.034
PRICE_TTS_PER_SECOND = 0.02 / 45
PRICE_IN, PRICE_OUT = 0.05 * 0.6 / 20_000, 0.05 * 0.4 / 3_000


class QuotaError(Exception):
    """Hết hạn mức Claude: giữ việc, chạy lại sau."""


class AIError(Exception):
    pass


def model(name):
    return (db.get_setting("models") or {}).get(name) or DEFAULT_MODELS[name]


# ---------------- Claude ----------------

def claude_path():
    found = shutil.which("claude")
    if not found:
        raise AIError("Không tìm thấy Claude Code. Cài đặt rồi chạy lệnh: claude auth login")
    # Gọi thẳng .exe, tránh claude.cmd làm hỏng tham số
    exe = Path(found).parent / "node_modules" / "@anthropic-ai" / "claude-code" / "bin" / "claude.exe"
    return str(exe) if exe.exists() else found


def _claude_env():
    # Không để API key lọt vào: Claude Code sẽ dùng key đó và tính tiền riêng
    drop = ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "CLAUDECODE")
    return {k: v for k, v in os.environ.items() if k not in drop and not k.startswith("CLAUDE_CODE_")}


def claude(prompt, job_id=None, tools=""):
    args = [claude_path(), "-p", "--output-format", "json", "--model", model("claude"),
            "--tools", tools, *(["--allowedTools", tools] if tools else []), "--safe-mode", "--strict-mcp-config", "--no-session-persistence",
            "--system-prompt", SYSTEM]
    try:
        res = subprocess.run(args, input=prompt, capture_output=True, text=True, encoding="utf-8",
                             errors="replace", timeout=600, env=_claude_env(), cwd=db.data_dir(),
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except subprocess.TimeoutExpired:
        raise AIError("Claude không trả lời sau 10 phút")
    try:
        out = json.loads(res.stdout)
    except ValueError:
        out = {"is_error": True, "result": (res.stderr or res.stdout)[-600:]}
    text = str(out.get("result") or "")
    if out.get("is_error") or res.returncode != 0:
        if re.search(r"usage limit|hit your .*limit|limit reached|rate.?limit|\b429\b", text, re.I):
            raise QuotaError(text[:300])
        raise AIError("Claude lỗi: " + (text[:300] or f"mã thoát {res.returncode}"))
    usage = out.get("usage") or {}
    db.insert("costs", job_id=job_id, provider="claude", usd=0, at=db.now(),
              detail=f"{usage.get('input_tokens', 0)} vào / {usage.get('output_tokens', 0)} ra")
    return text


def parse_json(text):
    """Lấy object JSON đầu tiên trong câu trả lời."""
    start = text.find("{")
    while start != -1:
        try:
            return json.JSONDecoder(strict=False).raw_decode(text[start:])[0]
        except ValueError:
            start = text.find("{", start + 1)
    raise AIError("AI trả về sai định dạng: " + text[:200])


def claude_json(prompt, job_id=None):
    return parse_json(claude(prompt + "\n\nChỉ trả về một object JSON, không kèm giải thích.", job_id))


def claude_status():
    res = subprocess.run([claude_path(), "auth", "status"], capture_output=True, text=True,
                         encoding="utf-8", errors="replace", timeout=60, env=_claude_env(),
                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    info = parse_json(res.stdout)
    if not info.get("loggedIn"):
        raise AIError("Claude Code chưa đăng nhập. Chạy lệnh: claude auth login")
    return info


def login_days_left():
    expires = claude_status().get("loginExpiresAt")
    if not expires:
        return None
    end = datetime.fromisoformat(expires.replace("Z", "+00:00"))
    return (end - datetime.now(end.tzinfo)).days


# ---------------- Gemini ----------------

def month_spent():
    row = db.one("SELECT COALESCE(SUM(usd),0) s FROM costs WHERE at >= ?",
                 datetime.now().strftime("%Y-%m-01"))
    return row["s"]


BUSY_WAITS = (10, 30, 60)


def _gemini(body, job_id, estimate):
    key = security.get_secret("gemini_key")
    if not key:
        raise AIError("Chưa có Gemini API key. Nhập ở mục Kết nối.")
    cap = float(db.get_setting("budget_month", 10))
    if month_spent() + estimate > cap:
        raise AIError(f"Đã chạm mức chi tối đa {cap:g} USD/tháng cho AI")
    for attempt in range(len(BUSY_WAITS) + 1):
        try:
            return http.request("POST", "https://generativelanguage.googleapis.com/v1beta/interactions",
                                headers={"x-goog-api-key": key}, json_body=body, timeout=300).json()
        except http.HTTPError as e:
            if e.status == 503 and attempt < len(BUSY_WAITS):  # Google quá tải tạm thời
                time.sleep(BUSY_WAITS[attempt])
                continue
            if e.status == 429:
                what = "tìm kiếm Google" if body.get("tools") else body["model"]
                raise AIError(f"Gemini hết hạn mức cho {what}. Kiểm tra đã bật thanh toán cho đúng "
                              "project của API key tại https://aistudio.google.com/rate-limit")
            if e.status == 503:
                raise AIError("Gemini đang quá tải, thử lại sau ít phút")
            raise


def _outputs(res, kind):
    for step in res.get("steps", []):
        if step.get("type") == "model_output":
            for part in step.get("content", []):
                if part.get("type") == kind:
                    yield part


def _cost(job_id, usd, detail):
    db.insert("costs", job_id=job_id, provider="gemini", usd=usd, detail=detail, at=db.now())


def _claude_research(prompt, job_id):
    out = parse_json(claude(
        prompt.replace("Google Search", "công cụ WebSearch")
        + '\n\nTìm tối đa 4 lượt. Chỉ trả về một object JSON: {"summary": "tóm tắt tiếng Việt", '
          '"sources": [{"url": "...", "title": "..."}]}. Chỉ ghi URL có thật trong kết quả tìm kiếm.',
        job_id, tools="WebSearch"))
    sources = [{"url": str(s["url"]), "title": str(s.get("title") or s["url"])}
               for s in out.get("sources") or [] if str(s.get("url", "")).startswith(("http://", "https://"))]
    text = str(out.get("summary") or "")
    if not text:
        raise AIError("Claude không trả về nội dung nghiên cứu")
    return text, sources, ""


def research(prompt, job_id=None):
    """Trả về (văn bản, [nguồn], html gợi ý tìm kiếm của Google)."""
    if model("research_by") != "gemini":
        return _claude_research(prompt, job_id)
    res = _gemini({"model": model("research"), "input": prompt, "tools": [{"type": "google_search"}]},
                  job_id, 0.05)
    texts, sources, suggestions = [], {}, ""
    for part in _outputs(res, "text"):
        texts.append(part.get("text", ""))
        for note in part.get("annotations") or []:
            if note.get("type") == "url_citation" and note.get("url"):
                sources[note["url"]] = note.get("title") or note["url"]
    for step in res.get("steps", []):
        if step.get("type") == "google_search_result":
            found = step.get("search_suggestions") or step.get("result")
            if isinstance(found, str):
                suggestions = found
    usage = res.get("usage") or {}
    usd = (usage.get("total_input_tokens", 20_000) * PRICE_IN
           + usage.get("total_output_tokens", 3_000) * PRICE_OUT)
    _cost(job_id, usd, "nghiên cứu")
    if not texts:
        raise AIError("Gemini không trả về nội dung nghiên cứu")
    return "".join(texts), [{"url": u, "title": t} for u, t in sources.items()], suggestions


def image(prompt, path, aspect="9:16", job_id=None):
    res = _gemini({"model": model("image"), "input": prompt,
                   "response_format": {"type": "image", "aspect_ratio": aspect}}, job_id, PRICE_IMAGE)
    part = next(_outputs(res, "image"), None)
    if not part:
        raise AIError("Gemini không tạo được ảnh")
    suffix = ".jpg" if "jpeg" in part.get("mime_type", "") else ".png"
    out = Path(path).with_suffix(suffix)
    out.write_bytes(base64.b64decode(part["data"]))
    _cost(job_id, PRICE_IMAGE, "ảnh")
    return out


def speech(text, path, job_id=None):
    res = _gemini({
        "model": model("tts"),
        "input": [{"type": "user_input", "content": [{"type": "text", "text": text}]}],
        "response_format": {"type": "audio"},
        "generation_config": {"speech_config": [{"voice": model("voice")}]},
    }, job_id, 0.02)
    part = next(_outputs(res, "audio"), None)
    if not part:
        raise AIError("Gemini không tạo được giọng đọc")
    raw = base64.b64decode(part["data"])
    Path(path).write_bytes(raw)
    _cost(job_id, max(len(raw) - 44, 0) / 48_000 * PRICE_TTS_PER_SECOND, "giọng đọc")
    return Path(path)


def gemini_check():
    key = security.get_secret("gemini_key")
    if not key:
        raise AIError("Chưa nhập Gemini API key")
    http.request("GET", f"https://generativelanguage.googleapis.com/v1beta/models/{model('research')}",
                 headers={"x-goog-api-key": key})
