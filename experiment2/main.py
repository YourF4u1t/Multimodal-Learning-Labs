"""知寻 SeekNote — 论文与图像管理的统一命令行入口。"""

from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

from seeknote import cloud
from seeknote.library import Library
from seeknote.models import FILES, Models, ensure
from seeknote.organize import organize

ROOT = Path(__file__).resolve().parent
HOME = ROOT / ".library"


def parser():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--home",
        type=Path,
        default=os.getenv("SEEKNOTE_HOME", str(HOME)),
        help="索引目录",
    )
    p.add_argument(
        "--models",
        type=Path,
        default=os.getenv("SEEKNOTE_MODELS", str(HOME / "models")),
        help="模型缓存目录",
    )
    sub = p.add_subparsers(dest="command", required=True)
    for cmd, description in [
        ("index_papers", "递归导入 PDF"),
        ("index_images", "递归导入图片"),
    ]:
        arg = sub.add_parser(cmd, help=description)
        arg.add_argument("directory")
        arg.add_argument("--force", action="store_true", help="重新生成所有向量")
        arg.add_argument("--json", action="store_true")
    for cmd, description in [
        ("search_paper", "论文语义检索"),
        ("search_image", "以文搜图"),
    ]:
        arg = sub.add_parser(cmd, help=description)
        arg.add_argument("query")
        arg.add_argument("-k", "--top-k", type=int, default=5)
        fmt = arg.add_mutually_exclusive_group()
        fmt.add_argument("--files-only", action="store_true", help="仅列出路径")
        fmt.add_argument("--json", action="store_true")
        if cmd == "search_paper":
            arg.add_argument(
                "--rerank", action="store_true", help="将问题和候选片段发给硅基流动重排"
            )
    for cmd, description in [
        ("add_paper", "归档一篇 PDF"),
        ("organize_papers", "递归批量归档 PDF"),
    ]:
        arg = sub.add_parser(cmd, help=description)
        arg.add_argument("source")
        arg.add_argument("--topics", required=True, help="用逗号分隔，如 CV,NLP,RL")
        arg.add_argument("--output", help="归档根目录，默认在原目录内整理")
        arg.add_argument(
            "--dry-run", action="store_true", help="只预览，不移动或写入索引"
        )
        arg.add_argument(
            "--classifier",
            choices=["local", "auto", "siliconflow"],
            default="local",
            help="auto 和 siliconflow 会发送标题、摘要与主题给硅基流动",
        )
        arg.add_argument("--json", action="store_true")
    sub.add_parser("prepare", help="预下载并校验所有本地模型")
    sub.add_parser("status", help="列出有效文件数量及索引目录")
    sub.add_parser("check_api", help="用示例文本测试硅基流动分类与精排")
    qa = sub.add_parser("ask", help="对多篇论文提问，附带原文页码")
    qa.add_argument("question")
    qa.add_argument(
        "--ids", type=int, nargs="+", default=[], help="指定论文 ID，最多六篇"
    )
    qa.add_argument(
        "--engine", choices=("auto", "local", "extract", "siliconflow"), default="auto"
    )
    qa.add_argument("--json", action="store_true")
    sub.add_parser("graph", help="导出论文节点、相似关系与文献引用 JSON")
    ui = sub.add_parser("serve", help="启动本机知识库工作台")
    ui.add_argument("--port", type=int, default=8765)
    ui.add_argument("--open", action="store_true", help="自动打开浏览器")
    return p


def show_search(args, hits):
    if args.json:
        print(json.dumps(hits, ensure_ascii=False, indent=2))
    elif args.files_only:
        for item in hits:
            print(item["path"])
    elif not hits:
        print("当前没有可用索引，请先导入文件或重新索引已修改的文件。")
    else:
        for i, item in enumerate(hits, 1):
            page = f"  PDF 第 {item['page']} 页" if item["page"] else ""
            metric = (
                ("重排", item["rerank_score"])
                if "rerank_score" in item
                else ("排序", item["rank"])
            )
            print(f"{i:02d}  {item['title']}  ·  {metric[0]}分 {metric[1]:.4f}{page}")
            print(f"    {item['path']}")
            if item["snippet"]:
                print(
                    "    "
                    + item["snippet"][:320]
                    + ("…" if len(item["snippet"]) > 320 else "")
                )


def report(args, data):
    if args.json:
        print(json.dumps(data, ensure_ascii=False, indent=2))
    elif "indexed" in data:
        print(
            f"新建或更新 {data['indexed']}，未变化 {data['unchanged']}，失败 {len(data['errors'])}"
        )
    else:
        for item in data["items"]:
            status = (
                ("预览" if data["dry_run"] else "已移动") if item["changed"] else "原位"
            )
            print(f"[{status} · {item['engine']}] {item['title']}\n    → {item['to']}")
        changed = sum(i["changed"] for i in data["items"])
        print(
            f"共 {len(data['items'])} 篇，{'计划' if data['dry_run'] else '完成'}移动 {changed} 篇，失败 {len(data['errors'])}"
        )
    if not args.json:
        for err in data["errors"]:
            print(f"跳过 {err['path']}，{err['error']}", file=sys.stderr)
    return int(bool(data["errors"]))


def main(argv=None):
    args = parser().parse_args(argv)
    command = args.command
    models = Models(args.models.expanduser().resolve())
    if command == "prepare":
        for name in FILES:
            print("✓", ensure(models.root, name))
        return 0
    if command == "check_api":
        failed = False
        for name, probe in [
            (cloud.CHAT, lambda: cloud.classify("Object detection", ["CV", "NLP"])),
            (
                cloud.RANK,
                lambda: cloud.rerank(
                    "vision", [{"title": "Image", "snippet": "Detection"}]
                ),
            ),
        ]:
            try:
                probe()
                print(name, "可用")
            except cloud.APIError as ex:
                print(name, ex, file=sys.stderr)
                failed = True
        return int(failed)
    home = args.home.expanduser().resolve()
    if command == "serve":
        from seeknote.server import serve

        serve(home, models, args.port, args.open)
        return 0
    with closing(Library(home, models)) as lib:
        if command == "ask":
            from seeknote.qa import ask

            result = ask(lib, args.question, args.ids, engine=args.engine)
            if args.json:
                print(json.dumps(result, ensure_ascii=False, indent=2))
            else:
                if result.get("warning"):
                    print(result["warning"], file=sys.stderr)
                print(f"【{result['engine']}】", result["answer"])
                for r in result["sources"]:
                    print(f"[{r['number']}] {r['title']} · 第 {r['page']} 页")
            return 0
        if command == "graph":
            from seeknote.graph import graph

            print(json.dumps(graph(lib), ensure_ascii=False, indent=2))
            return 0
        if command.startswith("index_"):
            kind = "paper" if command == "index_papers" else "image"
            progress = None if args.json else lambda s: print(s, file=sys.stderr)
            return report(args, lib.index(args.directory, kind, args.force, progress))
        if command.startswith("search_"):
            reranker = cloud.rerank if getattr(args, "rerank", False) else None
            show_search(args, lib.search(command[7:], args.query, args.top_k, reranker))
        elif command in ("add_paper", "organize_papers"):
            return report(
                args,
                organize(
                    lib,
                    args.source,
                    args.topics,
                    single=command == "add_paper",
                    output=args.output,
                    dry=args.dry_run,
                    mode=args.classifier,
                ),
            )
        elif command == "status":
            counts = lib.stats()
            print(
                f"论文 {counts['paper']} 篇  ·  图片 {counts['image']} 张\n索引目录  {home}"
            )
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
    except (ValueError, RuntimeError, OSError, sqlite3.Error) as e:
        sys.exit(f"错误：{e}")
