"""AI chính: đọc yêu cầu, chia việc, theo dõi, báo lại. Kèm lịch chạy hằng ngày."""
import json
import re
import threading
import time
import traceback
from datetime import datetime, timedelta

from . import ai, db, departments as dept, publisher

LOCK = threading.Lock()  # mỗi lúc một việc, tiết kiệm hạn mức Claude
QUOTA_WAIT_MINUTES = 30
MAX_REWRITES = 2


# ---------------- Nhận lệnh ----------------

def _channels(value):
    found = [c for c in publisher.ORDER if c in (value or [])]
    return found or ["wordpress", "facebook"]


def _clock(value):
    match = re.fullmatch(r"(\d{1,2}):(\d{2})", str(value or "").strip())
    if match and int(match[1]) < 24 and int(match[2]) < 60:
        return f"{int(match[1]):02d}:{match[2]}"
    return None


def create_job(request, topic, channels, want_video, publish_at=None, schedule_id=None):
    channels = _channels(channels)
    if want_video and not {"youtube", "tiktok"} & set(channels):
        channels += ["youtube", "tiktok"]
    want_video = bool(want_video or {"youtube", "tiktok"} & set(channels))
    return db.insert("jobs", request=request, topic=topic, channels=",".join(channels),
                     video=int(want_video), publish_at=publish_at, schedule_id=schedule_id,
                     created_at=db.now(), updated_at=db.now())


def create_schedule(topic, channels, want_video, clock, end_date=None, topics=None):
    channels = _channels(channels)
    # Đã qua giờ hôm nay thì bắt đầu từ mai
    passed = datetime.now().strftime("%H:%M") >= clock
    return db.insert("schedules", topic=topic, channels=",".join(channels), video=int(bool(want_video)),
                     time=clock, end_date=end_date or None, created_at=db.now(),
                     topics=json.dumps(topics or [], ensure_ascii=False),
                     last_run_date=db.now()[:10] if passed else None)


def run_schedule(schedule):
    topics = json.loads(schedule["topics"])
    topic = schedule["topic"]
    if topics:
        used = db.one("SELECT COUNT(*) n FROM jobs WHERE schedule_id=?", schedule["id"])["n"]
        if used >= len(topics):
            db.update("schedules", schedule["id"], active=0)
            db.say(f"Lệnh lặp #{schedule['id']} đã hết danh sách chủ đề nên tôi tạm dừng. Bạn thêm chủ đề nhé.")
            return None
        topic = f"{schedule['topic']}: {topics[used]}"
    job_id = create_job(f"Lệnh lặp hằng ngày: {topic}", topic, schedule["channels"].split(","),
                        schedule["video"], schedule_id=schedule["id"])
    db.say(f"Bắt đầu việc #{job_id} theo lệnh lặp #{schedule['id']}: {topic}")
    return job_id


def _context():
    schedules = db.query("SELECT id,topic,channels,time,end_date,active FROM schedules")
    jobs = db.query("SELECT id,topic,status,channels,error FROM jobs ORDER BY id DESC LIMIT 8")
    return (f"Lệnh lặp: {json.dumps(schedules, ensure_ascii=False)}\n"
            f"Việc gần đây: {json.dumps(jobs, ensure_ascii=False)}\n"
            f"Đang dừng đăng tất cả: {publisher.stopped()}")


def decide(text):
    shape = {"action": "create_job | create_schedule | update_schedule | pause_schedule | resume_schedule | "
                       "delete_schedule | run_schedule | cancel_job | stop_all | resume_all | answer",
             "reply": "câu trả lời ngắn bằng tiếng Việt cho người giao việc",
             "topic": "chủ đề", "channels": ["wordpress", "facebook", "youtube", "tiktok"], "video": False,
             "publish_at": "YYYY-MM-DD HH:MM hoặc null", "time": "HH:MM cho lệnh lặp",
             "end_date": "YYYY-MM-DD hoặc null", "topics": [], "id": "số của lệnh lặp hoặc việc, nếu cần"}
    history = db.query("SELECT role,text FROM messages ORDER BY id DESC LIMIT 6")[::-1]
    return ai.claude_json(
        "[TASK:director] Bạn là AI chính của một văn phòng ảo làm content. Hiểu yêu cầu và chọn một hành "
        "động. 'web' nghĩa là wordpress. Yêu cầu có video thì kênh video là youtube và tiktok. Chỉ liệt kê "
        "kênh người dùng muốn; không nói thì wordpress và facebook. 'Mỗi ngày...' là create_schedule. "
        "Thiếu thông tin quan trọng thì action=answer và hỏi lại.\n"
        f"Bây giờ: {db.now()}\n{_context()}\nHội thoại gần đây: {json.dumps(history, ensure_ascii=False)}\n"
        f"YÊU CẦU MỚI: {text}\n\nJSON cần trả về: {json.dumps(shape, ensure_ascii=False)}")


def act(text, plan):
    action, reply = plan.get("action"), str(plan.get("reply") or "")
    try:
        target = int(plan.get("id"))
    except (TypeError, ValueError):
        target = None
    topic = str(plan.get("topic") or text)
    if action == "create_job":
        publish_at = str(plan.get("publish_at") or "")
        publish_at = publish_at + ":00" if re.fullmatch(r"\d{4}-\d\d-\d\d \d\d:\d\d", publish_at) else None
        job_id = create_job(text, topic, plan.get("channels"), plan.get("video"), publish_at)
        return f"Đã nhận việc #{job_id}. {reply}"
    if action == "create_schedule":
        clock = _clock(plan.get("time"))
        if not clock:
            return "Bạn muốn chạy lúc mấy giờ mỗi ngày?"
        sid = create_schedule(topic, plan.get("channels"), plan.get("video"), clock,
                              plan.get("end_date"), plan.get("topics"))
        return f"Đã tạo lệnh lặp #{sid}, chạy lúc {clock} mỗi ngày. {reply}"
    if action in ("update_schedule", "pause_schedule", "resume_schedule", "delete_schedule", "run_schedule"):
        schedule = db.one("SELECT * FROM schedules WHERE id=?", target)
        if not schedule:
            return "Tôi không tìm thấy lệnh lặp đó. Bạn cho tôi số lệnh nhé."
        if action == "update_schedule":
            changes = {"time": _clock(plan.get("time")), "end_date": plan.get("end_date")}
            changes = {k: v for k, v in changes.items() if v}
            if not changes:
                return reply or "Bạn muốn đổi gì?"
            db.update("schedules", target, **changes)
        elif action == "delete_schedule":
            db.execute("DELETE FROM schedules WHERE id=?", target)
        elif action == "run_schedule":
            run_schedule(schedule)
        else:
            db.update("schedules", target, active=int(action == "resume_schedule"))
        return reply or "Đã xong."
    if action == "cancel_job":
        _, count = db.execute("UPDATE jobs SET status='cancelled' WHERE id=? AND status IN "
                              "('queued','waiting','ready','running')", target)
        return reply if count else "Việc đó không còn hủy được."
    if action in ("stop_all", "resume_all"):
        db.set_setting("stop_all", action == "stop_all")
    return reply or "Tôi chưa hiểu, bạn nói rõ hơn nhé."


def handle(text):
    db.say(text, "user")
    try:
        db.say(act(text, decide(text)))
    except ai.QuotaError:
        pending = db.get_setting("pending_chat", [])
        db.set_setting("pending_chat", pending + [text])
        db.say("Claude đang hết hạn mức. Tôi giữ yêu cầu này và làm khi hạn mức mở lại.")
    except ai.AIError as e:
        db.say(f"Chưa làm được: {e}")


# ---------------- Chạy việc ----------------

def _cancelled(job_id):
    return db.one("SELECT status FROM jobs WHERE id=?", job_id)["status"] == "cancelled"


class Stop(Exception):
    pass


def produce(job):
    """Nghiên cứu → viết → kiểm tra → ảnh/video. Kết quả từng bước được lưu để chạy tiếp."""
    jid = job["id"]
    data = json.loads(job["data"])

    def save():
        db.update("jobs", jid, data=json.dumps(data, ensure_ascii=False), updated_at=db.now())
        if _cancelled(jid):
            raise Stop()

    if "research" not in data:
        dept.step(jid, "research", "tìm nguồn", "running", "Đang tìm trên web")
        text, sources, suggestions = dept.research(job)
        if text.strip().startswith(dept.NO_IDEA):
            db.say(f"Việc #{jid}: không còn góc mới cho chủ đề này, tôi không đăng bài lặp.")
            dept.step(jid, "research", "tìm nguồn", "failed", "Hết góc mới")
            return "draft"
        match = re.search(r"(\d+)\s*giây", job["request"])
        data.update(research=text, sources=sources, suggestions=suggestions,
                    seconds=min(max(int(match[1]), 15), 90) if match else 45)
        dept.step(jid, "research", "tìm nguồn", "done", f"{len(sources)} nguồn")
        save()

    if "content" not in data:
        dept.step(jid, "content", "viết bài", "running", "Đang viết bài web và Facebook")
        data["content"] = dept.write_content(job, data)
        dept.step(jid, "content", "viết bài", "done", data["content"]["web"]["title"])
        save()
    if job["video"] and "script" not in data:
        dept.step(jid, "video", "kịch bản", "running", "Đang viết kịch bản")
        data["script"] = dept.write_script(job, data)
        dept.step(jid, "video", "kịch bản", "done", f"{len(data['script']['scenes'])} cảnh")
        save()

    # Soát chữ trước khi tốn tiền tạo ảnh và giọng
    while not data.get("approved"):
        dept.step(jid, "check", "soát nội dung", "running", "So với nguồn, từ cấm, bài cũ")
        issues = dept.review(job, data)
        data["issues"] = issues["content"] + issues["script"]
        if not data["issues"]:
            data["approved"] = True
            dept.step(jid, "check", "soát nội dung", "done", "Đạt")
            save()
            break
        dept.step(jid, "check", "soát nội dung", "failed", "; ".join(data["issues"]))
        if data.get("rewrites", 0) >= MAX_REWRITES:
            save()
            db.say(f"Việc #{jid} vẫn chưa đạt sau {MAX_REWRITES} lần viết lại, giữ ở bản nháp: "
                   + "; ".join(data["issues"])[:500])
            return "draft"
        data["rewrites"] = data.get("rewrites", 0) + 1
        if issues["content"]:
            dept.step(jid, "content", "viết bài", "running", f"Viết lại lần {data['rewrites']}")
            data["content"] = dept.write_content(job, data, issues["content"])
            dept.step(jid, "content", "viết bài", "done", data["content"]["web"]["title"])
        if issues["script"]:
            data["script"] = dept.write_script(job, data, issues["script"])
        save()

    content = data["content"]
    if job["video"]:
        content["youtube"] = data["script"]["youtube"]
        content["tiktok_caption"] = data["script"].get("tiktok_caption", "")
    if "wordpress" in job["channels"] and "cover" not in content:
        try:
            content["cover"] = dept.make_cover(job, data)
        except ai.AIError as e:
            content["cover"] = ""
            dept.step(jid, "content", "ảnh đại diện", "failed", str(e))
        save()
    if job["video"] and "video" not in data:
        try:
            data["video"] = dept.make_video(job, data)
            dept.step(jid, "video", "dựng video", "done", "Đã có video.mp4")
        except (ai.AIError, RuntimeError, OSError) as e:
            # Video hỏng không chặn bài web và Facebook
            dept.step(jid, "video", "dựng video", "failed", str(e))
            db.say(f"Việc #{jid}: chưa dựng được video ({e}).")
            data["video"] = ""
        save()
    return "ready"


def _report(job_id):
    pubs = db.query("SELECT * FROM publications WHERE job_id=?", job_id)
    lines = []
    for p in pubs:
        name = publisher.NAMES[p["channel"]]
        if p["status"] == "published":
            lines.append(f"• {name}: {p['url']}")
        elif p["status"] == "manual":
            lines.append(f"• {name}: video sẵn ở mục Kết quả, bạn tự đăng")
        elif p["status"] == "unknown":
            lines.append(f"• {name}: KHÔNG CHẮC đã lên chưa, bạn kiểm tra giúp. {p['error']}")
        else:
            lines.append(f"• {name}: chưa đăng. {p['error']}")
    db.say(f"Xong việc #{job_id}:\n" + "\n".join(lines))


def process(job):
    jid = job["id"]
    db.update("jobs", jid, status="running", error=None, updated_at=db.now())
    try:
        if not json.loads(job["data"]).get("produced"):
            status = produce(job)
            if status != "ready":
                return db.update("jobs", jid, status=status, updated_at=db.now())
            data = json.loads(db.one("SELECT data FROM jobs WHERE id=?", jid)["data"])
            data["produced"] = True
            db.update("jobs", jid, data=json.dumps(data, ensure_ascii=False))
        job = db.one("SELECT * FROM jobs WHERE id=?", jid)
        if _cancelled(jid):
            return
        if publisher.stopped() or (job["publish_at"] and job["publish_at"] > db.now()):
            dept.step(jid, "publish", "đăng bài", "waiting",
                      "Đang dừng đăng" if publisher.stopped() else f"Chờ tới {job['publish_at']}")
            return db.update("jobs", jid, status="ready", updated_at=db.now())
        data = json.loads(job["data"])
        if not data.get("video") and job["video"]:
            job["channels"] = ",".join(c for c in job["channels"].split(",") if c not in ("youtube", "tiktok"))
        dept.step(jid, "publish", "đăng bài", "running", "Đang đăng")
        status = publisher.publish_job(job)
        outcome = {"done": "Đã đăng đủ", "partial": "Đăng được một phần", "failed": "Chưa đăng được",
                   "ready": "Đang dừng đăng"}[status]
        dept.step(jid, "publish", "đăng bài", {"done": "done", "ready": "waiting"}.get(status, "failed"), outcome)
        db.update("jobs", jid, status=status, updated_at=db.now())
        if status != "ready":
            _report(jid)
    except Stop:
        pass
    except ai.QuotaError as e:
        resume = datetime.now() + timedelta(minutes=QUOTA_WAIT_MINUTES)
        db.update("jobs", jid, status="waiting", error=str(e),
                  resume_at=resume.replace(microsecond=0).isoformat(sep=" "), updated_at=db.now())
        dept.step(jid, "director", "AI chính", "waiting", "Chờ hạn mức Claude mở lại")
        notice = f"quota:{jid}:{db.now()[:10]}"
        if not db.get_setting(notice):
            db.set_setting(notice, True)
            later = "" if job["created_at"][:10] == db.now()[:10] else " Việc này đã phải chờ sang ngày sau."
            db.say(f"Claude hết hạn mức, tôi giữ việc #{jid} và tự chạy tiếp.{later}")
    except Exception as e:
        if not isinstance(e, ai.AIError):
            traceback.print_exc()
        db.update("jobs", jid, status="failed", error=str(e)[:500], updated_at=db.now())
        dept.step(jid, "director", "AI chính", "failed", str(e))
        db.say(f"Việc #{jid} lỗi: {e}")


def next_job():
    ready = "" if publisher.stopped() else \
        "OR (status='ready' AND (publish_at IS NULL OR publish_at<=:now))"
    with_now = f"SELECT * FROM jobs WHERE status='queued' OR (status='waiting' AND resume_at<=:now) {ready} " \
               "ORDER BY id LIMIT 1"
    now = db.now()
    return db.one(with_now.replace(":now", f"'{now}'"))


# ---------------- Lịch ----------------

def due_schedules():
    today, clock = db.now()[:10], datetime.now().strftime("%H:%M")
    # Lỡ giờ thì chạy bù một lần trong ngày; ngày đã qua thì bỏ
    for s in db.query("SELECT * FROM schedules WHERE active=1"):
        if s["end_date"] and today > s["end_date"]:
            db.update("schedules", s["id"], active=0)
        elif s["last_run_date"] != today and clock >= s["time"]:
            db.update("schedules", s["id"], last_run_date=today)
            run_schedule(s)


def daily_report():
    today = db.now()[:10]
    if datetime.now().strftime("%H:%M") < db.get_setting("report_time", "20:00") \
            or db.get_setting("last_report") == today:
        return
    db.set_setting("last_report", today)
    publisher.collect_stats()
    rows = db.query("SELECT status, COUNT(*) n FROM publications WHERE substr(at,1,10)=? GROUP BY status", today)
    counts = {r["status"]: r["n"] for r in rows}
    cost = db.one("SELECT COALESCE(SUM(usd),0) s FROM costs WHERE substr(at,1,10)=?", today)["s"]
    bad = counts.get("failed", 0) + counts.get("skipped", 0) + counts.get("unknown", 0)
    db.say(f"Báo cáo cuối ngày: đã đăng {counts.get('published', 0)} bài, {bad} bài lỗi hoặc cần xem, "
           f"chi phí Gemini ước tính {cost:.2f} USD.")
    try:
        days = ai.login_days_left()
        if days is not None and days <= 3:
            db.say(f"Đăng nhập Claude còn {days} ngày. Chạy 'claude auth login' để đăng nhập lại.")
    except (ai.AIError, OSError) as e:
        db.say(str(e))


def tick():
    """Một vòng làm việc. Trả về True nếu vừa xử lý một việc."""
    due_schedules()
    daily_report()
    pending = db.get_setting("pending_chat", [])
    retry_at = db.get_setting("pending_retry_at", "")
    if pending and db.now() >= retry_at:
        try:
            db.say(act(pending[0], decide(pending[0])))
            db.set_setting("pending_chat", pending[1:])
        except ai.QuotaError:
            later = datetime.now() + timedelta(minutes=QUOTA_WAIT_MINUTES)
            db.set_setting("pending_retry_at", later.replace(microsecond=0).isoformat(sep=" "))
    job = next_job()
    if not job:
        return False
    with LOCK:
        process(job)
    return True


def recover():
    publisher.recover()
    db.execute("UPDATE jobs SET status='queued' WHERE status='running'")


def loop(wake):
    while True:
        try:
            busy = tick()
        except Exception:
            traceback.print_exc()
            busy = False
            time.sleep(5)
        if not busy:
            wake.wait(20)
            wake.clear()
