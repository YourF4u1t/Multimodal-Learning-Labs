"""Extraction, incremental indexing, and exact cosine search over a local SQLite store."""

from __future__ import annotations

import re
import sqlite3
import unicodedata
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pymupdf

from .ranking import adjust, terms_of

FORMATS = {
    "paper": {".pdf"},
    "image": {".jpg", ".jpeg", ".webp", ".png", ".bmp", ".tif", ".tiff"},
}
SCHEMA = """
CREATE TABLE IF NOT EXISTS files(
    id INTEGER PRIMARY KEY, path TEXT UNIQUE NOT NULL, kind TEXT NOT NULL,
    size INTEGER NOT NULL, mtime INTEGER NOT NULL, title TEXT NOT NULL,
    pages INTEGER NOT NULL, topic TEXT, encoder TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS parts(
    fid INTEGER REFERENCES files(id) ON DELETE CASCADE,
    page INTEGER NOT NULL, snippet TEXT NOT NULL, vector BLOB NOT NULL
);
CREATE INDEX IF NOT EXISTS by_file ON parts(fid);
CREATE TABLE IF NOT EXISTS annotations(
    fid INTEGER PRIMARY KEY REFERENCES files(id) ON DELETE CASCADE,
    favorite INTEGER NOT NULL DEFAULT 0, tags TEXT NOT NULL DEFAULT '[]'
);
CREATE TABLE IF NOT EXISTS workspace(name TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS moves(
    id INTEGER PRIMARY KEY, old TEXT, new TEXT, topic TEXT, engine TEXT,
    moved_at TEXT DEFAULT (datetime('now','localtime'))
);
"""
ENCODER = {"paper": "e5-small-v1", "image": "siglip2-base-v1"}


def files_in(directory, kind):
    root = Path(directory).expanduser().resolve(strict=True)
    if not root.is_dir():
        raise ValueError(f"需要目录路径：{root}")
    return sorted(
        p
        for p in root.rglob("*")
        if p.suffix.lower() in FORMATS[kind]
        and p.is_file()
        and not p.is_symlink()
        and not p.name.startswith(".")
    )


def stamp(path):
    s = path.stat()
    return (s.st_size, s.st_mtime_ns)


def current(row):
    p = Path(row["path"])
    try:
        return (
            p.is_file()
            and not p.is_symlink()
            and stamp(p) == (row["size"], row["mtime"])
        )
    except OSError:
        return False


def clean(s):
    s = unicodedata.normalize("NFKC", s)
    s = re.sub(r"([a-z])-\s*\n([a-z])", r"\1\2", s)
    s = re.sub(r"(?im)^arxiv:\s*\d+\.\d+[^\n]*", "", s)
    return " ".join(s.replace("\x00", "").split())


def paper_title(doc, first):
    meta = clean((doc.metadata or {}).get("title") or "")
    if 6 < len(meta) < 220 and not re.search(
        r"untitled|microsoft word|\.tex$|\.dvi$", meta, re.IGNORECASE
    ):
        return meta
    candidates = []
    for block in doc[0].get_text("dict", flags=0)["blocks"]:
        for line in block.get("lines", []):
            if line["dir"][0] < 0.9 or line["bbox"][1] > doc[0].rect.height * 0.48:
                continue
            value = clean("".join(s["text"] for s in line["spans"]))
            if len(value) >= 3:
                candidates.append((max(s["size"] for s in line["spans"]), value))
    if candidates:
        largest = max(s for s, _ in candidates)
        title = " ".join(v for s, v in candidates if s >= largest * 0.94)
        if 3 <= len(title) <= 220:
            return title
    return first[:90]


@dataclass
class Paper:
    title: str
    pages: list[str]

    @classmethod
    def read(cls, path):
        with pymupdf.open(path) as doc:
            if not doc.is_pdf or doc.needs_pass:
                raise ValueError("无法读取或 PDF 已加密")
            pages = [clean(page.get_text()) for page in doc]
            first = next((p for p in pages if p), "")
            if not first:
                raise ValueError("没有可提取的文字，扫描件请先 OCR")
            return cls(paper_title(doc, first), pages)

    def summary(self):
        front = " ".join(self.pages[:3])
        match = re.search(r"\babstract\b|摘\s*要", front, re.IGNORECASE)
        if match:
            front = front[match.end() :]
            front = re.split(
                r"(?:\b1\.?\s+introduction\b|\bkeywords\b|关键词|引言)",
                front,
                flags=re.IGNORECASE,
            )[0]
        return self.title + "\n" + front[:1450].strip(" :：.—-")

    def chunks(self):
        for page, text in enumerate(self.pages, 1):
            step = (
                360 if len(re.findall(r"[\u4e00-\u9fff]", text[:500])) > 100 else 1050
            )
            start = 0
            while start < len(text):
                end = min(start + step, len(text))
                if end < len(text):
                    split = max(
                        text.rfind(sep, start + step * 2 // 3, end)
                        for sep in (" ", "。")
                    )
                    if split > start:
                        end = split + 1
                yield page, text[start:end].strip()
                if end == len(text):
                    break
                start = end - step // 10
                if step > 500:
                    boundary = text.find(" ", start, start + 35)
                    if boundary >= 0:
                        start = boundary + 1


class Library:
    def __init__(self, home, models):
        self.home = Path(home)
        self.home.mkdir(parents=True, exist_ok=True)
        self.models = models
        self.db = sqlite3.connect(self.home / "index.sqlite3", timeout=20)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.executescript(SCHEMA)

    def close(self):
        self.db.close()

    def find(self, path):
        return self.db.execute(
            "SELECT * FROM files WHERE path=?", (str(path),)
        ).fetchone()

    def index_one(self, path, kind, *, paper=None, topic=None, force=False):
        before = stamp(path)
        existing = self.find(path)
        if (
            not force
            and existing
            and current(existing)
            and existing["encoder"] == ENCODER[kind]
        ):
            if topic and topic != existing["topic"]:
                with self.db:
                    self.db.execute(
                        "UPDATE files SET topic=? WHERE id=?", (topic, existing["id"])
                    )
            return False
        if kind == "paper":
            paper = paper or Paper.read(path)
            title, count = paper.title, len(paper.pages)
            parts = list(paper.chunks())
            vectors = self.models.text(
                [title + " — " + text for _, text in parts], "passage"
            )
        else:
            title, count, parts = path.name, 1, [(0, "")]
            vectors = [self.models.image(path)]
        if stamp(path) != before:
            raise ValueError("建立索引期间文件被改动，请重新导入")
        # Each file commits atomically. A failed re-import cannot replace a complete index.
        with self.db:
            self.db.execute(
                """INSERT INTO files(path, kind, size, mtime, title, pages, topic, encoder)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT(path) DO UPDATE SET
                size=excluded.size,mtime=excluded.mtime,title=excluded.title,pages=excluded.pages,
                topic=coalesce(excluded.topic,files.topic),encoder=excluded.encoder""",
                (str(path), kind, *before, title, count, topic, ENCODER[kind]),
            )
            fid = self.find(path)["id"]
            self.db.execute("DELETE FROM parts WHERE fid=?", (fid,))
            self.db.executemany(
                "INSERT INTO parts VALUES (?,?,?,?)",
                [
                    (fid, page, text, np.asarray(v, dtype="<f4").tobytes())
                    for (page, text), v in zip(parts, vectors, strict=True)
                ],
            )
        return True

    def index(self, directory, kind, force=False, report=None):
        paths = files_in(directory, kind)
        summary = {"indexed": 0, "unchanged": 0, "errors": []}
        for n, path in enumerate(paths, 1):
            if report:
                report(f"[{n}/{len(paths)}] {path.name}")
            try:
                changed = self.index_one(path, kind, force=force)
                summary["indexed" if changed else "unchanged"] += 1
            except (
                ValueError,
                OSError,
                pymupdf.FileDataError,
                pymupdf.EmptyFileError,
            ) as exc:
                summary["errors"].append({"path": str(path), "error": str(exc)})
        return summary

    def entries(self, kind):
        return [
            dict(r)
            for r in self.db.execute(
                "SELECT * FROM files WHERE kind=? AND encoder=? ORDER BY id",
                (kind, ENCODER[kind]),
            )
            if current(r)
        ]

    def stats(self):
        return {kind: len(self.entries(kind)) for kind in FORMATS}

    def search(self, kind, query, k=5, rerank=None):
        query = query.strip()
        if not query or k < 1:
            raise ValueError("请提供查询内容和正整数 k")
        docs = {r["id"]: r for r in self.entries(kind)}
        if not docs:
            return []
        q = (
            self.models.text([query])[0]
            if kind == "paper"
            else self.models.image_query(query)
        )
        rows = self.db.execute(
            """SELECT fid,page,snippet,vector FROM parts JOIN files ON files.id=parts.fid
                                    WHERE kind=? AND encoder=?""",
            (kind, ENCODER[kind]),
        )
        terms = terms_of(query)
        best = {}
        while batch := rows.fetchmany(512):
            matrix = np.stack([np.frombuffer(r["vector"], dtype="<f4") for r in batch])
            for row, score in zip(batch, matrix @ q):
                fid = row["fid"]
                if fid not in docs:
                    continue
                score = float(score)
                rank = score
                if kind == "paper":
                    rank += adjust(terms, docs[fid]["title"], row["snippet"])
                if fid not in best or rank > best[fid]["rank"]:
                    best[fid] = {
                        **docs[fid],
                        "page": row["page"],
                        "snippet": row["snippet"],
                        "score": score,
                        "rank": rank,
                    }
        results = sorted(best.values(), key=lambda item: -item["rank"])
        if rerank and results:
            results = rerank(query, results[: max(12, k)])
        return results[:k]
