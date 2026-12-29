"""Đăng, gỡ, kiểm tra và đọc số liệu cho WordPress, Facebook Page, YouTube."""
import base64
import json
import mimetypes
import urllib.parse
from html import escape
from pathlib import Path

from . import config, http, security

GRAPH = "https://graph.facebook.com/v27.0"
YT_SCOPES = "https://www.googleapis.com/auth/youtube.upload https://www.googleapis.com/auth/youtube.force-ssl"


class NotConfigured(Exception):
    pass


def _need(*values):
    if not all(values):
        raise NotConfigured("Kênh này chưa được kết nối (mục Kết nối)")


# ---------------- WordPress ----------------

def _wp():
    base = (config.get("wp_url")).rstrip("/")
    user, password = config.get("wp_user"), security.get_secret("wp_password")
    _need(base, user, password)
    host = urllib.parse.urlsplit(base).hostname
    if not base.startswith("https://") and host not in ("localhost", "127.0.0.1"):
        raise NotConfigured("Web WordPress phải dùng HTTPS")
    token = base64.b64encode(f"{user}:{password}".encode()).decode()
    # ?rest_route= chạy được cả khi chưa bật permalink đẹp
    return base + "/?rest_route=/wp/v2", {"Authorization": "Basic " + token}


def _wp_category(api, auth, name):
    found = http.request("GET", api + "/categories", auth, {"search": name}).json()
    for item in found:
        if item["name"].casefold() == escape(name, quote=False).casefold():
            return item["id"]
    return http.request("POST", api + "/categories", auth, json_body={"name": name}).json()["id"]


def wp_publish(content, sources):
    api, auth = _wp()
    web = content["web"]
    body = web["html"]
    if sources:
        items = "".join(f'<li><a href="{escape(s["url"])}" rel="nofollow noopener" target="_blank">'
                        f'{escape(s["title"])}</a></li>' for s in sources[:8])
        body += f"<h2>Nguồn tham khảo</h2><ul>{items}</ul>"
    post = {"title": web["title"], "content": body, "status": "publish",
            "excerpt": web.get("seo_description", "")}
    # Ảnh và chuyên mục lỗi không được làm hỏng cả bài
    try:
        if web.get("category"):
            post["categories"] = [_wp_category(api, auth, web["category"])]
        image = content.get("cover")
        if image and Path(image).exists():
            name = Path(image).name
            media = http.request("POST", api + "/media", {
                **auth, "Content-Type": mimetypes.guess_type(name)[0] or "image/png",
                "Content-Disposition": f'attachment; filename="{name}"',
            }, data=Path(image).read_bytes()).json()
            post["featured_media"] = media["id"]
    except (http.HTTPError, KeyError, TypeError):
        pass
    res = http.request("POST", api + "/posts", auth, json_body=post).json()
    return str(res["id"]), res["link"]


def wp_delete(remote_id):
    api, auth = _wp()
    http.request("DELETE", f"{api}/posts/{int(remote_id)}", auth)


def wp_check():
    api, auth = _wp()
    me = http.request("GET", api + "/users/me", auth, {"context": "edit"}).json()
    if not me.get("capabilities", {}).get("publish_posts"):
        raise NotConfigured("Tài khoản này không có quyền đăng bài")
    return "Đăng nhập: " + me.get("name", "")


# ---------------- Facebook Page ----------------

def _fb():
    page, token = config.get("fb_page_id"), security.get_secret("fb_token")
    _need(page, token)
    return page, {"Authorization": "Bearer " + token}


def fb_publish(message, link=None):
    page, auth = _fb()
    form = {"message": message}
    if link:
        form["link"] = link
    res = http.request("POST", f"{GRAPH}/{page}/feed", auth, form=form).json()
    return res["id"], "https://www.facebook.com/" + res["id"]


def fb_delete(remote_id):
    _, auth = _fb()
    http.request("DELETE", f"{GRAPH}/{remote_id}", auth)


def fb_check():
    page, auth = _fb()
    res = http.request("GET", f"{GRAPH}/{page}", auth, {"fields": "name"}).json()
    return "Page: " + res.get("name", "")


def fb_stats(remote_id):
    _, auth = _fb()
    res = http.request("GET", f"{GRAPH}/{remote_id}", auth,
                       {"fields": "reactions.summary(true),comments.summary(true),shares"}).json()
    return {"cảm xúc": res.get("reactions", {}).get("summary", {}).get("total_count", 0),
            "bình luận": res.get("comments", {}).get("summary", {}).get("total_count", 0),
            "chia sẻ": res.get("shares", {}).get("count", 0)}


# ---------------- YouTube ----------------

def yt_auth_url(redirect_uri, state):
    client_id = config.get("yt_client_id")
    _need(client_id, security.get_secret("yt_client_secret"))
    return "https://accounts.google.com/o/oauth2/v2/auth?" + urllib.parse.urlencode({
        "client_id": client_id, "redirect_uri": redirect_uri, "response_type": "code",
        "scope": YT_SCOPES, "access_type": "offline", "prompt": "consent", "state": state})


def _token(**extra):
    form = {"client_id": config.get("yt_client_id"),
            "client_secret": security.get_secret("yt_client_secret"), **extra}
    return http.request("POST", "https://oauth2.googleapis.com/token", form=form).json()


def yt_exchange(code, redirect_uri):
    res = _token(code=code, redirect_uri=redirect_uri, grant_type="authorization_code")
    if not res.get("refresh_token"):
        raise NotConfigured("Google không trả refresh token, hãy kết nối lại")
    security.set_secret("yt_refresh", res["refresh_token"])


def _yt():
    refresh = security.get_secret("yt_refresh")
    _need(refresh)
    try:
        token = _token(refresh_token=refresh, grant_type="refresh_token")["access_token"]
    except http.HTTPError as e:
        # Lỗi lấy token thì chắc chắn chưa đăng gì
        raise http.HTTPError(str(e), e.status, sent=False)
    return {"Authorization": "Bearer " + token}


def yt_publish(video_path, meta):
    auth = _yt()
    size = Path(video_path).stat().st_size
    body = {"snippet": {"title": meta["title"][:100], "description": meta.get("description", ""),
                        "tags": meta.get("tags", [])[:15], "categoryId": "22"},
            "status": {"privacyStatus": config.get("yt_privacy", "public"),
                       "selfDeclaredMadeForKids": False, "containsSyntheticMedia": True}}
    try:
        start = http.request(
            "POST", "https://www.googleapis.com/upload/youtube/v3/videos",
            {**auth, "X-Upload-Content-Type": "video/mp4", "X-Upload-Content-Length": str(size)},
            {"uploadType": "resumable", "part": "snippet,status"}, json_body=body)
    except http.HTTPError as e:
        raise http.HTTPError(str(e), e.status, sent=False)
    res = http.request("PUT", start.headers["Location"], {**auth, "Content-Type": "video/mp4"},
                       data=Path(video_path).read_bytes(), timeout=900).json()
    return res["id"], "https://youtube.com/shorts/" + res["id"]


def yt_delete(remote_id):
    http.request("DELETE", "https://www.googleapis.com/youtube/v3/videos", _yt(), {"id": remote_id})


def yt_check():
    res = http.request("GET", "https://www.googleapis.com/youtube/v3/channels", _yt(),
                       {"part": "snippet", "mine": "true"}).json()
    items = res.get("items") or []
    if not items:
        raise NotConfigured("Tài khoản Google này chưa có kênh YouTube")
    return "Kênh: " + items[0]["snippet"]["title"]


def yt_stats(remote_id):
    res = http.request("GET", "https://www.googleapis.com/youtube/v3/videos", _yt(),
                       {"part": "statistics", "id": remote_id}).json()
    stats = (res.get("items") or [{}])[0].get("statistics", {})
    return {"xem": int(stats.get("viewCount", 0)), "thích": int(stats.get("likeCount", 0))}


DELETE = {"wordpress": wp_delete, "facebook": fb_delete, "youtube": yt_delete}
CHECK = {"wordpress": wp_check, "facebook": fb_check, "youtube": yt_check}
STATS = {"facebook": fb_stats, "youtube": yt_stats}
