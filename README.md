# 多模态机器学习实验

实验一用 SigLIP 2 比较 441 张图片与 97 个类别的匹配分数，筛查错误标注。实验二将图文匹配用于以文搜图，再结合跨语言检索，让用户用中文查找英文论文、比较研究方法并回到原文核对引用。

| 实验 | 实现与结果 | 报告 |
| --- | --- | --- |
| [实验一 · 图像错标检测](#实验一-图像错标检测) | [Notebook](experiment1/siglip_noisy_label_detection.ipynb) · [预测结果](experiment1/results/siglip_noisy_labels.csv) · [运行说明](experiment1/README.md) | [查看&nbsp;PDF](experiment1/report.pdf) |
| [实验二 · 知寻 SeekNote](#实验二-知寻-seeknote) | [源码](experiment2/seeknote/) · [操作指南](experiment2/README.md) · [运行截图](experiment2/docs/) | [查看&nbsp;PDF](experiment2/report.pdf) |

[环境配置与复现](#复现实验) · [命令行接口](#命令行接口) · [自动化测试](#自动化测试)

## 实验一 图像错标检测

### 错标评分与筛选

[SigLIP 2 Base](https://huggingface.co/google/siglip2-base-patch16-384) 使用 384 × 384 的图像输入。将 97 个类别分别填入英文模板 `This is a photo of {label}.`，编码后与图像向量计算匹配分数，得到一个 441 × 97 的矩阵。

设 $z(x,c)$ 为图片 $x$ 与类别 $c$ 的匹配分数，$y$ 为原标注。对每张图片，用最佳替代类别的得分减去原标注的得分。

$$
d(x,y)=\max_{c\ne y}z(x,c)-z(x,y)
$$

分差越大，模型越倾向于替代类别。441 张图片中有 **73 张**分差为正。按题设给定的错标数量，取分差最高的 **50 张**。

![441 张图片的原标注得分、最佳替代类别得分及第 40 至 60 名的分差曲线](docs/label-margins.svg)

**图 1　图文匹配分数与筛选边界。** 左图每个点代表一张图片，虚线上方表示替代类别得分更高。右图放大第 40 至 60 名。第 50 名的分差为 7.812，第 51 名降至 3.926，两者相差 3.886，是全部 440 对相邻排名中最大的一次下降。

<details>
<summary>在 Notebook 中计算相邻排名的分差变化</summary>

运行完“错标排序与结果导出”后，在新单元格中执行以下代码。`order` 是按分差降序排列的全部图片下标。

```python
ranked = noise_scores[order]
drops = ranked[:-1] - ranked[1:]
k = int(drops.argmax()) + 1
print(k, ranked[k - 1].round(3), ranked[k].round(3), drops[k - 1].round(3))
# 50 7.812 3.926 3.886
```

</details>

### 模型输出

[预测结果 CSV](experiment1/results/siglip_noisy_labels.csv) 按可疑度降序列出 50 张图片。`annotation_cls` 是数据集中的原标注，`predicted_label` 是模型在其余 96 个类别中选出的最高分项。

| 排名 | 文件名 | 原标注 | 模型预测 | 分差 |
| ---: | --- | --- | --- | ---: |
| 1 | `n02490219_6536.JPEG` | 步甲 | 狨猴 | 23.601 |
| 8 | `n01843383_6585.JPEG` | 雷鸟 | 巨嘴鸟 | 20.896 |
| 50 | `n03444034_5021.JPEG` | 黄貂鱼 | 卡丁车 | 7.812 |

## 实验二 知寻 SeekNote

知寻把论文检索、以文搜图、主题归档和多文献问答放在一个本地工作台中。演示库从[论文清单](experiment2/scripts/papers.json)中选取 25 篇 arXiv 论文，并收录 [COCO128](https://docs.ultralytics.com/datasets/detect/coco128/) 的 128 张图片。输入中文问题即可打开英文论文的命中页，再沿引用关系继续阅读。

![知寻工作台首页，展示检索入口、最近添加的论文和六个研究方向](experiment2/docs/home.png)

**图 2　知寻工作台首页。** 顶部搜索框可切换论文检索、图片检索和智能问答。点击下方的研究方向，可查看该方向的论文列表。

### 索引与检索

![PDF 与图片的双路编码、SQLite 索引和查询流程](docs/retrieval.svg)

**图 3　知寻的索引与检索流程。** 论文与图片共用 SQLite 存储，查询分别在对应的向量空间内完成。ONNX Runtime 在 CPU 上运行两套量化编码器。

- **论文检索**　PyMuPDF 按页提取 546 页正文，切成 2,212 个片段。[multilingual-E5-small](https://huggingface.co/Xenova/multilingual-e5-small) 编码问题和片段，结合中英文术语匹配调整排名，每篇论文只返回得分最高的片段及页码。
- **以文搜图**　Pillow 校正图片方向并缩放至 224 × 224。[SigLIP 2](https://huggingface.co/onnx-community/siglip2-base-patch16-224-ONNX) 分别编码描述和图片，按余弦相似度降序返回文件。
- **主题归档**　分类器按 3∶7 组合标题向量和标题加摘要的向量，与自定义主题匹配。演示时先归档 1 篇，再批量整理其余 24 篇。重复执行时未发生移动，25 份 PDF 的内容均与归档前一致。

| 查询 | 首条结果 | 定位 |
| --- | --- | --- |
| Transformer 的核心架构是什么？ | *Attention Is All You Need* | [第 3 页，编码器与解码器结构图](experiment2/docs/papers.png) |
| 深层网络中的残差连接 | *Deep Residual Learning for Image Recognition* | 第 2 页 |
| 草地上的斑马 | `000000000154.jpg` | [前两张都包含斑马](experiment2/docs/images.png) |
| 草地上的大象 | `000000000597.jpg` | 同一张象群照片从第 3 位升到第 1 位 |

<details>
<summary>查看论文阅读器、图像检索与归档记录</summary>

**论文阅读器**　左侧显示命中片段，右侧打开对应 PDF 页。

![Transformer 的结构图和命中原文](experiment2/docs/papers.png)

**图像检索**　检索“草地上的斑马”时，象群照片排在两张斑马照片之后。

![草地上的斑马检索结果](experiment2/docs/images.png)

**主题归档**　归档历史记录文件移动前后的相对位置与主题。

![按主题归档后的文件路径](experiment2/docs/history.png)

</details>

### 多文献检索增强生成（RAG）

以“**CLIP 和 BLIP 的训练目标有什么区别？**”为例，检索器先在每篇论文内部对片段排序，再从不同论文中轮流取段。本次从两篇论文各选出 3 段，交给本地 Qwen3 4B 生成回答。

![CLIP 和 BLIP 训练目标对比，右侧显示六条证据及页码](experiment2/docs/chat.png)

**图 4　跨论文问答与证据页。** 点击编号 `[1]` 可查看 CLIP 第 4 页的对比学习目标。BLIP 第 2 至 3 页则列出图文对比、图文匹配和语言建模三项训练目标。

### 论文知识图谱

图谱将**文献引用**与**语义相似**分开显示。实线箭头从引用论文指向被引论文，页码来自参考文献中的题名匹配。虚线连接语义近邻，计算时取每篇论文前 10 个片段的平均向量，归一化后选取两个正相似度近邻，再合并重复边。

![选中 Transformer 节点后查看入向引用、出向引用和语义近邻](experiment2/docs/graph.png)

**图 5　演示库中的论文关系。** 25 个节点之间共有 42 条引用边和 35 条相似边。其中 8 篇论文引用了 *Attention Is All You Need*。从 BERT 的引用记录可直接跳到其 PDF 第 11 页核对题名。

## 复现实验

建议使用 Python 3.12，两个实验分别创建虚拟环境。下面各节均从仓库根目录开始，在独立终端运行。原始数据、模型权重与本地 SQLite 索引在运行时准备。

### 实验一

将课程提供的 `Experiment1_Image/` 和 `experiment_1_infos.json` 放入 `experiment1/data/`，也可用 `EXP1_DATA_DIR` 指定数据目录。

```bash
cd experiment1
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m jupyter lab siglip_noisy_label_detection.ipynb
```

选择 **Run → Run All Cells**。模型首次运行时下载并缓存，推理依次检测 CUDA、MPS 和 CPU。输出写入 `experiment1/outputs/siglip_noisy_labels.csv`。[命令行运行 Notebook](experiment1/README.md#运行)

### 实验二

```bash
python3.12 -m venv experiment2/.venv
source experiment2/.venv/bin/activate
python -m pip install -r experiment2/requirements.txt
python main.py prepare
python experiment2/scripts/fetch_data.py --papers demo
python main.py index_papers data/papers
python main.py index_images data/images
python main.py status
python main.py serve --open
```

`prepare` 下载并校验约 548 MB 的模型和分词器。`--papers demo` 获取报告使用的 25 篇论文和 128 张图片。建库后，`status` 应显示 **论文 25 篇 · 图片 128 张**。工作台默认地址为 `http://127.0.0.1:8765`，按 Ctrl+C 停止服务。已有资料时可跳过下载脚本，直接替换两条索引命令的目录参数。

<details>
<summary>Windows PowerShell 虚拟环境命令</summary>

实验一进入 `experiment1/` 后执行以下两行，再继续安装依赖。

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

实验二在仓库根目录执行以下两行，再继续安装依赖。

```powershell
py -3.12 -m venv experiment2/.venv
.\experiment2\.venv\Scripts\Activate.ps1
```

</details>

## 命令行接口

以下命令在实验二的虚拟环境中执行。仓库根目录的 [main.py](main.py) 与 [experiment2/main.py](experiment2/main.py) 共用命令和索引。相对路径按当前目录解析。

```bash
# 检索论文与图片
python main.py search_paper "Transformer 的核心架构是什么？" -k 3 --json
python main.py search_image "草地上的斑马" -k 2 --files-only

# 预览单篇与批量归档
python main.py add_paper data/papers/1706.03762.pdf --topics "CV,NLP,RL" --dry-run
python main.py organize_papers data/papers --topics "CV,NLP,RL,Multimodal,Generative AI,Robotics" --dry-run

# 提取问答证据并导出图谱
python main.py ask "CLIP 和 BLIP 的训练目标有什么区别？" --engine extract
python main.py graph > graph.json
```

**归档命令去掉 `--dry-run` 后会移动文件并更新索引。** 检索可用 `--files-only` 逐行输出路径，或用 `--json` 保留片段、页码和分数。

基础检索、归档、图谱与原文摘录无需 API 密钥。在 Apple Silicon 上复现图 4 的生成式问答，可另行安装 [Qwen3-4B-Instruct-2507 4bit](https://huggingface.co/mlx-community/Qwen3-4B-Instruct-2507-4bit)。脚本会为 MLX-LM 创建独立环境。

```bash
python experiment2/scripts/prepare_qa.py
python main.py ask "CLIP 和 BLIP 的训练目标有什么区别？" --engine local
```

## 自动化测试

```bash
python -m pip install -r experiment2/requirements-dev.txt
python -m pytest -q
```

[36 项测试](experiment2/tests/)覆盖增量索引、页码定位、同名文件处理、归档回滚、问答引用、图谱和网页操作。测试使用临时目录与测试向量，可离线运行。

[检索实现](experiment2/seeknote/library.py) · [排序规则](experiment2/seeknote/ranking.py) · [归档策略](experiment2/seeknote/organize.py) · [多文献问答](experiment2/seeknote/qa.py) · [图谱构建](experiment2/seeknote/graph.py) · [网页服务](experiment2/seeknote/server.py)
