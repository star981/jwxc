"""武汉大学开源软件与技术课程 2026 · 殷泽峰 2026282110160
课堂入口。挂载提交版应用，只增加演示资源和七份样例的只读预览。
"""
from pathlib import Path
import argparse
import hashlib
import platform
import socket
import sys
import tempfile
import threading
import time
import webbrowser

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
if sys.platform == "win32" and sys.version_info[:2] == (3, 12):
    sys.path.insert(0, str(HERE / "win_deps"))
import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from app import Store, make_app, extract

ASSETS = HERE / "classroom"
FILES = sorted(p for p in (HERE / "examples").iterdir() if p.is_file() and p.name[:2] in
               {"01", "02", "03", "04", "05", "06", "07"} and p.suffix in
               {".txt", ".md", ".csv", ".json", ".html", ".docx", ".pdf"})
HEADERS = {"Content-Security-Policy": "default-src 'self'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'",
           "X-Content-Type-Options": "nosniff", "Cache-Control": "no-store"}

def create_demo(dbfile):
    demo = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    if len(FILES) != 7:
        raise RuntimeError("请保持 examples 目录中原有的七份课堂样例。")

    @demo.get("/")
    def index():
        return FileResponse(ASSETS / "index.html", headers=HEADERS)

    @demo.get("/original")
    def original():
        return FileResponse(HERE / "static/index.html", headers=HEADERS)

    @demo.get("/classroom/{name}")
    def asset(name: str):
        if name not in {"demo.js", "demo.css", "sea.svg", "logo.svg"}:
            raise HTTPException(404)
        mime = {".svg": "image/svg+xml", ".js": "text/javascript", ".css": "text/css"}
        return FileResponse(ASSETS / name, media_type=mime[Path(name).suffix], headers=HEADERS)

    @demo.get("/samples")
    def samples():
        return [{"name": p.name, "bytes": p.stat().st_size, "sha256": hashlib.sha256(p.read_bytes()).hexdigest()} for p in FILES]

    @demo.get("/runtime")
    def runtime():
        return {"os": platform.system(), "python": platform.python_version()}

    @demo.get("/samples/{i}")
    def sample(i: int, preview: bool = False):
        if not 0 <= i < len(FILES):
            raise HTTPException(404)
        path = FILES[i]
        if preview:
            kind, text = extract(path.name, path.read_bytes())
            return {"content": text, "format": kind, "filename": path.name, "title": path.name}
        return FileResponse(path, media_type="application/octet-stream", filename=path.name, headers=HEADERS)

    # 创建、查询、编辑、下载与删除全部交给原版应用，两个界面共享一份临时数据库。
    demo.mount("/", make_app(Store(dbfile)))
    return demo


def run():
    parser = argparse.ArgumentParser(description="本机课堂演示")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="whu-corpus-") as tmp, socket.socket() as sock:
        try:
            sock.bind(("127.0.0.1", args.port))
        except OSError:
            if args.port != 8765:
                raise
            sock.bind(("127.0.0.1", 0))
        url = "http://127.0.0.1:%s/" % sock.getsockname()[1]
        server = uvicorn.Server(uvicorn.Config(create_demo(Path(tmp)/"demo.db"), log_level="warning", access_log=False))
        print("\n  课堂演示   " + url + "\n  请保留此窗口。按 Ctrl+C 结束，演示数据随即清除。\n", flush=True)
        if not args.no_browser:
            def launch():
                for _ in range(200):
                    if server.started:
                        webbrowser.open(url)
                        return
                    time.sleep(.05)
            threading.Thread(target=launch, daemon=True).start()
        try:
            server.run(sockets=[sock])
        except KeyboardInterrupt:
            print("\n  演示已结束。")


if __name__ == "__main__":
    run()
