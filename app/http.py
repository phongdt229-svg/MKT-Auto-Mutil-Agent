"""Gọi HTTP bằng thư viện chuẩn.

HTTPError.sent cho biết yêu cầu có thể đã tới máy chủ hay chưa, để không đăng trùng bài.
"""
import json
import socket
import urllib.error
import urllib.parse
import urllib.request


class HTTPError(Exception):
    def __init__(self, message, status=None, sent=True):
        super().__init__(message)
        self.status = status
        self.sent = sent

    @property
    def maybe_done(self):
        """Không chắc phía kia đã làm hay chưa."""
        return self.sent and (self.status is None or self.status >= 500)


class Response:
    def __init__(self, status, headers, body):
        self.status, self.headers, self.body = status, headers, body

    def json(self):
        try:
            return json.loads(self.body or b"{}")
        except ValueError:
            raise HTTPError("Máy chủ trả về không phải JSON", self.status)


def request(method, url, headers=None, params=None, json_body=None, form=None, data=None, timeout=120):
    headers = {"User-Agent": "VanPhongAo/1.0", **(headers or {})}
    if params:
        url += ("&" if "?" in url else "?") + urllib.parse.urlencode(params)
    if json_body is not None:
        data = json.dumps(json_body).encode()
        headers["Content-Type"] = "application/json"
    elif form is not None:
        data = urllib.parse.urlencode(form).encode()
        headers["Content-Type"] = "application/x-www-form-urlencoded"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    host = urllib.parse.urlsplit(url).netloc
    try:
        with urllib.request.urlopen(req, timeout=timeout) as res:
            return Response(res.status, res.headers, res.read())
    except urllib.error.HTTPError as e:
        detail = e.read()[:400].decode("utf-8", "replace")
        raise HTTPError(f"{host} trả lỗi {e.code}: {detail}", e.code)
    except urllib.error.URLError as e:
        unsent = isinstance(e.reason, (socket.gaierror, ConnectionRefusedError))
        raise HTTPError(f"Không kết nối được {host}: {e.reason}", sent=not unsent)
    except (TimeoutError, ConnectionError, OSError) as e:
        raise HTTPError(f"Mất kết nối với {host}: {e}")
