"""A small lexical tie-breaker for technical names and bilingual terminology."""

import re

TERMS = {
    "架构": "architecture",
    "结构": "architecture",
    "自注意力": "self-attention",
    "翻译": "translation",
    "预训练": "pre-training",
    "目标检测": "object detection",
    "图像分割": "segmentation",
    "残差": "residual",
    "梯度": "gradient",
    "扩散": "diffusion",
    "图像生成": "image generation",
    "强化学习": "reinforcement learning",
    "检索": "retrieval",
    "问答": "question answering",
    "策略": "policy",
    "机器人": "robot",
    "视觉": "vision",
    "图像": "image",
    "文本": "text",
    "对比学习": "contrastive",
    "游戏": "game",
    "句子": "sentence",
    "编码器": "encoder",
    "解码器": "decoder",
}
STOP = {
    "the",
    "a",
    "an",
    "what",
    "this",
    "that",
    "how",
    "why",
    "are",
    "is",
    "in",
    "do",
    "does",
    "can",
    "using",
    "for",
    "and",
    "with",
    "from",
    "paper",
    "about",
    "which",
}


def terms_of(query):
    lower = query.casefold()
    terms = set(re.findall(r"[a-z][a-z0-9-]+", lower)) - STOP
    return terms | {en for zh, en in TERMS.items() if zh in lower}


def adjust(terms, title, text):
    contents = text.casefold()
    heading = title.casefold()
    boost = sum(
        0.018 * min(2, contents.count(t)) + 0.014 * (t in heading) for t in terms
    )
    refs = len(re.findall(r"\[\d+\]|\b(?:19|20)\d{2}\b", text))
    penalty = 0.04 if (refs >= 8 or re.search(r"\bReferences\s+\[?1\b", text)) else 0
    if len(text) < 100:
        penalty += 0.025
    # A compact phrase near a section heading is often more informative than mentions spread across a page.
    if len(terms) > 1 and all(t in contents[:120] for t in terms):
        boost += 0.018 * len(terms)
    if re.search(r"(?:\bReferences\s|\bet al\. (?:19|20)\d{2})", text) and refs >= 3:
        penalty = max(penalty, 0.035)
    return boost / max(1, len(terms)) - penalty
