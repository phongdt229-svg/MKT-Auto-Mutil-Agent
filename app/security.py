"""Mật khẩu đăng nhập (PBKDF2) và mã hóa khóa kết nối (Windows DPAPI)."""
import base64
import ctypes
import hashlib
import hmac
import secrets
import sys
from ctypes import wintypes
from datetime import datetime, timedelta

from . import config, db

ITERATIONS = 310_000
SESSION_DAYS = 14


def _hash(password, salt):
    return hashlib.pbkdf2_hmac("sha256", password.encode(), salt, ITERATIONS)


def set_password(password, username="admin"):
    salt = secrets.token_bytes(16)
    db.set_setting("admin", {"user": username, "salt": salt.hex(), "hash": _hash(password, salt).hex()})
    db.execute("DELETE FROM sessions")


def has_password():
    return db.get_setting("admin") is not None


def login(username, password):
    """Trả về token phiên nếu đúng, ngược lại None."""
    admin = db.get_setting("admin")
    if not admin:
        return None
    ok = hmac.compare_digest(_hash(password, bytes.fromhex(admin["salt"])).hex(), admin["hash"])
    if not (ok and username == admin["user"]):
        return None
    token = secrets.token_urlsafe(32)
    expires = (datetime.now() + timedelta(days=SESSION_DAYS)).isoformat(sep=" ")
    db.execute("INSERT INTO sessions(token,expires) VALUES(?,?)", token, expires)
    return token


def valid_session(token):
    return bool(token and db.one("SELECT 1 x FROM sessions WHERE token=? AND expires>?", token, db.now()))


def logout(token):
    db.execute("DELETE FROM sessions WHERE token=?", token)


class _Blob(ctypes.Structure):
    _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]


def _dpapi(data, protect):
    """Chỉ tài khoản Windows hiện tại giải mã được."""
    buf = ctypes.create_string_buffer(data, len(data))
    src = _Blob(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)))
    out = _Blob()
    fn = ctypes.windll.crypt32.CryptProtectData if protect else ctypes.windll.crypt32.CryptUnprotectData
    if not fn(ctypes.byref(src), None, None, None, None, 0, ctypes.byref(out)):
        raise OSError("Không mã hóa/giải mã được bằng DPAPI")
    try:
        return ctypes.string_at(out.pbData, out.cbData)
    finally:
        ctypes.windll.kernel32.LocalFree(out.pbData)


def _require_windows():
    if sys.platform != "win32":
        raise OSError("Bản này mã hóa khóa bằng DPAPI, chỉ chạy trên Windows")


def set_secret(name, value):
    _require_windows()
    db.set_setting("secret:" + name, base64.b64encode(_dpapi(value.encode(), True)).decode())


def get_secret(name):
    if config.from_env(name):
        return config.from_env(name)
    stored = db.get_setting("secret:" + name)
    if not stored:
        return ""
    _require_windows()
    return _dpapi(base64.b64decode(stored), False).decode()
