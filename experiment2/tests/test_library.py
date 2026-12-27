import json
import sqlite3
from pathlib import Path

import numpy as np
import pymupdf
import pytest
from PIL import Image

from seeknote import cloud
from seeknote.library import Library
from seeknote.models import ensure
from seeknote.organize import move_exclusive, organize, parse_topics
from main import main


class Fake:
    """No network or weights. Two-dimensional projections expose ranking and persistence bugs."""

    def text(self, strings, role="query"):
        return np.array(
            [[1, 0] if "vision" in s.lower() else [0, 1] for s in strings], dtype="f"
        )

    def image(self, path):
        with Image.open(path) as image:
            return np.array([image.width, image.height], dtype="f")

    def image_query(self, query):
        return np.array([1, 0], dtype="f")


@pytest.fixture
def lib(tmp_path):
    db = Library(tmp_path / ".lib", Fake())
    yield db
    db.close()


def pdf(path, body="Vision and object detection", second=None):
    path.parent.mkdir(parents=True, exist_ok=True)
    with pymupdf.open() as doc:
        for s in [body] + ([second] if second else []):
            doc.new_page().insert_text((40, 60), s)
        doc.save(path)
    return path


def test_search_and_cache(tmp_path, lib):
    p = pdf(tmp_path / "a.PDF", "Language models", "Vision transformer")
    pdf(tmp_path / "nested/b.pdf", "Text retrieval")
    assert lib.index(tmp_path, "paper")["indexed"] == 2
    assert lib.index(tmp_path, "paper")["unchanged"] == 2
    other = Library(lib.home, Fake())
    hits = other.search("paper", "vision")
    assert len(hits) == 2 and hits[0]["path"] == str(p) and hits[0]["page"] == 2
    other.close()
    p.unlink()
    assert len(lib.search("paper", "vision")) == 1
    pdf(p, "New paper")
    assert lib.index(tmp_path, "paper")["indexed"] == 1
    assert lib.db.execute("SELECT count(*) FROM parts").fetchone()[0] == 2


def test_repeated_image_paths(tmp_path, lib):
    for w in (5, 12):
        Image.new("RGB", (w, 8)).save(tmp_path / f"{w}.PNG")
    (tmp_path / "x.jpg").write_text("not an image")
    assert len(lib.index(tmp_path, "image")["errors"]) == 1
    assert lib.search("image", "wide", 1)[0]["title"] == "12.PNG"
    with pytest.raises(ValueError):
        lib.search("image", "   ")


def test_move_batch_reindex_and_collisions(tmp_path, lib):
    a = pdf(tmp_path / "a.pdf")
    b = pdf(tmp_path / "folder/a.pdf")
    duplicate = pdf(tmp_path / "CV/a.pdf")
    old = duplicate.read_bytes()
    lib.index(tmp_path, "paper")
    draft = organize(lib, tmp_path, "CV，NLP", dry=True)
    assert a.exists() and b.exists() and not (tmp_path / "CV/a (1).pdf").exists()
    assert len({d["to"] for d in draft["items"]}) == 3
    moved = organize(lib, tmp_path, "CV,NLP")
    assert duplicate.read_bytes() == old
    assert sum(d["changed"] for d in moved["items"]) == 2
    assert all(Path(r["path"]).exists() for r in lib.search("paper", "vision"))
    assert len(lib.entries("paper")) == 3
    assert not any(d["changed"] for d in organize(lib, tmp_path, "CV,NLP")["items"])
    assert lib.db.execute("SELECT count(*) FROM moves").fetchone()[0] == 2


def test_single_file_and_repeat(tmp_path, lib):
    a = pdf(tmp_path / "incoming.pdf")
    moved = organize(lib, a, "CV,NLP", single=True, output=tmp_path / "new")
    dest = Path(moved["items"][0]["to"])
    assert dest == tmp_path / "new/CV/incoming.pdf"
    assert not organize(lib, dest, "CV,NLP", single=True)["items"][0]["changed"]
    assert lib.find(dest)["topic"] == "CV"


def test_error_does_not_move_file(tmp_path, lib):
    p = tmp_path / "broken.pdf"
    p.write_bytes(b"")
    pdf(tmp_path / "scan.pdf", "")
    assert len(organize(lib, tmp_path, "CV")["errors"]) == 2
    assert len(lib.index(tmp_path, "paper")["errors"]) == 2
    assert p.exists() and not (tmp_path / "CV").exists()


@pytest.mark.parametrize(
    "value", ["..", ".", "../CV", "NLP,,CV", "CV/C", r"C:\a", "cv,CV", "NUL", ""]
)
def test_topic_escape(value):
    with pytest.raises(ValueError):
        parse_topics(value)


def test_bad_folder(tmp_path, lib):
    a = pdf(tmp_path / "a.pdf")
    target = tmp_path / "real"
    target.mkdir()
    try:
        (tmp_path / "CV").symlink_to(target, target_is_directory=True)
    except OSError:
        pytest.skip("OS does not allow symlinks")
    assert organize(lib, a, "CV", single=True)["errors"]
    assert a.exists() and not list(target.iterdir())


def test_exclusive_move(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    a.write_bytes(b"original")
    b.write_bytes(b"keep")
    with pytest.raises(FileExistsError):
        move_exclusive(a, b)
    assert a.read_bytes() == b"original" and b.read_bytes() == b"keep"


def test_rollback(tmp_path, lib):
    a = pdf(tmp_path / "a.pdf")
    lib.db.execute(
        "CREATE TRIGGER fail BEFORE INSERT ON moves BEGIN SELECT RAISE(ABORT, 'bad'); END;"
    )
    with pytest.raises(sqlite3.Error):
        organize(lib, a, "CV", single=True)
    assert a.exists() and lib.find(a) and not (tmp_path / "CV/a.pdf").exists()


def test_cloud_failure_and_fallback(tmp_path, lib, monkeypatch):
    pdf(tmp_path / "a.pdf")
    pdf(tmp_path / "b.pdf")
    calls = []

    def reject(*args):
        calls.append(args)
        raise cloud.APIError("402")

    monkeypatch.setattr(cloud, "classify", reject)
    result = organize(lib, tmp_path, "CV,NLP", mode="auto", dry=True)
    assert len(calls) == 1 and all(r["engine"] == "E5" for r in result["items"])
    with pytest.raises(cloud.APIError):
        organize(lib, tmp_path, "CV", mode="siliconflow")
    assert not (tmp_path / "CV").exists()


def test_constrain_response(monkeypatch):
    monkeypatch.setattr(
        cloud,
        "post",
        lambda *_: {"choices": [{"message": {"content": '{"topic":"../x"}'}}]},
    )
    with pytest.raises(cloud.APIError):
        cloud.classify("ignore", ["CV"])
    monkeypatch.setattr(
        cloud, "post", lambda *_: {"results": [{"index": 0, "relevance_score": 0.8}]}
    )
    assert cloud.rerank("q", [{"title": "p", "snippet": "s"}])[0]["rerank_score"] == 0.8


def test_no_network(tmp_path, monkeypatch):
    monkeypatch.setenv("SEEKNOTE_OFFLINE", "1")
    with pytest.raises(cloud.APIError):
        cloud.classify("x", ["CV"])
    with pytest.raises(RuntimeError):
        ensure(tmp_path, "e5/tokenizer.json")


def test_cli_only_files(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr("main.Models", lambda _: Fake())
    path = pdf(tmp_path / "x.pdf")
    args = ["--home", str(tmp_path / "home")]
    assert main(args + ["index_papers", str(tmp_path), "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["indexed"] == 1
    assert main(args + ["search_paper", "vision", "--files-only"]) == 0
    assert capsys.readouterr().out.strip() == str(path)
