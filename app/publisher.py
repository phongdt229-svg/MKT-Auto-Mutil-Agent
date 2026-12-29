"""Phòng Đăng bài: đúng kênh, không đăng trùng, không tự đăng lại khi không chắc."""
import json
import time

from . import channels, db, http

ORDER = ["wordpress", "facebook", "youtube", "tiktok"]
NAMES = {"wordpress": "WordPress", "facebook": "Facebook", "youtube": "YouTube", "tiktok": "TikTok"}
DEFAULT_LIMITS = {"wordpress": 3, "facebook": 3, "youtube": 2, "tiktok": 2}
RETRY_WAIT = 5


def stopped():
    return bool(db.get_setting("stop_all", False))


def limit(channel):
    return int((db.get_setting("limits") or {}).get(channel, DEFAULT_LIMITS[channel]))


def _record(job_id, channel, status, url=None, remote_id=None, error=None):
    db.execute(
        "INSERT INTO publications(job_id,channel,status,url,remote_id,error,at) VALUES(?,?,?,?,?,?,?) "
        "ON CONFLICT(job_id,channel) DO UPDATE SET status=excluded.status,url=excluded.url,"
        "remote_id=excluded.remote_id,error=excluded.error,at=excluded.at",
        job_id, channel, status, url, remote_id, error, db.now())


def _posted_today(channel):
    return db.one("SELECT COUNT(*) n FROM publications WHERE channel=? AND status='published' "
                  "AND substr(at,1,10)=?", channel, db.now()[:10])["n"]


def _send(job, data, channel):
    content = data["content"]
    if channel == "wordpress":
        return channels.wp_publish(content, data.get("sources", []))
    if channel == "facebook":
        web = db.one("SELECT url FROM publications WHERE job_id=? AND channel='wordpress' "
                     "AND status='published'", job["id"])
        return channels.fb_publish(content["facebook"], web["url"] if web else None)
    return channels.yt_publish(data["video"], content["youtube"])


def publish_one(job, data, channel):
    existing = db.one("SELECT status FROM publications WHERE job_id=? AND channel=?", job["id"], channel)
    if existing:
        return
    wanted = job["channels"].split(",")
    if channel == "tiktok":
        return _record(job["id"], channel, "manual", error="Tải video và caption rồi tự đăng")
    if channel == "facebook" and "wordpress" in wanted and not db.one(
            "SELECT 1 x FROM publications WHERE job_id=? AND channel='wordpress' AND status='published'",
            job["id"]):
        return _record(job["id"], channel, "skipped", error="Chờ bài web đăng được để gắn link")
    if _posted_today(channel) >= limit(channel):
        return _record(job["id"], channel, "skipped", error=f"Đã đủ {limit(channel)} bài hôm nay")
    # Ghi 'sending' trước khi gọi: nếu máy tắt giữa chừng thì biết là không chắc
    _record(job["id"], channel, "sending")
    for attempt in range(3):
        try:
            remote_id, url = _send(job, data, channel)
            return _record(job["id"], channel, "published", url=url, remote_id=remote_id)
        except channels.NotConfigured as e:
            return _record(job["id"], channel, "failed", error=str(e))
        except http.HTTPError as e:
            if (not e.sent or e.status == 429) and attempt < 2:
                time.sleep(RETRY_WAIT)
                continue
            status = "unknown" if e.maybe_done else "failed"
            return _record(job["id"], channel, status, error=str(e)[:500])
        except Exception as e:  # lỗi lạ sau khi đã gửi: coi là không chắc
            return _record(job["id"], channel, "unknown", error=f"{type(e).__name__}: {e}"[:500])


def publish_job(job):
    """Đăng các kênh còn thiếu. Trả về trạng thái cuối của việc."""
    data = json.loads(job["data"])
    wanted = [c for c in ORDER if c in job["channels"].split(",")]
    for channel in wanted:
        if stopped():
            return "ready"
        publish_one(job, data, channel)
    states = [r["status"] for r in db.query("SELECT status FROM publications WHERE job_id=?", job["id"])]
    if all(s in ("published", "manual", "removed") for s in states):
        return "done"
    return "partial" if any(s in ("published", "manual") for s in states) else "failed"


def recover():
    """Chạy lúc khởi động: bài đang gửi dở thì không biết đã lên chưa."""
    db.execute("UPDATE publications SET status='unknown', error='Công cụ tắt khi đang đăng. "
               "Hãy kiểm tra trên kênh.' WHERE status='sending'")


def remove(publication_id):
    pub = db.one("SELECT * FROM publications WHERE id=?", publication_id)
    if not pub or pub["status"] != "published" or pub["channel"] not in channels.DELETE:
        raise ValueError("Bài này không gỡ được")
    channels.DELETE[pub["channel"]](pub["remote_id"])
    db.update("publications", publication_id, status="removed", at=db.now())


def collect_stats():
    rows = db.query("SELECT * FROM publications WHERE status='published' AND at >= date('now','-30 day')")
    for pub in rows:
        fetch = channels.STATS.get(pub["channel"])
        if not fetch:
            continue
        try:
            db.update("publications", pub["id"],
                      stats=json.dumps(fetch(pub["remote_id"]), ensure_ascii=False))
        except (http.HTTPError, channels.NotConfigured, KeyError, ValueError):
            pass
