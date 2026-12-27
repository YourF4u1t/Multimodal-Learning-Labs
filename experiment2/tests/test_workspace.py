import io
import json
import threading
from contextlib import closing
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest
import requests
from PIL import Image
from test_library import Fake, pdf

from seeknote import qa, workspace as ws
from seeknote.graph import graph
from seeknote.library import Library
from seeknote.server import handler


@pytest.fixture
def fixture_lib(tmp_path):
    with closing(Library(tmp_path / "library", Fake())) as lib:
        pdf(
            tmp_path / "a.pdf",
            "Vision transformer object detection",
            "Vision for segmentation.",
        )
        pdf(
            tmp_path / "b.pdf",
            "Vision and object detection",
            "References [1] Vision transformer object detection.",
        )
        lib.index(tmp_path, "paper")
        yield lib


def test_citation_direction_and_semantic_edge(fixture_lib):
    data = graph(fixture_lib)
    assert len(data["nodes"]) == 2
    assert [e for e in data["edges"] if e["kind"] == "cite"] == [
        {"source": 2, "target": 1, "kind": "cite", "page": 2}
    ]
    assert [e["score"] for e in data["edges"] if e["kind"] == "similar"] == [1]


def test_graph_excludes_stale_entries(fixture_lib):
    Path(fixture_lib.entries("paper")[0]["path"]).unlink()
    assert len(graph(fixture_lib)["nodes"]) == 1
    assert not graph(fixture_lib)["edges"]


def test_multiple_sources_numbering(fixture_lib):
    result = qa.ask(fixture_lib, "vision", engine="auto")
    assert result["engine"] == "extract"
    assert {s["id"] for s in result["sources"][:2]} == {1, 2}
    for number, s in enumerate(result["sources"], 1):
        assert s["number"] == number and s["page"] > 0
        assert fixture_lib.db.execute(
            "SELECT 1 FROM parts WHERE fid=? AND page=? AND snippet=?",
            (s["id"], s["page"], s["snippet"]),
        ).fetchone()


def test_scope_and_empty_library(fixture_lib):
    lib = fixture_lib
    assert {s["id"] for s in qa.ask(lib, "vision", [2])["sources"]} == {2}
    with pytest.raises(ValueError):
        qa.ask(lib, "vision", [999])
    with pytest.raises(ValueError):
        qa.ask(lib, " ", [])
    with pytest.raises(ValueError):
        qa.ask(lib, "vision", list(range(7)))
    for f in lib.entries("paper"):
        Path(f["path"]).unlink()
    assert qa.ask(lib, "vision")["engine"] == "none"


def test_generation_and_followup(fixture_lib, monkeypatch):
    def pieces(lib, messages):
        assert "first question" in messages[-1]["content"]
        assert "Vision and object" in messages[-1]["content"]
        yield "[1]"
        yield " answer"

    monkeypatch.setattr(qa, "available", lambda lib: True)
    monkeypatch.setattr(qa, "local_tokens", pieces)
    events = []
    result = qa.ask(
        fixture_lib,
        "vision",
        [2],
        [{"question": "first question", "answer": "last answer"}],
        emit=events.append,
    )
    assert result["answer"] == "[1] answer" and result["engine"] == "local"
    assert events[-1] == {"delta": " answer"}


@pytest.mark.parametrize(
    "output,expect",
    [
        ("[73] invalid", "extract"),
        ("missing citation", "extract"),
        ("证据不足。", "none"),
    ],
)
def test_reject_unknown_citations(fixture_lib, monkeypatch, output, expect):
    monkeypatch.setattr(qa, "available", lambda lib: True)
    monkeypatch.setattr(qa, "local_tokens", lambda lib, messages: iter([output]))
    result = qa.ask(fixture_lib, "vision")
    assert result["engine"] == expect and output not in result["answer"]


def test_offline_cloud_fallback(fixture_lib, monkeypatch):
    monkeypatch.setenv("SEEKNOTE_OFFLINE", "1")
    result = qa.ask(fixture_lib, "vision", engine="siliconflow")
    assert result["engine"] == "extract" and "离线" in result["warning"]


def test_favorites_tags_and_atomic_validation(fixture_lib):
    lib = fixture_lib
    ws.annotate(lib, dict(ids=[1], favorite=True, tags=["课内"]))
    ws.annotate(lib, dict(ids=[1, 2], append=True, tags=["精读", "精读"]))
    with pytest.raises(ValueError):
        ws.annotate(lib, dict(ids=[1, 300], favorite=False))
    one, two = ws.catalog(lib)
    assert (
        one["tags"] == ["课内", "精读"] and one["favorite"] and two["tags"] == ["精读"]
    )


def test_plan_rejects_change_and_collision(fixture_lib):
    lib = fixture_lib
    rows = ws.plan(lib, [1, 2], "CV")
    assert all(Path(i["src"]).exists() and not Path(i["dest"]).exists() for i in rows)
    Path(rows[0]["src"]).write_bytes(b"changed")
    dst = Path(rows[1]["dest"])
    dst.parent.mkdir()
    dst.write_bytes(b"other")
    assert len(ws.apply_plan(lib, rows)["errors"]) == 2
    assert dst.read_bytes() == b"other" and Path(rows[1]["src"]).exists()


def test_copy_and_archive(fixture_lib):
    lib = fixture_lib
    raw = Path(lib.entries("paper")[0]["path"]).read_bytes()
    a, b = [ws.upload(lib, "copy.pdf", raw) for _ in range(2)]
    assert a["path"] != b["path"]
    ws.annotate(lib, dict(ids=[a["id"]], favorite=True))
    plan = ws.plan(lib, [a["id"]], "CV,NLP")
    assert ws.apply_plan(lib, plan) == {"count": 1, "errors": []}
    assert Path(plan[0]["dest"]).read_bytes() == raw
    assert next(row for row in ws.catalog(lib) if row["id"] == a["id"])["favorite"]


def test_invalid_upload_cleanup(fixture_lib):
    lib = fixture_lib
    for name in ["../f.png", "/tmp/evil.pdf", "a.svg", "f.jpg"]:
        with pytest.raises((ValueError, OSError)):
            ws.upload(lib, name, b"junk")
    assert not list((lib.home / "uploads").glob("*"))


def test_loopback_mutations_and_stream(fixture_lib):
    lib = fixture_lib
    with ThreadingHTTPServer(("127.0.0.1", 0), handler(lib.home, Fake())) as srv:
        worker = threading.Thread(target=srv.serve_forever, daemon=True)
        worker.start()
        try:
            url = f"http://127.0.0.1:{srv.server_port}"

            def post(path, **kwargs):
                return requests.post(
                    url + path,
                    headers={"Origin": url, "X-SeekNote": "1"},
                    timeout=5,
                    **kwargs,
                )

            assert (
                requests.post(url + "/annotate", json={}, timeout=4).status_code == 403
            )
            assert (
                requests.post(
                    url + "/annotate",
                    headers={"Origin": "https://other.invalid", "X-SeekNote": "1"},
                    json={},
                    timeout=4,
                ).status_code
                == 403
            )
            assert post("/preferences", json={"theme": "dark"}).ok
            assert (
                requests.get(url + "/preferences", timeout=5).json()["theme"] == "dark"
            )
            resp = post("/ask", json={"question": "vision", "engine": "extract"})
            lines = [json.loads(line) for line in resp.iter_lines()]
            assert lines[-1]["result"]["sources"] == lines[0]["sources"]
            buf = io.BytesIO()
            Image.new("RGB", (20, 20)).save(buf, "PNG")
            assert (
                post("/upload?name=img.png", data=buf.getvalue()).json()["kind"]
                == "image"
            )
            assert (
                post("/upload?name=..%2Fimg.png", data=buf.getvalue()).status_code
                == 400
            )
            plan = post("/plan", json={"ids": [1], "topics": "CV"}).json()
            assert post("/apply", json={"token": plan["token"]}).json()["count"] == 1
            assert post("/apply", json={"token": plan["token"]}).status_code == 400
        finally:
            srv.shutdown()
            worker.join()
