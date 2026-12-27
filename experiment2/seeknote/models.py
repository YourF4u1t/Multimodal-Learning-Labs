"""Quantized, local CPU inference. Models are lazily loaded per operation."""

from __future__ import annotations

import hashlib
import os
import sys
import tempfile
from functools import cached_property
from pathlib import Path

import numpy as np
import requests
from PIL import Image, ImageOps

REPOS = {
    "e5": ("Xenova/multilingual-e5-small", "761b726dd34fb83930e26aab4e9ac3899aa1fa78"),
    "siglip": (
        "onnx-community/siglip2-base-patch16-224-ONNX",
        "dedd1e35000301332db9d8d769b3c0f9d5af72ad",
    ),
}
FILES = {
    "e5/tokenizer.json": "0b44a9d7b51c3c62626640cda0e2c2f70fdacdc25bbbd68038369d14ebdf4c39",
    "e5/model_quantized.onnx": "f80102d3f2a1229f387d3c81909990d8945513e347b0eab049f7de3c6f98c193",
    "siglip/tokenizer.json": "cb9140fae3ac5122c972d37adf83e1248471a38147ad76f8215c8872c6fd8322",
    "siglip/text_model_quantized.onnx": "3a0603d3a00c05a80a6ded4743c16aaac7b1e62cdcc7e362e7ce418659b96400",
    "siglip/vision_model_quantized.onnx": "5f2b401c1a4fc095702a5d45348e17ad46c4f87064085365b43c6e8eaa5c0070",
}


def digest(path):
    sha = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(2**20), b""):
            sha.update(block)
    return sha.hexdigest()


def ensure(root, name):
    path = root / name
    if path.is_file() and digest(path) == FILES[name]:
        return path
    if os.getenv("SEEKNOTE_OFFLINE") == "1":
        raise RuntimeError(f"离线模式下缺少可用模型 {name}，请先运行 prepare")
    family, filename = name.split("/")
    repo, revision = REPOS[family]
    host = os.getenv("HF_ENDPOINT", "https://huggingface.co").rstrip("/")
    subdir = "" if filename.endswith("json") else "onnx/"
    url = f"{host}/{repo}/resolve/{revision}/{subdir}{filename}"
    path.parent.mkdir(parents=True, exist_ok=True)
    print(f"下载 {name} …", file=sys.stderr)
    with tempfile.NamedTemporaryFile(
        dir=path.parent, suffix=".part", delete=False
    ) as tmp:
        temp = Path(tmp.name)
    try:
        with requests.get(url, stream=True, timeout=(12, 90)) as resp:
            resp.raise_for_status()
            with temp.open("wb") as f:
                for chunk in resp.iter_content(1024 * 256):
                    f.write(chunk)
        if digest(temp) != FILES[name]:
            raise RuntimeError(f"校验未通过，请重新下载 {name}")
        temp.replace(path)
    except requests.RequestException as exc:
        raise RuntimeError(
            f"下载 {name} 失败，请检查网络或 HF_ENDPOINT 后重试 prepare"
        ) from exc
    finally:
        temp.unlink(missing_ok=True)
    return path


def unit(rows):
    rows = np.asarray(rows, dtype=np.float32)
    return rows / np.maximum(np.linalg.norm(rows, axis=-1, keepdims=True), 1e-10)


def session(path):
    import onnxruntime as ort

    opts = ort.SessionOptions()
    opts.intra_op_num_threads = min(4, os.cpu_count() or 1)
    opts.add_session_config_entry("session.intra_op.allow_spinning", "0")
    return ort.InferenceSession(str(path), opts, providers=["CPUExecutionProvider"])


class Models:
    def __init__(self, root):
        self.root = Path(root)

    @cached_property
    def e5(self):
        from tokenizers import Tokenizer

        tokenizer = Tokenizer.from_file(str(ensure(self.root, "e5/tokenizer.json")))
        tokenizer.enable_truncation(max_length=512)
        tokenizer.enable_padding(pad_id=1, pad_token="<pad>")
        return tokenizer, session(ensure(self.root, "e5/model_quantized.onnx"))

    def text(self, strings, role="query"):
        tokenizer, model = self.e5
        vectors = []
        for start in range(0, len(strings), 8):
            tokens = tokenizer.encode_batch(
                [f"{role}: {s}" for s in strings[start : start + 8]]
            )
            ids = np.array([t.ids for t in tokens], dtype=np.int64)
            mask = np.array([t.attention_mask for t in tokens], dtype=np.int64)
            inputs = {
                "input_ids": ids,
                "attention_mask": mask,
                "token_type_ids": np.zeros_like(ids),
            }
            hidden = model.run(
                None, {x.name: inputs[x.name] for x in model.get_inputs()}
            )[0]
            # Normalize the sum; for a positive count this equals normalized mean pooling.
            vectors.append(
                unit((hidden * mask[:, :, None].astype(np.float32)).sum(axis=1))
            )
        return np.concatenate(vectors)

    @cached_property
    def vision(self):
        return session(ensure(self.root, "siglip/vision_model_quantized.onnx"))

    def image(self, path):
        with Image.open(path) as im:
            rgb = (
                ImageOps.exif_transpose(im)
                .convert("RGB")
                .resize((224, 224), Image.Resampling.BILINEAR)
            )
            pixels = np.asarray(rgb, dtype=np.float32) / 127.5 - 1
        batch = pixels.transpose(2, 0, 1)[None]
        return unit(self.vision.run(["pooler_output"], {"pixel_values": batch})[0])[0]

    @cached_property
    def vision_text(self):
        from tokenizers import Tokenizer

        tok = Tokenizer.from_file(str(ensure(self.root, "siglip/tokenizer.json")))
        tok.enable_truncation(max_length=64)
        tok.enable_padding(length=64, pad_id=0, pad_token="<pad>")
        return tok, session(ensure(self.root, "siglip/text_model_quantized.onnx"))

    def image_query(self, query):
        tokenizer, model = self.vision_text
        ids = np.array([tokenizer.encode(query.lower()).ids], dtype=np.int64)
        return unit(model.run(["pooler_output"], {"input_ids": ids})[0])[0]
