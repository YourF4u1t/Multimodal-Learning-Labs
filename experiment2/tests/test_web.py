import threading
from contextlib import closing
from http.server import ThreadingHTTPServer

import requests
from PIL import Image
from test_library import Fake, pdf

from seeknote.library import Library
from seeknote.server import handler


def test_read_only_browser(tmp_path):
    home = tmp_path / ".lib"
    img = tmp_path / "pic.png"
    Image.new("RGB", (10, 20)).save(img)
    p = pdf(tmp_path / "article.pdf")
    with closing(Library(home, Fake())) as lib:
        lib.index(tmp_path, "paper")
        lib.index(tmp_path, "image")
        pid = lib.find(p)["id"]
        iid = lib.find(img)["id"]
    with ThreadingHTTPServer(("127.0.0.1", 0), handler(home, Fake())) as server:
        runner = threading.Thread(target=server.serve_forever, daemon=True)
        runner.start()
        url = f"http://127.0.0.1:{server.server_port}"
        try:
            assert requests.get(url + "/stats", timeout=5).json() == {
                "paper": 1,
                "image": 1,
            }
            assert (
                requests.get(url + "/search?kind=paper&q=vision", timeout=5).json()[0][
                    "id"
                ]
                == pid
            )
            assert requests.get(
                f"{url}/preview/{pid}?page=1", timeout=5
            ).content.startswith(b"\xff\xd8")
            assert requests.get(f"{url}/preview/{iid}", timeout=5).content.startswith(
                b"\xff\xd8"
            )
            assert (
                requests.get(f"{url}/preview/{pid}?page=0", timeout=5).status_code
                == 400
            )
            assert (
                requests.get(f"{url}/file/{iid}", timeout=5).content == img.read_bytes()
            )
            assert requests.get(url + "/file/other", timeout=5).status_code == 404
            assert (
                requests.get(
                    url + "/stats", headers={"Host": "other.invalid"}, timeout=5
                ).status_code
                == 403
            )
            p.unlink()
            assert requests.get(f"{url}/file/{pid}", timeout=5).status_code == 404
        finally:
            server.shutdown()
            runner.join()
