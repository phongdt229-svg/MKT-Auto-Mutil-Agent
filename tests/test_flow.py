"""Chạy: python -m unittest discover -s tests -v   (AI và kênh đăng đều giả)."""
import json
import os
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from datetime import datetime, timedelta

_tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
os.environ["VPA_DATA"] = _tmp.name

from app import ai, channels, config, db, demo, departments, director, http, publisher, security, server  # noqa: E402
from app.sanitize import clean  # noqa: E402

demo.install()
publisher.RETRY_WAIT = 0
FAKES = {name: getattr(channels, name) for name in ("wp_publish", "fb_publish", "yt_publish")}


class Base(unittest.TestCase):
    def setUp(self):
        db.init()
        for table in ("settings", "sessions", "messages", "schedules", "jobs", "steps", "publications", "costs"):
            db.execute(f"DELETE FROM {table}")
        demo.install()
        for name, fn in FAKES.items():
            setattr(channels, name, fn)
        db.set_setting("report_time", "99:99")

    def run_job(self, **kwargs):
        args = dict(request="Viết về camera", topic="camera", channels=["wordpress", "facebook"], want_video=False)
        args.update(kwargs)
        jid = director.create_job(**args)
        director.process(db.one("SELECT * FROM jobs WHERE id=?", jid))
        return db.one("SELECT * FROM jobs WHERE id=?", jid)

    def pubs(self, jid):
        return {p["channel"]: p for p in db.query("SELECT * FROM publications WHERE job_id=?", jid)}


class FlowTest(Base):
    def test_web_and_facebook(self):
        job = self.run_job()
        self.assertEqual(job["status"], "done", job["error"])
        self.assertEqual({c: p["status"] for c, p in self.pubs(job["id"]).items()},
                         {"wordpress": "published", "facebook": "published"})

    def test_video_is_rendered_and_tiktok_is_manual(self):
        job = self.run_job(want_video=True)
        self.assertEqual(job["status"], "done", job["error"])
        video = departments.job_folder(job["id"]) / "video.mp4"
        self.assertGreater(video.stat().st_size, 1000)
        self.assertEqual(self.pubs(job["id"])["tiktok"]["status"], "manual")

    def test_banned_word_stays_draft_after_two_rewrites(self):
        db.set_setting("brand", {"banned": "chạy thử"})
        job = self.run_job()
        self.assertEqual(job["status"], "draft")
        self.assertEqual(json.loads(job["data"])["rewrites"], 2)
        self.assertEqual(self.pubs(job["id"]), {})

    def test_duplicate_is_not_published(self):
        self.run_job()
        self.assertEqual(self.run_job()["status"], "draft")

    def test_timeout_is_unknown_and_not_resent(self):
        calls = []

        def boom(*args):
            calls.append(1)
            raise http.HTTPError("hết giờ chờ")

        channels.wp_publish = boom
        job = self.run_job()
        pubs = self.pubs(job["id"])
        self.assertEqual(pubs["wordpress"]["status"], "unknown")
        self.assertEqual(pubs["facebook"]["status"], "skipped")
        publisher.publish_job(job)
        self.assertEqual(len(calls), 1)

    def test_connection_refused_is_retried(self):
        calls = []

        def flaky(content, sources):
            calls.append(1)
            if len(calls) < 3:
                raise http.HTTPError("không kết nối được", sent=False)
            return "1", "https://example.com/x"

        channels.wp_publish = flaky
        self.assertEqual(self.run_job()["status"], "done")
        self.assertEqual(len(calls), 3)

    def test_quota_keeps_job_and_resumes(self):
        def no_quota(prompt, job_id=None):
            raise ai.QuotaError("usage limit reached")

        ai.claude_json = no_quota
        job = self.run_job()
        self.assertEqual(job["status"], "waiting")
        self.assertIn("research", json.loads(job["data"]))
        ai.claude_json = demo.fake_claude_json
        director.process(job)
        self.assertEqual(db.one("SELECT status FROM jobs WHERE id=?", job["id"])["status"], "done")

    def test_stop_all_holds_until_released(self):
        db.set_setting("stop_all", True)
        job = self.run_job()
        self.assertEqual(job["status"], "ready")
        self.assertIsNone(director.next_job())
        db.set_setting("stop_all", False)
        director.process(director.next_job())
        self.assertEqual(db.one("SELECT status FROM jobs")["status"], "done")

    def test_daily_limit(self):
        db.set_setting("limits", {"wordpress": 0})
        job = self.run_job()
        self.assertEqual(job["status"], "failed")

    def test_schedule_runs_once_a_day(self):
        sid = director.create_schedule("camera", ["wordpress"], False, "23:59")
        db.update("schedules", sid, time="00:00", last_run_date="2000-01-01")
        director.due_schedules()
        director.due_schedules()
        self.assertEqual(db.one("SELECT COUNT(*) n FROM jobs")["n"], 1)

    def test_schedule_created_after_its_time_starts_tomorrow(self):
        director.create_schedule("camera", ["wordpress"], False, "00:00")
        director.due_schedules()
        self.assertEqual(db.one("SELECT COUNT(*) n FROM jobs")["n"], 0)

    def test_future_publish_time_waits(self):
        later = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d %H:%M:00")
        self.assertEqual(self.run_job(publish_at=later)["status"], "ready")
        self.assertIsNone(director.next_job())

    def test_chat_creates_schedule(self):
        director.handle("Mỗi ngày 8 giờ viết về camera")
        self.assertEqual(db.one("SELECT time FROM schedules")["time"], "08:00")


class SafetyTest(Base):
    def test_sanitize(self):
        dirty = '<p onclick="x()">a<script>bad()</script><a href="javascript:x">b</a><img src=x></p>'
        self.assertEqual(clean(dirty), '<p>a<a>b</a></p>')

    def test_secret_is_encrypted_and_env_wins(self):
        security.set_secret("gemini_key", "abc-123")
        self.assertNotIn("abc-123", json.dumps(db.query("SELECT * FROM settings")))
        self.assertEqual(security.get_secret("gemini_key"), "abc-123")
        os.environ["GEMINI_API_KEY"] = "from-env"
        try:
            self.assertEqual(security.get_secret("gemini_key"), "from-env")
        finally:
            del os.environ["GEMINI_API_KEY"]

    def test_env_file(self):
        path = db.data_dir() / "test.env"
        path.write_text('# c\nWP_URL="https://a.example"\nWP_USER=\n', encoding="utf-8")
        os.environ.pop("WP_URL", None)
        config.load_env_file(path)
        try:
            self.assertEqual(config.get("wp_url"), "https://a.example")
        finally:
            os.environ.pop("WP_URL", None)

    def test_web_login_and_guards(self):
        security.set_password("secret-pass")
        httpd = server.make_server(0)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{httpd.server_port}"

        def call(path, body=None, headers=None):
            req = urllib.request.Request(base + path, headers=headers or {},
                                         data=None if body is None else json.dumps(body).encode())
            try:
                with urllib.request.urlopen(req) as res:
                    return res.status, res.headers
            except urllib.error.HTTPError as e:
                return e.code, e.headers

        try:
            good = {"user": "admin", "password": "secret-pass"}
            self.assertEqual(call("/api/state")[0], 401)
            self.assertEqual(call("/api/login", good)[0], 403)  # thiếu X-App
            self.assertEqual(call("/api/login", {**good, "password": "x"}, {"X-App": "vpa"})[0], 401)
            status, headers = call("/api/login", good, {"X-App": "vpa"})
            self.assertEqual(status, 200)
            cookie = {"Cookie": headers["Set-Cookie"].split(";")[0]}
            for path in ("/api/state", "/api/results", "/api/schedules", "/api/connections", "/api/brand", "/"):
                self.assertEqual(call(path, headers=cookie)[0], 200, path)
            self.assertEqual(call("/api/state", headers={**cookie, "Host": "evil.example"})[0], 403)
            self.assertEqual(call("/api/file?job=1&name=../../app.db", headers=cookie)[0], 404)
        finally:
            httpd.shutdown()
            httpd.server_close()


if __name__ == "__main__":
    unittest.main()
