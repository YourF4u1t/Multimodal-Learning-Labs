"""Web operations use current index IDs only. Uploads are private copies."""

import json
import re
from pathlib import Path

from PIL import Image

from .library import FORMATS, current
from .organize import Classifier, Paper, next_path, organize, parse_topics


def load(lib, name, default):
    row = lib.db.execute("SELECT value FROM workspace WHERE name=?", (name,)).fetchone()
    return json.loads(row[0]) if row else default


def store(lib, name, value):
    with lib.db:
        lib.db.execute(
            "INSERT OR REPLACE INTO workspace VALUES(?,?)",
            (name, json.dumps(value, ensure_ascii=False)),
        )


def catalog(lib):
    annotations = {
        a["fid"]: dict(favorite=bool(a["favorite"]), tags=json.loads(a["tags"]))
        for a in lib.db.execute("SELECT * FROM annotations")
    }
    return [
        dict(d, **annotations.get(d["id"], dict(favorite=False, tags=[])))
        for kind in FORMATS
        for d in lib.entries(kind)
    ]


def selected(lib, ids, kind=None):
    if (
        not isinstance(ids, list)
        or not 1 <= len(ids) <= 500
        or any(type(i) != int for i in ids)
    ):
        raise ValueError("请选择 1 至 500 个文件")
    items = []
    for i in dict.fromkeys(ids):
        row = lib.db.execute("SELECT * FROM files WHERE id=?", (i,)).fetchone()
        if not row or not current(row) or (kind and row["kind"] != kind):
            raise ValueError("文件已变化，请刷新资料库")
        if Path(row["path"]).resolve() != Path(row["path"]):
            raise ValueError("路径已更改")
        items.append(dict(row))
    return items


def annotate(lib, data):
    rows = selected(lib, data["ids"])
    if "favorite" in data and type(data["favorite"]) != bool:
        raise ValueError("无效收藏状态")
    tags = data.get("tags", [])
    if (
        not isinstance(tags, list)
        or len(tags) > 24
        or any(not isinstance(s, str) or not 1 <= len(s) <= 32 for s in tags)
    ):
        raise ValueError("最多 24 个标签，每个 1 至 32 字")
    with lib.db:
        for row in rows:
            i = row["id"]
            lib.db.execute("INSERT OR IGNORE INTO annotations(fid) VALUES(?)", (i,))
            if "favorite" in data:
                lib.db.execute(
                    "UPDATE annotations SET favorite=? WHERE fid=?",
                    (data["favorite"], i),
                )
            if "tags" in data:
                old = (
                    json.loads(
                        lib.db.execute(
                            "SELECT tags FROM annotations WHERE fid=?", (i,)
                        ).fetchone()[0]
                    )
                    if data.get("append")
                    else []
                )
                combined = list(dict.fromkeys(old + tags))
                if len(combined) > 24:
                    raise ValueError("已有标签与新标签合计超过 24 个")
                lib.db.execute(
                    "UPDATE annotations SET tags=? WHERE fid=?",
                    (json.dumps(combined, ensure_ascii=False), i),
                )
    return {"count": len(rows)}


def upload(lib, name, body):
    ext = Path(name).suffix.lower()
    kind = next((k for k, suffixes in FORMATS.items() if ext in suffixes), None)
    if (
        not kind
        or len(name.encode()) > 210
        or name.startswith(".")
        or re.search(r'[<>:"/\\|?*\x00-\x1f]', name)
    ):
        raise ValueError("文件名无效，请选择 PDF 或图片")
    base = lib.home / "uploads"
    if base.is_symlink():
        raise ValueError("上传目录无效")
    base.mkdir(exist_ok=True)
    target = next_path(Path(name), base, set())
    with target.open("xb") as f:
        try:
            f.write(body)
            f.flush()
            if kind == "image":
                with Image.open(target) as im:
                    if im.format not in ("PNG", "JPEG", "GIF", "WEBP", "BMP", "TIFF"):
                        raise ValueError("不支持的图片内容")
                    im.verify()
            lib.index_one(target, kind)
        except BaseException:
            target.unlink(missing_ok=True)
            raise
    return dict(lib.find(target))


def plan(lib, ids, topics):
    rows = selected(lib, ids, "paper")
    labels = parse_topics(topics)
    if len(labels) > 30:
        raise ValueError("最多指定 30 个主题")
    classifier = Classifier(lib.models, labels, "local")
    result = []
    reserved = set()
    for r in rows:
        path = Path(r["path"])
        topic, _ = classifier.choose(Paper.read(path))
        base = path.parent
        if base.name in labels or base.name == r["topic"]:
            base = base.parent
        folder = base / topic
        if folder.is_symlink() or folder.resolve().parent != base:
            raise ValueError("归档目录不可用")
        dest = next_path(path, folder, reserved)
        reserved.add(dest)
        result.append(
            dict(
                id=r["id"],
                title=r["title"],
                src=str(path),
                dest=str(dest),
                topic=topic,
                mtime=str(r["mtime"]),
                size=r["size"],
            )
        )
    return result


def apply_plan(lib, rows):
    # The server stores the approved plan. A changed path or collision requires a fresh preview.
    errors = []
    count = 0
    for r in rows:
        try:
            item = selected(lib, [r["id"]], "paper")[0]
            dest = Path(r["dest"])
            if (
                item["path"] != r["src"]
                or str(item["mtime"]) != r["mtime"]
                or item["size"] != r["size"]
                or dest.parent.is_symlink()
                or dest.parent.resolve() != dest.parent
                or next_path(Path(r["src"]), dest.parent, set()) != dest
            ):
                raise ValueError("文件或目标已变化，需重新预览")
            res = organize(
                lib, r["src"], r["topic"], single=True, output=dest.parent.parent
            )
            if res["errors"]:
                raise ValueError(res["errors"][0]["error"])
            count += 1
        except (OSError, ValueError, RuntimeError) as e:
            errors.append(r["title"] + " · " + str(e))
    return dict(count=count, errors=errors)
