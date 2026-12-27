"""Constrained topic selection and non-overwriting moves."""

from __future__ import annotations

import errno
import os
import re
import shutil
import sys
from functools import cached_property
from pathlib import Path

import pymupdf

from . import cloud
from .library import Paper, files_in, stamp

# Expand short labels at inference time. Unrecognized topics work as free text.
SUBJECTS = [
    (
        ("cv", "计算机视觉", "computer vision", "视觉"),
        "Computer vision. Visual recognition, image classification, object detection, segmentation, vision transformers and visual features.",
    ),
    (
        ("nlp", "自然语言处理", "natural language processing", "大语言模型", "llm"),
        "Natural language processing. Text, language understanding, language models, machine translation, sequence transduction, sentence embeddings and question answering.",
    ),
    (
        ("rl", "强化学习", "reinforcement learning"),
        "Reinforcement learning. Control, Markov decision processes, reward, policies, policy gradients, value functions and games.",
    ),
    (
        ("多模态", "multimodal", "多模态学习", "vlm"),
        "Multimodal vision and language. Joint learning of images and text, vision-language alignment, image captioning, visual instruction tuning.",
    ),
    (
        ("生成模型", "generative", "generative ai", "生成式模型", "generative models"),
        "Generative models. Image synthesis, generative adversarial networks, variational autoencoders, diffusion models, generative flow matching.",
    ),
    (
        ("robotics", "具身智能", "机器人", "embodied ai", "embodied"),
        "Robotics and embodied artificial intelligence. Robot manipulation, robotic control, vision language action and robot learning.",
    ),
]


def parse_topics(value):
    topics = [s.strip() for s in re.split(r"[,，]", value)]
    for name in topics:
        if (
            not name
            or name.startswith(".")
            or name.endswith(".")
            or re.search(r'[<>:"/\\|?*\x00-\x1f]', name)
            or len(name.encode()) > 150
            or re.fullmatch(
                r"(con|prn|aux|nul|com\d|lpt\d)(\..*)?", name, re.IGNORECASE
            )
        ):
            raise ValueError(f"无效主题目录：{name!r}")
    if len({t.casefold() for t in topics}) != len(topics):
        raise ValueError("主题不能重复")
    return topics


def description(topic):
    return next((v for keys, v in SUBJECTS if topic.casefold() in keys), topic)


class Classifier:
    def __init__(self, models, topics, mode):
        self.models, self.topics, self.mode = models, topics, mode

    @cached_property
    def labels(self):
        return self.models.text([description(t) for t in self.topics])

    def choose(self, paper):
        if self.mode != "local":
            try:
                return cloud.classify(paper.summary(), self.topics), "Qwen3.5-4B"
            except cloud.APIError as exc:
                if self.mode == "siliconflow":
                    raise
                print(f"{exc}，本批次改用本地 E5。", file=sys.stderr)
                self.mode = "local"
        title, abstract = self.models.text([paper.title, paper.summary()])
        scores = self.labels @ (0.3 * title + 0.7 * abstract)
        # Reward literal matches of a subject phrase without requiring any particular taxonomy.
        synopsis = paper.summary().casefold()
        for i, topic in enumerate(self.topics):
            phrases = re.split(r"[.,] | and ", description(topic).casefold().strip("."))
            if any(len(p) > 2 and p in synopsis for p in phrases):
                scores[i] += 0.035
        return self.topics[int(scores.argmax())], "E5"


def next_path(src, folder, reserved):
    dst = folder / src.name
    if dst == src:
        return src
    n = 1
    while os.path.lexists(dst) or dst in reserved:
        dst = folder / f"{src.stem} ({n}){src.suffix}"
        n += 1
    return dst


def move_exclusive(src, dst):
    """Never replace an existing file, even after a race with a second process."""
    try:
        os.link(src, dst)
    except OSError as exc:
        if exc.errno not in (errno.EXDEV, errno.EPERM, errno.ENOTSUP):
            raise
        with src.open("rb") as source, dst.open("xb") as target:
            try:
                shutil.copyfileobj(source, target)
                target.flush()
                os.fsync(target.fileno())
            except BaseException:
                target.close()
                dst.unlink(missing_ok=True)
                raise
    try:
        src.unlink()
    except OSError:
        dst.unlink()
        raise


def organize(
    lib, source, topics, *, single=False, output=None, mode="local", dry=False
):
    raw = Path(source).expanduser()
    if raw.is_symlink():
        raise ValueError("请指定实际文件或目录")
    src = raw.resolve(strict=True)
    if single:
        if not src.is_file() or src.suffix.lower() != ".pdf":
            raise ValueError("请指定 PDF 文件")
        paths = [src]
    else:
        paths = files_in(src, "paper")
    base = (
        Path(output).expanduser().resolve()
        if output
        else (src.parent if single else src)
    )
    if base.exists() and not base.is_dir():
        raise ValueError("输出路径必须是目录")
    names = parse_topics(topics)
    if single and not output and base.name in names:
        base = base.parent
    chooser = Classifier(lib.models, names, mode)
    result = {"dry_run": dry, "items": [], "errors": []}
    reserved = set()
    for path in paths:
        try:
            before = stamp(path)
            paper = Paper.read(path)
            label, engine = chooser.choose(paper)
            folder = base / label
            if folder.is_symlink() or folder.resolve().parent != base:
                raise ValueError("拒绝将文件移入链接目录")
            dst = next_path(path, folder, reserved)
            reserved.add(dst)
            if not dry:
                if stamp(path) != before:
                    raise ValueError("分类期间文件已变化")
                lib.index_one(path, "paper", paper=paper)
                if dst != path:
                    folder.mkdir(parents=True, exist_ok=True)
                    if stamp(path) != before or folder.is_symlink():
                        raise ValueError("移动前路径或文件已变化")
                    move_exclusive(path, dst)
                    try:
                        with lib.db:
                            lib.db.execute(
                                "DELETE FROM files WHERE path=?", (str(dst),)
                            )
                            lib.db.execute(
                                "UPDATE files SET path=?, topic=?, size=?, mtime=? WHERE path=?",
                                (str(dst), label, *stamp(dst), str(path)),
                            )
                            lib.db.execute(
                                "INSERT INTO moves(old,new,topic,engine) VALUES(?,?,?,?)",
                                (str(path), str(dst), label, engine),
                            )
                    except BaseException:
                        move_exclusive(dst, path)
                        raise
                else:
                    with lib.db:
                        lib.db.execute(
                            "UPDATE files SET topic=? WHERE path=?", (label, str(path))
                        )
            result["items"].append(
                {
                    "from": str(path),
                    "to": str(dst),
                    "title": paper.title,
                    "topic": label,
                    "engine": engine,
                    "changed": dst != path,
                }
            )
        except (
            OSError,
            ValueError,
            pymupdf.FileDataError,
            pymupdf.EmptyFileError,
        ) as exc:
            result["errors"].append({"path": str(path), "error": str(exc)})
    return result
