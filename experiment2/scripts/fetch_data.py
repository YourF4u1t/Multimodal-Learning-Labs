"""Download selected arXiv papers and COCO128 sample images."""

import argparse
import hashlib
import json
import shutil
import sys
import time
import zipfile
from pathlib import Path

import requests

COCO = "https://github.com/ultralytics/assets/releases/download/v0.0.0/coco128.zip"
COCO_SHA = "61e5e3028863d8ffc3b81d6a514603954889f0edd5e4b44c4ce60b2da99aeb8e"
PAPERS = json.loads(Path(__file__).with_name("papers.json").read_text(encoding="utf-8"))
SAMPLE = [0, 10, 11, 13, 31, 40]
DEMO = [
    0,
    1,
    2,
    3,
    4,
    10,
    11,
    13,
    14,
    15,
    17,
    18,
    20,
    21,
    24,
    25,
    30,
    31,
    32,
    40,
    41,
    42,
    43,
    44,
    45,
]


def fetch(url, path):
    path.parent.mkdir(exist_ok=True, parents=True)
    partial = path.with_suffix(path.suffix + ".part")
    offset = partial.stat().st_size if partial.exists() else 0
    headers = {"Range": f"bytes={offset}-"} if offset else {}
    with requests.get(url, stream=True, headers=headers, timeout=(12, 80)) as response:
        response.raise_for_status()
        with partial.open("ab" if response.status_code == 206 else "wb") as f:
            for block in response.iter_content(1024 * 128):
                f.write(block)
    if path.suffix == ".pdf":
        with partial.open("rb") as f:
            valid = f.read(5) == b"%PDF-"
        if not valid:
            partial.unlink(missing_ok=True)
            raise ValueError("未获取 PDF")
    elif hashlib.sha256(partial.read_bytes()).hexdigest() != COCO_SHA:
        partial.unlink()
        raise ValueError("COCO128 校验失败")
    partial.replace(path)


def pictures(root):
    archive = root / "coco128.zip"
    if not archive.exists():
        fetch(COCO, archive)
    if hashlib.sha256(archive.read_bytes()).hexdigest() != COCO_SHA:
        raise ValueError("已存在的 coco128.zip 与预期文件不符")
    folder = root / "images"
    folder.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive) as z:
        names = [
            n
            for n in z.namelist()
            if n.startswith("coco128/images/train2017/") and n.endswith(".jpg")
        ]
        if len(names) != 128:
            raise ValueError("压缩包内的图像数量不符")
        for n in names:
            target = folder / Path(n).name
            if not target.exists():
                with z.open(n) as source, target.open("xb") as dest:
                    shutil.copyfileobj(source, dest)
    print(f"COCO128 的 128 张原图位于 {folder}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--papers", choices=["sample", "demo", "all", "none"], default="sample"
    )
    parser.add_argument("--no-images", action="store_true")
    parser.add_argument("--dest", default="data", type=Path)
    args = parser.parse_args()
    errors = []
    if not args.no_images:
        try:
            pictures(args.dest)
        except (
            requests.RequestException,
            OSError,
            ValueError,
            zipfile.BadZipFile,
        ) as exc:
            errors.append(f"COCO128  {exc}")
    indices = {"none": [], "sample": SAMPLE, "demo": DEMO, "all": range(len(PAPERS))}[
        args.papers
    ]
    for i in indices:
        title, url = PAPERS[i]
        path = args.dest / "papers" / (url.split("/")[-1] + ".pdf")
        if path.parent.exists() and any(path.parent.rglob(path.name)):
            continue
        try:
            print(f"下载 {title}", flush=True)
            fetch(url, path)
        except (requests.RequestException, OSError, ValueError) as exc:
            errors.append(f"{title}  {exc}")
        time.sleep(3.1)
    if errors:
        sys.exit("部分下载失败，可重试同一命令。\n" + "\n".join(errors))


if __name__ == "__main__":
    main()
