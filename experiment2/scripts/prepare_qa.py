"""Set up the optional, isolated local generator on Apple Silicon."""

import hashlib
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
import venv

import requests

ROOT = Path(__file__).resolve().parents[1]
REPO = "mlx-community/Qwen3-4B-Instruct-2507-4bit"
REV = "50d427756c6b1b2fe0c0a10f67fbda1fc8e82c1b"
FILES = {
    "added_tokens.json": "c0284b582e14987fbd3d5a2cb2bd139084371ed9acbae488829a1c900833c680",
    "chat_template.jinja": "40c21f34cf67d8c760ef72f8ad3ae5afad514299d4b06e91dd9a8d705af7b541",
    "config.json": "574349e5a343236546fda55e4744a76e181f534182d7dc60ff1bad7e7a502849",
    "generation_config.json": "835fffe355c9438e7a25be099b3fccaa98350b83451f9fd2d99512e74f1ade48",
    "merges.txt": "8831e4f1a044471340f7c0a83d7bd71306a5b867e95fd870f74d0c5308a904d5",
    "model.safetensors": "2a73c6c248601ab904e035548abd8e6abb65ea27dcb5f342fb0a8910eb44173f",
    "model.safetensors.index.json": "388d811b8b7c2608dd04cce1bcb04a8bf715d19b42790894e6d3427ff429a777",
    "special_tokens_map.json": "76862e765266b85aa9459767e33cbaf13970f327a0e88d1c65846c2ddd3a1ecd",
    "tokenizer.json": "aeb13307a71acd8fe81861d94ad54ab689df773318809eed3cbe794b4492dae4",
    "tokenizer_config.json": "4397cc477eb6d79715ccd2000accd6b3531928f30029665832fa1b255f24d2b9",
    "vocab.json": "ca10d7e9fb3ed18575dd1e277a2579c16d108e32f27439684afa0e10b1440910",
}


def valid(path, sha):
    if not path.is_file():
        return False
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest() == sha


def setup():
    if (
        sys.platform != "darwin"
        or platform.machine() != "arm64"
        or sys.version_info < (3, 11)
    ):
        sys.exit(
            "本地 MLX 方案需要 Apple Silicon 和 Python 3.11+，其他环境可使用原文摘录或云端问答。"
        )
    if os.getenv("SEEKNOTE_OFFLINE") == "1":
        sys.exit("请在联网环境准备生成模型。")
    models = (
        Path(os.getenv("SEEKNOTE_MODELS", ROOT / ".library/models"))
        .expanduser()
        .resolve()
    )
    dest = models / "qwen"
    dest.mkdir(parents=True, exist_ok=True)
    env = models.parent / "generator"
    python = env / "bin/python"
    if not python.is_file():
        venv.create(env, with_pip=True)
    subprocess.run([str(python), "-m", "pip", "install", "mlx-lm==0.32.2"], check=True)
    host = os.getenv("HF_ENDPOINT", "https://huggingface.co").rstrip("/")
    for name, sha in FILES.items():
        target = dest / name
        if valid(target, sha):
            continue
        print("下载", name, flush=True)
        with tempfile.NamedTemporaryFile(dir=dest, delete=False) as f:
            tmp = Path(f.name)
        try:
            with (
                requests.get(
                    f"{host}/{REPO}/resolve/{REV}/{name}",
                    timeout=(15, 180),
                    stream=True,
                ) as r,
                tmp.open("wb") as out,
            ):
                r.raise_for_status()
                for chunk in r.iter_content(1024 * 1024):
                    out.write(chunk)
            if not valid(tmp, sha):
                raise ValueError(f"{name} 校验失败")
            tmp.replace(target)
        finally:
            tmp.unlink(missing_ok=True)
    print("本地 Qwen3 已就绪。")


if __name__ == "__main__":
    setup()
