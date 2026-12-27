"""Derive a graph from local bibliography text and the vectors already indexed."""

import re
from collections import Counter
from itertools import combinations
from pathlib import Path

import numpy as np
import pymupdf

from .models import unit

# Short labels for the course papers. Other PDFs use their own title.
ALIASES = dict(
    pair.split(":")
    for pair in """
1312.5602:DQN 1312.6114:VAE 1406.2661:GAN 1506.02640:YOLO 1512.03385:ResNet
1703.06870:Mask_R-CNN 1706.03762:Transformer 1707.06347:PPO 1801.01290:SAC
1803.10122:World_Models 1810.04805:BERT 1908.10084:SBERT 2004.04906:DPR
2005.11401:RAG 2005.12872:DETR 2006.11239:DDPM 2010.11929:ViT 2103.00020:CLIP
2201.12086:BLIP 2303.15343:SigLIP 2304.08485:LLaVA 2307.15818:RT-2
2406.09246:OpenVLA 2501.12948:DeepSeek-R1 2505.09388:Qwen3
""".split()
)


def label(row):
    alias = ALIASES.get(re.sub(r"v\d+$", "", Path(row["path"]).stem))
    title = row["title"].split(":")[0]
    return (
        alias.replace("_", " ")
        if alias
        else title[:22] + ("…" if len(title) > 22 else "")
    )


def normalized(text):
    return re.sub(r"[\W_]+", "", text.casefold())


def bibliography(lib, fid):
    # Merge overlapping chunks for title matches across chunk/page boundaries.
    pages = {}
    for page, text in lib.db.execute(
        "SELECT page,snippet FROM parts WHERE fid=? ORDER BY page,rowid", (fid,)
    ):
        prev = pages.get(page, "")
        overlap = next(
            (
                i
                for i in range(min(110, len(prev), len(text)), 0, -1)
                if prev.endswith(text[:i])
            ),
            0,
        )
        pages[page] = prev + text[overlap:]
    found = False
    for page, text in pages.items():
        if not found:
            m = re.search(r"\b(?:References|Bibliography)\b|参考文献", text)
            if not m:
                continue
            text = text[m.end() :]
            found = True
        yield page, normalized(text)


def graph(lib):
    papers = lib.entries("paper")
    nodes, vectors, edges, tokens = [], [], [], []
    counts = Counter()
    for row in papers:
        fid = row["id"]
        rows = list(
            lib.db.execute(
                "SELECT snippet,vector FROM parts WHERE fid=? ORDER BY page,rowid LIMIT 10",
                (fid,),
            )
        )
        if not rows:
            continue
        vectors.append(
            np.mean([np.frombuffer(v, dtype="<f4") for _, v in rows], axis=0)
        )
        first = " ".join(r[0] for r in rows[:4])
        abstract = re.split(
            r"\babstract\b|摘要", first, maxsplit=1, flags=re.IGNORECASE
        )
        content = abstract[1][:1300] if len(abstract) == 2 else rows[0][0]
        words = re.findall(
            r"\b[a-z][a-z-]{3,}\b|[\u4e00-\u9fff]{2,6}",
            (row["title"] + " " + content).lower(),
        )
        terms = Counter(w for w in words if w not in STOP)
        terms.update({w: 2 for w in words if w in row["title"].lower() and w in terms})
        counts.update(terms.keys())
        tokens.append(terms)
        try:
            with pymupdf.open(row["path"]) as doc:
                author = (doc.metadata or {}).get("author", "") or ""
        except (RuntimeError, OSError, ValueError):
            author = ""
        nodes.append(
            {
                "id": fid,
                "title": row["title"],
                "label": label(row),
                "topic": row["topic"] or "未分类",
                "authors": [
                    x.strip()
                    for x in re.split(r";|\band\b|，|, |、", author)
                    if x.strip()
                ][:24],
            }
        )
    if not nodes:
        return {"nodes": [], "edges": []}
    for node, words in zip(nodes, tokens):
        node["keywords"] = sorted(
            words, key=lambda w: -(words[w] + 1) / (counts[w] + 1) ** 0.55
        )[:5]
    v = unit(vectors)
    matrix = v @ v.T
    np.fill_diagonal(matrix, -2)
    neighbors = [set(np.argsort(-r)[:2]) for r in matrix]
    for i, j in combinations(range(len(nodes)), 2):
        if (j in neighbors[i] or i in neighbors[j]) and matrix[i, j] > 0:
            edges.append(
                dict(
                    source=nodes[i]["id"],
                    target=nodes[j]["id"],
                    kind="similar",
                    score=round(float(matrix[i, j]), 4),
                )
            )
    for source in nodes:
        refs = list(bibliography(lib, source["id"]))
        for target in nodes:
            title = normalized(target["title"])
            if target["id"] == source["id"] or len(title) < 14:
                continue
            for i, (page, text) in enumerate(refs):
                window = text + (
                    refs[i + 1][1][: len(title)] if i + 1 < len(refs) else ""
                )
                if title in window and window.index(title) < len(text):
                    edges.append(
                        dict(
                            source=source["id"],
                            target=target["id"],
                            kind="cite",
                            page=page,
                        )
                    )
                    break
    return {"nodes": nodes, "edges": edges}


STOP = set(
    "abstract introduction that this have with from using used than these their which while over into between they other many more based each also such both when most show work only some training learning model models paper approach method been results data address state present propose task tasks without google university research first very large can networks performance standard need best single simple entirely existing times high following same achieve neural arxiv preprint author".split()
)
