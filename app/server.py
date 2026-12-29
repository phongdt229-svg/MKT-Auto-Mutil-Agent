"""Máy chủ web nội bộ, chỉ nghe ở 127.0.0.1."""
import json
import mimetypes
import secrets
import threading
import time
import traceback
import urllib.parse
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import ai, channels, config, db, departments, director, http, publisher, security

WEB = db.ROOT / "web"
WAKE = threading.Event()
SECRET_FIELDS = ["wp_password", "fb_token", "gemini_key", "yt_client_secret"]
PLAIN_FIELDS = ["wp_url", "wp_user", "fb_page_id", "yt_client_id", "yt_privacy"]


class Bad(Exception):
    pass


# ---------------- Dữ liệu cho giao diện ----------------

def state():
    job = db.one("SELECT * FROM jobs WHERE status='running' LIMIT 1") or \
        db.one("SELECT * FROM jobs ORDER BY updated_at DESC, id DESC LIMIT 1")
    steps = db.query("SELECT dept,agent,status,detail,at FROM steps WHERE job_id=? ORDER BY id",
                     job["id"]) if job else []
    today = db.now()[:10]
    return {
        "job": job and {k: job[k] for k in ("id", "topic", "status", "error")},
        "steps": steps,
        "messages": db.query("SELECT role,text,at FROM messages ORDER BY id DESC LIMIT 60")[::-1],
        "stopped": publisher.stopped(),
        "queued": db.one("SELECT COUNT(*) n FROM jobs WHERE status IN ('queued','waiting')")["n"],
        "cost_today": db.one("SELECT COALESCE(SUM(usd),0) s FROM costs WHERE substr(at,1,10)=?", today)["s"],
        "cost_month": ai.month_spent(),
        "budget": db.get_setting("budget_month", 10),
    }


def results():
    jobs = db.query("SELECT * FROM jobs ORDER BY id DESC LIMIT 50")
    for job in jobs:
        data = json.loads(job.pop("data"))
        content = data.get("content") or {}
        folder = db.data_dir() / "media" / f"job{job['id']}"
        job.update(
            web=content.get("web"), facebook=content.get("facebook"), youtube=content.get("youtube"),
            tiktok_caption=content.get("tiktok_caption"), sources=data.get("sources", []),
            suggestions=data.get("suggestions", ""), issues=data.get("issues", []),
            has_video=(folder / "video.mp4").exists(),
            cover=next((p.name for p in folder.glob("cover.*")), None) if folder.exists() else None,
            publications=db.query("SELECT * FROM publications WHERE job_id=?", job["id"]))
    return {"jobs": jobs}


def schedules():
    rows = db.query("SELECT * FROM schedules ORDER BY time")
    for row in rows:
        row["topics"] = json.loads(row["topics"])
    upcoming = db.query("SELECT id,topic,channels,publish_at,status FROM jobs "
                        "WHERE status IN ('queued','waiting','ready') ORDER BY id")
    return {"schedules": rows, "upcoming": upcoming}


def connections():
    out = {k: config.get(k) for k in PLAIN_FIELDS}
    out.update({k: bool(config.from_env(k) or db.get_setting("secret:" + k)) for k in SECRET_FIELDS})
    out.update(yt_connected=bool(config.from_env("yt_refresh") or db.get_setting("secret:yt_refresh")),
               from_env=[k for k in config.ENV if config.from_env(k)],
               models={**ai.DEFAULT_MODELS, **(db.get_setting("models") or {})},
               limits={c: publisher.limit(c) for c in publisher.ORDER},
               budget_month=db.get_setting("budget_month", 10),
               report_time=db.get_setting("report_time", "20:00"))
    return out


def save_connections(body):
    for key in PLAIN_FIELDS:
        if key in body:
            db.set_setting(key, str(body[key]).strip())
    for key in SECRET_FIELDS:
        if body.get(key):  # để trống là giữ nguyên
            security.set_secret(key, str(body[key]).strip())
    if "models" in body:
        db.set_setting("models", {k: str(v).strip() for k, v in body["models"].items() if str(v).strip()})
    if "limits" in body:
        db.set_setting("limits", {k: max(int(v), 0) for k, v in body["limits"].items() if k in publisher.ORDER})
    if "budget_month" in body:
        db.set_setting("budget_month", max(float(body["budget_month"]), 0))
    if "report_time" in body:
        db.set_setting("report_time", str(body["report_time"]))


def check(name):
    if name == "claude":
        info = ai.claude_status()
        return f"Đã đăng nhập, gói {info.get('subscriptionType', '?')}"
    if name == "gemini":
        ai.gemini_check()
        return "API key dùng được"
    if name in channels.CHECK:
        return channels.CHECK[name]()
    raise Bad("Không rõ kết nối")


def job_action(body):
    job = db.one("SELECT * FROM jobs WHERE id=?", int(body["id"]))
    if not job:
        raise Bad("Không có việc này")
    action = body["action"]
    if action == "cancel" and job["status"] in ("queued", "waiting", "ready", "running"):
        db.update("jobs", job["id"], status="cancelled", updated_at=db.now())
    elif action == "retry" and job["status"] in ("failed", "partial", "cancelled", "draft"):
        data = json.loads(job["data"])
        if job["status"] == "draft":  # viết và soát lại từ đầu
            data = {k: v for k, v in data.items() if k in ("research", "sources", "suggestions", "seconds")}
        if data.get("video") == "":
            data.pop("video")
            data.pop("produced", None)
        db.execute("DELETE FROM publications WHERE job_id=? AND status IN ('failed','skipped')", job["id"])
        db.update("jobs", job["id"], status="queued", data=json.dumps(data, ensure_ascii=False),
                  updated_at=db.now())
    else:
        raise Bad("Không làm được với việc ở trạng thái này")


def publication_action(body):
    pub = db.one("SELECT * FROM publications WHERE id=?", int(body["id"]))
    if not pub:
        raise Bad("Không có bài này")
    if body["action"] == "remove":
        publisher.remove(pub["id"])
    elif body["action"] == "repost" and pub["status"] == "unknown":
        # Người dùng đã tự kiểm tra là bài chưa lên
        db.execute("DELETE FROM publications WHERE id=?", pub["id"])
        db.execute("DELETE FROM publications WHERE job_id=? AND status='skipped'", pub["job_id"])
        db.update("jobs", pub["job_id"], status="ready", updated_at=db.now())
    elif body["action"] == "confirm" and pub["status"] == "unknown":
        db.update("publications", pub["id"], status="published", error=None)
    else:
        raise Bad("Không làm được với bài này")


def schedule_action(body):
    sid, action = int(body["id"]), body["action"]
    row = db.one("SELECT * FROM schedules WHERE id=?", sid)
    if not row:
        raise Bad("Không có lệnh này")
    if action == "toggle":
        db.update("schedules", sid, active=0 if row["active"] else 1)
    elif action == "delete":
        db.execute("DELETE FROM schedules WHERE id=?", sid)
    elif action == "run":
        director.run_schedule(row)
    elif action == "save":
        clock = director._clock(body.get("time"))
        if not clock:
            raise Bad("Giờ không hợp lệ")
        topics = [t.strip() for t in str(body.get("topics", "")).splitlines() if t.strip()]
        db.update("schedules", sid, time=clock, end_date=body.get("end_date") or None,
                  topics=json.dumps(topics, ensure_ascii=False))


# ---------------- HTTP ----------------

class Handler(BaseHTTPRequestHandler):
    server_version = "VanPhongAo"

    def log_message(self, *args):
        pass

    def _send(self, status, body=b"", ctype="application/json", headers=None):
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        for key, value in (headers or {}).items():
            self.send_header(key, value)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _json(self, data, status=200, headers=None):
        self._send(status, json.dumps(data, ensure_ascii=False).encode(),
                   "application/json; charset=utf-8", {"Cache-Control": "no-store", **(headers or {})})

    def _token(self):
        cookie = SimpleCookie(self.headers.get("Cookie", ""))
        return cookie["vpa"].value if "vpa" in cookie else None

    def _local_host(self):
        # Chặn trang web lạ trỏ tên miền về 127.0.0.1
        port = self.server.server_port
        return self.headers.get("Host") in (f"127.0.0.1:{port}", f"localhost:{port}")

    def do_GET(self):
        self._handle(self._get)

    def do_POST(self):
        self._handle(self._post)

    def _handle(self, fn):
        try:
            if not self._local_host():
                return self._json({"error": "Host không hợp lệ"}, 403)
            url = urllib.parse.urlsplit(self.path)
            fn(url.path, dict(urllib.parse.parse_qsl(url.query)))
        except (Bad, ValueError, KeyError, ai.AIError, channels.NotConfigured, http.HTTPError) as e:
            self._json({"error": str(e)}, 400)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass
        except Exception as e:
            traceback.print_exc()
            self._json({"error": f"Lỗi máy chủ: {e}"}, 500)

    def _get(self, path, query):
        static = {"/": "index.html", "/app.js": "app.js", "/style.css": "style.css"}
        if path in static:
            file = WEB / static[path]
            ctype = mimetypes.guess_type(file.name)[0] or "text/plain"
            if file.suffix == ".js":
                ctype = "text/javascript"
            return self._send(200, file.read_bytes(), ctype + "; charset=utf-8", {"Cache-Control": "no-cache"})
        if path == "/api/me":
            return self._json({"login": security.valid_session(self._token()),
                               "setup": not security.has_password()})
        if not security.valid_session(self._token()):
            return self._json({"error": "Chưa đăng nhập"}, 401)
        routes = {"/api/state": state, "/api/results": results, "/api/schedules": schedules,
                  "/api/connections": connections, "/api/brand": lambda: db.get_setting("brand", {})}
        if path in routes:
            return self._json(routes[path]())
        if path == "/api/file":
            return self._file(query)
        redirect = f"http://127.0.0.1:{self.server.server_port}/oauth/youtube/callback"
        if path == "/oauth/youtube/start":
            nonce = secrets.token_urlsafe(16)
            db.set_setting("yt_state", nonce)
            return self._send(302, headers={"Location": channels.yt_auth_url(redirect, nonce)})
        if path == "/oauth/youtube/callback":
            if not query.get("code") or query.get("state") != db.get_setting("yt_state"):
                raise Bad("Kết nối YouTube không hợp lệ, hãy thử lại")
            db.set_setting("yt_state", None)
            channels.yt_exchange(query["code"], redirect)
            return self._send(302, headers={"Location": "/#connections"})
        self._json({"error": "Không có trang này"}, 404)

    def _file(self, query):
        folder = departments.job_folder(int(query["job"])).resolve()
        file = (folder / query["name"]).resolve()
        if file.parent != folder or not file.is_file() or file.suffix not in (".mp4", ".png", ".jpg"):
            return self._json({"error": "Không có file"}, 404)
        size = file.stat().st_size
        headers = {"Accept-Ranges": "bytes"}
        if query.get("download"):
            headers["Content-Disposition"] = f'attachment; filename="job{int(query["job"])}-{file.name}"'
        start, end, status = 0, size - 1, 200
        wanted = self.headers.get("Range", "")
        if wanted.startswith("bytes="):
            first, _, last = wanted[6:].partition("-")
            start = int(first) if first else max(size - int(last), 0)
            end = min(int(last), size - 1) if first and last else size - 1
            status = 206
            headers["Content-Range"] = f"bytes {start}-{end}/{size}"
        with file.open("rb") as f:
            f.seek(start)
            body = f.read(end - start + 1)
        self._send(status, body, mimetypes.guess_type(file.name)[0] or "application/octet-stream", headers)

    def _post(self, path, query):
        # Header riêng mà form từ trang khác không gửi được (chống CSRF)
        if self.headers.get("X-App") != "vpa":
            return self._json({"error": "Yêu cầu không hợp lệ"}, 403)
        length = int(self.headers.get("Content-Length") or 0)
        if length > 1_000_000:
            raise Bad("Dữ liệu quá lớn")
        body = json.loads(self.rfile.read(length) or b"{}")
        if path == "/api/setup":
            if security.has_password():
                raise Bad("Đã có mật khẩu")
            if len(body.get("password", "")) < 6:
                raise Bad("Mật khẩu ít nhất 6 ký tự")
            security.set_password(body["password"])
            return self._json({"ok": True})
        if path == "/api/login":
            token = security.login(str(body.get("user", "")), str(body.get("password", "")))
            if not token:
                time.sleep(1.5)
                return self._json({"error": "Sai tên đăng nhập hoặc mật khẩu"}, 401)
            cookie = f"vpa={token}; HttpOnly; SameSite=Lax; Path=/; Max-Age={security.SESSION_DAYS * 86400}"
            return self._json({"ok": True}, headers={"Set-Cookie": cookie})
        if not security.valid_session(self._token()):
            return self._json({"error": "Chưa đăng nhập"}, 401)
        extra = {}
        if path == "/api/logout":
            security.logout(self._token())
        elif path == "/api/password":
            if not security.login("admin", str(body.get("old", ""))):
                raise Bad("Mật khẩu cũ không đúng")
            if len(body.get("new", "")) < 6:
                raise Bad("Mật khẩu ít nhất 6 ký tự")
            security.set_password(body["new"])
        elif path == "/api/chat":
            text = str(body.get("text", "")).strip()[:4000]
            if not text:
                raise Bad("Bạn chưa nhập việc")
            director.handle(text)
        elif path == "/api/stop":
            db.set_setting("stop_all", bool(body.get("stop")))
            db.say("Đã dừng đăng tất cả." if body.get("stop") else "Đã cho đăng trở lại.")
        elif path == "/api/job":
            job_action(body)
        elif path == "/api/publication":
            publication_action(body)
        elif path == "/api/schedule":
            schedule_action(body)
        elif path == "/api/brand":
            db.set_setting("brand", {k: str(body.get(k, "")).strip() for k, _ in departments.BRAND_FIELDS})
        elif path == "/api/connections":
            save_connections(body)
        elif path == "/api/check":
            extra["message"] = check(body.get("name"))
        else:
            return self._json({"error": "Không có đường dẫn này"}, 404)
        WAKE.set()
        self._json({"ok": True, **extra})


class Server(ThreadingHTTPServer):
    allow_reuse_address = False  # trên Windows, tránh hai bản cùng chạy một cổng
    daemon_threads = True


def make_server(port):
    return Server(("127.0.0.1", port), Handler)
