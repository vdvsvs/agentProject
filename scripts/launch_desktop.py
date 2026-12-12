"""Open the local Windows knowledge workspace from a desktop shortcut."""

import ctypes
import json
import subprocess
import sys
import time
import webbrowser
from datetime import datetime
from pathlib import Path
from urllib.error import URLError
from urllib.request import ProxyHandler, build_opener

ROOT = Path(__file__).resolve().parents[1]
URL = "http://127.0.0.1:8001"
HTTP = build_opener(ProxyHandler({}))


def ready():
    try:
        with HTTP.open(URL + "/api/status", timeout=1) as response:
            status = json.load(response)
    except URLError:
        return False
    if not isinstance(status, dict) or status.get("name") != "sample_docs":
        raise RuntimeError("8001 端口已被其他服务使用，请关闭该服务后重试。")
    return True


def main():
    if ready():
        webbrowser.open(URL)
        return
    log_dir = ROOT / "output" / "verification"
    log_dir.mkdir(parents=True, exist_ok=True)
    log_path = log_dir / f"desktop-{datetime.now():%Y%m%d-%H%M%S-%f}.log"
    python = Path(sys.executable).with_name("python.exe")
    with log_path.open("w", encoding="utf-8") as log:
        process = subprocess.Popen(
            [str(python), "-u", str(ROOT / "web_server.py"),
             "--host", "127.0.0.1", "--port", "8001", "--search-mode", "hybrid"],
            cwd=ROOT, stdin=subprocess.DEVNULL, stdout=log, stderr=log,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline:
        if ready():
            webbrowser.open(URL)
            return
        if process.poll() is not None:
            raise RuntimeError(f"服务启动失败，详情请查看：\n{log_path}")
        time.sleep(0.3)
    process.terminate()
    process.wait(timeout=5)
    raise RuntimeError(f"服务启动超过 60 秒，已停止本次启动。请查看：\n{log_path}")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        ctypes.windll.user32.MessageBoxW(None, str(error), "企业知识库问答启动失败", 0x10)
        raise SystemExit(1)
