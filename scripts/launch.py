"""Windows launcher. Run with the project's Python environment."""
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import time
from urllib.request import build_opener, ProxyHandler
import webbrowser


ROOT = Path(__file__).resolve().parents[1]
HTTP = build_opener(ProxyHandler({}))
HOST = "127.0.0.1"


def ready(url, backend):
    try:
        with HTTP.open(url, timeout=2) as response:
            content = response.read(65536).decode()
        if backend:
            data = json.loads(content)
            return data.get("status") == "ok" and data.get("engine") == "CadQuery/OpenCascade"
        return "ChatCAD Parametric Workbench" in content and "/@vite/client" in content
    except (OSError, ValueError, AttributeError):
        return False


def ensure(name, port, command, directory):
    backend = name == "FastAPI"
    url = f"http://{HOST}:{port}/" + ("api/health" if backend else "")
    if ready(url, backend):
        print(f"{name} 已运行，复用端口 {port}")
        return
    with socket.socket() as probe:
        probe.settimeout(0.5)
        occupied = probe.connect_ex((HOST, port)) == 0
    process = None
    if not occupied:
        if not command[0] or (not backend and not Path(command[1]).exists()):
            raise RuntimeError("缺少 Node.js 或 Vite，请按 README 安装并在 frontend 执行 npm ci")
        print(f"正在启动 {name} ...", flush=True)
        process = subprocess.Popen(command, cwd=ROOT / directory,
                                   creationflags=subprocess.CREATE_NO_WINDOW,
                                   stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                   stderr=subprocess.DEVNULL)
    for _ in range(15 if occupied else 90):
        if ready(url, backend):
            print(f"{name} 就绪，端口 {port}")
            return
        if process and process.poll() is not None:
            hint = "检查 backend 虚拟环境及 requirements.txt" if backend else "检查 Node.js 和 frontend 依赖"
            raise RuntimeError(f"{name} 退出，代码 {process.returncode}。{hint}，可运行 scripts/start_{directory}.ps1 查看详情。")
        time.sleep(0.5)
    reason = "端口已占用且未识别到 ChatCAD 服务" if occupied else "启动超时"
    raise RuntimeError(f"{name} {port} {reason}，请检查 {url}")


def main():
    os.environ["OPENBLAS_NUM_THREADS"] = "1"
    ensure("FastAPI", 8000, [sys.executable, "-m", "uvicorn", "app.main:app",
                             "--host", HOST, "--port", "8000"], "backend")
    vite = ROOT / "frontend/node_modules/vite/bin/vite.js"
    ensure("Vite", 5173, [shutil.which("node"), str(vite), "--host", HOST,
                          "--port", "5173", "--strictPort"], "frontend")
    url = "http://127.0.0.1:5173/"
    print(f"ChatCAD 已就绪 {url}")
    if not webbrowser.open(url):
        raise RuntimeError("无法自动打开浏览器，请访问 " + url)


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError) as error:
        print("启动失败：", error)
        sys.exit(1)
