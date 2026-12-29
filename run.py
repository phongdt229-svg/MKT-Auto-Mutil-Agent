"""Chạy công cụ.

  python run.py                  mở văn phòng ảo tại http://127.0.0.1:8765
  python run.py --demo           chạy thử với AI và kênh giả, dữ liệu riêng
  python run.py --set-password   đặt lại mật khẩu admin
  python run.py --autostart      tự mở cùng Windows (--no-autostart để bỏ)
"""
import argparse
import getpass
import os
import shutil
import subprocess
import sys
import threading
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def startup_file():
    return Path(os.environ["APPDATA"]) / "Microsoft/Windows/Start Menu/Programs/Startup/van-phong-ao.vbs"


def open_window(url):
    """Mở dạng cửa sổ ứng dụng toàn màn hình nếu có Chrome/Edge."""
    roots = [os.environ.get(k, "") for k in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA")]
    for root in filter(None, roots):
        for rel in ("Google/Chrome/Application/chrome.exe", "Microsoft/Edge/Application/msedge.exe"):
            exe = Path(root) / rel
            if exe.exists():
                return subprocess.Popen([str(exe), f"--app={url}", "--start-fullscreen"])
    webbrowser.open(url)


def main():
    parser = argparse.ArgumentParser(description="Văn phòng ảo làm content")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--demo", action="store_true")
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--set-password", action="store_true")
    parser.add_argument("--autostart", action="store_true")
    parser.add_argument("--no-autostart", action="store_true")
    args = parser.parse_args()

    if args.autostart:
        python = shutil.which("pythonw") or sys.executable
        command = f'"{python}" "{ROOT / "run.py"}" --no-browser'.replace('"', '""')
        startup_file().write_text(f'CreateObject("WScript.Shell").Run "{command}", 0, False\n', encoding="utf-16")
        return print("Đã bật tự mở cùng Windows:", startup_file())
    if args.no_autostart:
        startup_file().unlink(missing_ok=True)
        return print("Đã tắt tự mở cùng Windows")

    # pythonw không có cửa sổ lệnh: ghi nhật ký ra file
    if sys.stdout is None:
        (ROOT / "data").mkdir(exist_ok=True)
        sys.stdout = sys.stderr = open(ROOT / "data" / "app.log", "a", encoding="utf-8", buffering=1)
    else:
        sys.stdout.reconfigure(encoding="utf-8")
    if args.demo:
        os.environ["VPA_DATA"] = str(ROOT / "data-demo")

    from app import config, db, demo, director, security, server
    config.load_env_file()
    db.init()

    if args.set_password:
        password = getpass.getpass("Mật khẩu admin mới: ")
        if len(password) < 6:
            sys.exit("Mật khẩu ít nhất 6 ký tự")
        security.set_password(password)
        return print("Đã đổi mật khẩu")
    if not security.has_password() and os.environ.get("ADMIN_PASSWORD"):
        security.set_password(os.environ["ADMIN_PASSWORD"])
    if args.demo:
        demo.DELAY = 1.5
        demo.install()

    url = f"http://127.0.0.1:{args.port}"
    try:
        httpd = server.make_server(args.port)
    except OSError:
        print(f"Cổng {args.port} đang dùng, có thể công cụ đã chạy: {url}")
        if not args.no_browser:
            open_window(url)
        return
    director.recover()
    threading.Thread(target=director.loop, args=(server.WAKE,), daemon=True).start()
    print(f"Văn phòng ảo đang chạy tại {url}" + (" (CHẠY THỬ)" if args.demo else ""))
    print("Nhấn Ctrl+C để tắt.")
    if not args.no_browser:
        open_window(url)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("Đã tắt")


if __name__ == "__main__":
    main()
