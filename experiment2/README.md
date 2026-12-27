# 知寻 SeekNote

用中文查找英文论文的具体页码，按主题整理 PDF，用自然语言搜索图片。工作台把跨论文问答的每条引用链接到原文，还可以从论文节点追踪引用和相似工作。

[实验报告](report.pdf) · [运行截图](docs/) · [命令行入口](main.py) · [返回首页](../README.md)

## 准备环境和示例库

以下命令从 `experiment2/` 目录执行。若已按[仓库首页](../README.md)完成建库，可以直接运行 `python main.py serve --open`。首页示例下载的数据在仓库根目录下的 `data/`，从本目录访问时使用 `../data/`。

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python main.py prepare
python scripts/fetch_data.py --papers demo
python main.py index_papers data/papers
python main.py index_images data/images
python main.py status
python main.py serve --open
```

在浏览器访问 `http://127.0.0.1:8765`。可用 `--port` 更改端口，用 Ctrl+C 停止服务。运行基础功能建议使用 64 位 Python 3.12 和至少 8 GB 内存。

### 数据来源

下载脚本按 [arXiv 清单](scripts/papers.json) 保存 PDF，从 [COCO128](https://docs.ultralytics.com/datasets/detect/coco128/) 提取 128 张原图。图片检索只读取图像内容。`--dest` 可更改目标目录，`--no-images` 可跳过图片下载。

| 下载命令 | 论文 | 图片 |
| --- | ---: | ---: |
| `python scripts/fetch_data.py` | 快速体验 6 篇 | 128 张 |
| `python scripts/fetch_data.py --papers demo` | 报告所用 25 篇 | 128 张 |
| `python scripts/fetch_data.py --papers all` | 全部 50 篇 | 128 张 |
| `python scripts/fetch_data.py --papers none` | 跳过 | 128 张 |

## 论文与图片检索

```bash
python main.py search_paper "Transformer 的核心架构是什么？" -k 3
python main.py search_paper "深层网络中的残差连接" --json
python main.py search_image "草地上的斑马" --files-only -k 2
```

论文按页提取正文，每段约 1,050 个字符，相邻段保留约 10% 重叠。[multilingual-E5-small](https://huggingface.co/Xenova/multilingual-e5-small) 分别编码问题和正文，按向量相似度与术语匹配排序。每篇论文保留一个最高分片段，页码从 PDF 第 1 页开始。点击结果可打开阅读器，在当前页搜索和高亮术语。

| 中文查询 | 首条命中 | 页码 |
| --- | --- | ---: |
| Transformer 的核心架构是什么？ | Attention Is All You Need | 3 |
| 深层网络中的残差连接 | Deep Residual Learning for Image Recognition | 2 |
| 强化学习玩游戏 | Playing Atari with Deep Reinforcement Learning | 1 |
| 目标检测中的实时算法 YOLO | You Only Look Once: Unified, Real-Time Object Detection | 1 |

![Transformer 结构图与匹配的正文片段](docs/papers.png)

图像由 Pillow 校正方向并缩放到 224 × 224 像素。[SigLIP 2 Base](https://huggingface.co/onnx-community/siglip2-base-patch16-224-ONNX) 将图片与描述编码为向量，按余弦相似度排序。查询“草地上的斑马”时，前两张均是斑马。把主体改为“大象”后，原先排第三的象群照片升至第一。

![用中文描述检索 COCO128 图片](docs/images.png)

`index_papers` 递归扫描带文字层的 PDF。`index_images` 支持 JPEG、PNG、WebP、BMP 和 TIFF。再次导入时按路径、文件大小和修改时间跳过未变化的文件，加 `--force` 可以重建索引。外部移动文件后，请重新索引新目录。

## 分类与归档

先预览，再在示例库中执行移动。`add_paper` 处理单篇，`organize_papers` 递归整理整个目录。`--topics` 接受逗号分隔的自定义主题，`--output` 可以指定归档根目录。

```bash
python main.py add_paper data/papers/1706.03762.pdf --topics "CV,NLP,RL" --dry-run
python main.py add_paper data/papers/1706.03762.pdf --topics "CV,NLP,RL"
python main.py organize_papers data/papers --topics "CV,NLP,RL,Multimodal,Generative AI,Robotics" --dry-run
python main.py organize_papers data/papers --topics "CV,NLP,RL,Multimodal,Generative AI,Robotics"
```

本地分类器按 3 比 7 组合标题向量和标题加摘要的向量，与候选主题逐一匹配。归档时自动避开同名文件，移动完成后更新索引。在网页选择“智能整理”，可逐条核对路径再确认。命令行索引的文件在原位置移动，网页上传的文件在资料库内移动副本。

| 方向 | CV | NLP | RL | Multimodal | Generative AI | Robotics |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 归档篇数 | 5 | 6 | 5 | 4 | 3 | 2 |

演示库中单篇归档移动 1 份 PDF，批量归档移动其余 24 份。复查 25 份文件的内容均与原件一致，再次执行移动 0 份。

![归档历史中的主题、原路径与目标路径](docs/history.png)

## 多文献问答与知识图谱

```bash
python main.py ask "CLIP 和 BLIP 的训练目标有什么区别？" --engine extract
python main.py graph > graph.json
```

在论文库勾选 1 至 6 篇后点“一起问”，或在命令行中给 `ask` 加 `--ids` 和以空格分隔的论文编号。编号来自 `graph.json` 的 `nodes`。不指定范围时检索整个论文库。系统从候选论文轮流选取至多 6 段证据，点击回答中的编号可以直接打开原文页。

在 Apple Silicon 上可额外准备 [Qwen3-4B-Instruct-2507 4bit](https://huggingface.co/mlx-community/Qwen3-4B-Instruct-2507-4bit)。安装脚本为 MLX-LM 创建独立环境并校验模型文件，建议额外预留 4 GB 磁盘空间。`auto` 模式优先使用本地 Qwen3，未安装时显示原文摘录。

```bash
python scripts/prepare_qa.py
python main.py ask "CLIP 和 BLIP 的训练目标有什么区别？" --engine local
```

![对比 CLIP 与 BLIP，右栏列出回答中的证据页](docs/chat.png)

在“知识图谱”中选中节点可查看两类关系。实线箭头从引用方指向被引论文，页码链接到参考文献中的标题。虚线连接语义近邻，按每篇论文前 10 个片段的平均向量选取两个正相似度近邻后去重。演示库共 25 个节点、42 条引用边和 35 条相似边。

![从 Transformer 节点查看参考文献、被引论文与相似论文](docs/graph.png)

## 本地配置

模型下载使用固定版本和 SHA-256 校验。ONNX Runtime 在 CPU 上执行检索推理。SQLite 保存文件路径、正文、向量、标签、收藏、问答和归档历史。网页服务只监听本机地址。

| 配置项 | 用途 |
| --- | --- |
| `SEEKNOTE_HOME` 或 `--home` | 索引和网页上传目录，默认 `.library/` |
| `SEEKNOTE_MODELS` 或 `--models` | 模型缓存，默认 `.library/models/` |
| `SEEKNOTE_OFFLINE=1` | 使用已缓存的模型，关闭检索模型下载和云端推理 |
| `HF_ENDPOINT` | 自定义模型下载地址 |

全局参数放在子命令之前，例如 `python main.py --home .library/demo status`。显式启用云端功能时，服务从环境变量 `SILICONFLOW_API_KEY` 读取密钥。`ask --engine siliconflow` 发送问题、最近两轮上下文和候选片段。`--classifier siliconflow` 或 `--classifier auto` 发送标题、摘要或开头节选和主题。`search_paper --rerank` 发送查询和候选标题、片段。默认设置在本地完成推理。

## 源码与测试

[模型加载](seeknote/models.py) · [索引与检索](seeknote/library.py) · [排序](seeknote/ranking.py) · [分类归档](seeknote/organize.py) · [问答](seeknote/qa.py) · [图谱](seeknote/graph.py) · [网页服务](seeknote/server.py) · [前端](seeknote/web/)

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

[测试用例](tests/) 使用临时目录和测试向量，可离线运行，覆盖重复导入、页码定位、文件重名、回滚、问答引用、图谱和网页操作。
