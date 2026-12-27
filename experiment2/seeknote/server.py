"""Loopback UI. Same-origin mutations, no client-supplied filesystem paths."""

from __future__ import annotations

import io
import json
import os
import re
import secrets
import shutil
import sqlite3
import threading
import time
import webbrowser
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pymupdf
from PIL import Image, ImageOps

from . import qa
from . import workspace as ws
from .graph import graph
from .library import Library, current

WEB = Path(__file__).with_name("web")
STATIC = {
    "/favicon.svg": ("favicon.svg", "image/svg+xml"),
    "/": ("index.html", "text/html; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript"),
    "/style.css": ("style.css", "text/css"),
}


def handler(home, models):
    # PyMuPDF and the shared lazy model instances are used serially.
    lock = threading.RLock()
    plans = {}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def send(self, data, mime="application/json; charset=utf-8", status=200):
            if not isinstance(data, bytes):
                data = json.dumps(data, ensure_ascii=False).encode()
            self.headers_for(mime, status, len(data))
            self.wfile.write(data)

        def headers_for(self, mime, status, size):
            self.send_response(status)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(size))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Cross-Origin-Resource-Policy", "same-origin")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'self'; style-src 'self' 'unsafe-inline'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'",
            )
            self.end_headers()

        def do_POST(self):
            host = self.headers.get("Host")
            if (
                host
                not in (
                    f"127.0.0.1:{self.server.server_port}",
                    f"localhost:{self.server.server_port}",
                )
                or self.headers.get("Origin") != "http://" + str(host)
                or self.headers.get("X-SeekNote") != "1"
            ):
                return self.send({"error": "仅接受本机同源操作"}, status=403)
            stream = False

            def emit(item):
                self.wfile.write((json.dumps(item, ensure_ascii=False) + "\n").encode())
                self.wfile.flush()

            try:
                url = urlsplit(self.path)
                size = int(self.headers.get("Content-Length", "0"))
                limit = 64 * 1024**2 if url.path == "/upload" else 2 * 1024**2
                if not 0 < size <= limit:
                    raise ValueError("文件为空或请求过大，单文件上限 64 MB")
                body = self.rfile.read(size)
                if len(body) != size:
                    raise ValueError("上传中断")
                with closing(Library(home, models)) as lib:
                    if url.path == "/upload":
                        with lock:
                            result = ws.upload(
                                lib, parse_qs(url.query)["name"][0], body
                            )
                        return self.send(result)
                    if self.headers.get_content_type() != "application/json":
                        raise ValueError("仅接受 JSON")
                    data = json.loads(body)
                    if not isinstance(data, dict):
                        raise TypeError("无效的请求")
                    if url.path == "/ask":
                        ids = data.get("ids", [])
                        history = data.get("history", [])
                        if (
                            not isinstance(history, list)
                            or not isinstance(ids, list)
                            or any(type(i) != int for i in ids)
                        ):
                            raise ValueError("请检查对话和选文范围")
                        history = [
                            dict(
                                question=str(t["question"])[:500],
                                answer=str(t["answer"])[:500],
                            )
                            for t in history[-2:]
                        ]
                        self.send_response(200)
                        self.send_header(
                            "Content-Type", "application/x-ndjson; charset=utf-8"
                        )
                        self.send_header("Cache-Control", "no-store")
                        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
                        self.end_headers()
                        stream = True
                        result = qa.ask(
                            lib,
                            str(data["question"]),
                            ids,
                            history,
                            data.get("engine", "auto"),
                            emit,
                            lock=lock,
                        )
                        return emit(dict(result=result))
                    with lock:
                        if url.path == "/annotate":
                            return self.send(ws.annotate(lib, data))
                        if url.path == "/preferences":
                            for key, val in data.items():
                                if key not in (
                                    "theme",
                                    "queries",
                                    "engine",
                                    "chat",
                                    "scope",
                                ):
                                    raise ValueError("无效选项")
                                if key == "theme" and val not in ("light", "dark"):
                                    raise ValueError("无效外观")
                                if key == "engine" and val not in (
                                    "local",
                                    "auto",
                                    "siliconflow",
                                    "extract",
                                ):
                                    raise ValueError("无效模式")
                                if key in (
                                    "queries",
                                    "chat",
                                    "scope",
                                ) and not isinstance(val, list):
                                    raise ValueError("无效记录")
                                ws.store(lib, key, val)
                            return self.send(dict(ok=True))
                        if url.path == "/plan":
                            rows = ws.plan(lib, data["ids"], data["topics"])
                            if len(plans) >= 16:
                                plans.pop(next(iter(plans)))
                            token = secrets.token_urlsafe(32)
                            plans[token] = (time.monotonic(), rows)
                            return self.send(dict(token=token, items=rows))
                        if url.path == "/apply":
                            start, rows = plans.pop(data["token"], (0, None))
                            if not rows or time.monotonic() - start > 600:
                                raise ValueError("计划已过期，请重新预览")
                            return self.send(ws.apply_plan(lib, rows))
                        if url.path == "/reindex":
                            items = ws.selected(lib, data["ids"])
                            for row in items:
                                lib.index_one(
                                    Path(row["path"]), row["kind"], force=True
                                )
                            return self.send(dict(count=len(items)))
                        return self.send({"error": "未知操作"}, status=404)
            except (BrokenPipeError, ConnectionResetError):
                return
            except (
                ValueError,
                KeyError,
                TypeError,
                AttributeError,
                RuntimeError,
                sqlite3.Error,
                OSError,
                OverflowError,
                Image.DecompressionBombError,
            ) as exc:
                error = {"error": str(exc) or "操作失败"}
                if stream:
                    return emit(error)
                self.send(error, status=400)

        def do_GET(self):
            if self.headers.get("Host") not in (
                f"127.0.0.1:{self.server.server_port}",
                f"localhost:{self.server.server_port}",
            ):
                return self.send_error(403)
            url = urlsplit(self.path)
            params = parse_qs(url.query)
            try:
                if url.path in STATIC:
                    name, mime = STATIC[url.path]
                    return self.send((WEB / name).read_bytes(), mime)
                with closing(Library(home, models)) as lib:
                    if url.path == "/graph":
                        with lock:
                            return self.send(graph(lib))
                    if url.path == "/catalog":
                        with lock:
                            return self.send(ws.catalog(lib))
                    if url.path == "/preferences":
                        defaults = dict(
                            theme="light", engine="auto", queries=[], chat=[], scope=[]
                        )
                        return self.send(
                            dict(
                                local=qa.available(lib),
                                offline=os.getenv("SEEKNOTE_OFFLINE") == "1",
                                **{k: ws.load(lib, k, v) for k, v in defaults.items()},
                            )
                        )
                    if url.path == "/stats":
                        return self.send(lib.stats())
                    if url.path == "/history":
                        changes = lib.db.execute("""SELECT moves.*,files.id AS fid,files.title AS title FROM moves
                          LEFT JOIN files ON files.path=moves.new ORDER BY moves.id DESC LIMIT 200""")
                        return self.send([dict(d) for d in changes])
                    if url.path == "/search":
                        kind = params["kind"][0]
                        q = params.get("q", [""])[0].strip()
                        limit = int(params.get("k", ["6"])[0])
                        if (
                            kind not in ("paper", "image")
                            or not 1 <= limit <= 200
                            or len(q) > 500
                        ):
                            raise ValueError("请检查检索参数")
                        with lock:
                            hits = (
                                lib.search(kind, q, limit)
                                if q
                                else lib.entries(kind)[:limit]
                            )
                        return self.send(hits)
                    match = re.fullmatch(r"/(preview|file)/(\d{1,12})", url.path)
                    if match:
                        item = lib.db.execute(
                            "SELECT * FROM files WHERE id=?", (int(match[2]),)
                        ).fetchone()
                        if item and current(item):
                            path = Path(item["path"])
                            if match[1] == "file":
                                with path.open("rb") as f:
                                    mime = "application/pdf"
                                    if item["kind"] == "image":
                                        with Image.open(path) as opened:
                                            mime = opened.get_format_mimetype()
                                    self.headers_for(
                                        mime or "application/octet-stream",
                                        200,
                                        item["size"],
                                    )
                                    return shutil.copyfileobj(f, self.wfile)
                            if item["kind"] == "paper":
                                with lock, pymupdf.open(path) as doc:
                                    number = int(params.get("page", ["1"])[0])
                                    if not 1 <= number <= len(doc):
                                        raise ValueError("无效页码")
                                    page = doc[number - 1]
                                    needle = params.get("mark", [""])[0].strip()[:80]
                                    if needle:
                                        for box in page.search_for(needle)[:80]:
                                            page.add_highlight_annot(box)
                                    scale = 1550 / max(
                                        page.rect.width, page.rect.height
                                    )
                                    content = page.get_pixmap(
                                        matrix=pymupdf.Matrix(scale, scale)
                                    ).tobytes("jpeg")
                            else:
                                with Image.open(path) as im:
                                    im = ImageOps.exif_transpose(im).convert("RGB")
                                    im.thumbnail((720, 600))
                                    buf = io.BytesIO()
                                    im.save(buf, "JPEG", quality=90)
                                    content = buf.getvalue()
                            return self.send(content, "image/jpeg")
                self.send_error(404)
            except (BrokenPipeError, ConnectionResetError):
                pass
            except (ValueError, IndexError, KeyError):
                self.send({"error": "查询或页码无效"}, status=400)
            except (RuntimeError, OSError, sqlite3.Error) as exc:
                self.send({"error": str(exc)}, status=500)

    return Handler


def serve(home, models, port, launch):
    with closing(Library(home, models)):
        pass
    with ThreadingHTTPServer(("127.0.0.1", port), handler(home, models)) as httpd:
        url = f"http://127.0.0.1:{httpd.server_port}/"
        print(f"知寻  {url}   使用 Ctrl+C 停止", flush=True)
        if launch:
            webbrowser.open(url)
        httpd.serve_forever()
