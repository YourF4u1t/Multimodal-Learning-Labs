# 实验一 · 基于 SigLIP 2 的噪声标签检测

[实验报告](report.pdf) · [Notebook](siglip_noisy_label_detection.ipynb) · [预测结果](results/siglip_noisy_labels.csv) · [返回首页](../README.md)

## 运行

从本目录启动。将课程数据按原始文件名放入 `data/`，标注文件是 JSON 数组，每项含 `filename` 和 `annotation_cls`。如已有数据目录，可将环境变量 `EXP1_DATA_DIR` 指向同时包含以下两项的目录。

```text
data/
├── experiment_1_infos.json
└── Experiment1_Image/
    └── *.JPEG
```

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m jupyter lab siglip_noisy_label_detection.ipynb
```

顺序运行全部单元格，最后一格展示完整结果。也可以在已激活的环境中直接运行以下命令。

```bash
python -m jupyter nbconvert --to notebook --execute siglip_noisy_label_detection.ipynb \
  --ExecutePreprocessor.timeout=1800 --output-dir=outputs --output=run.ipynb
```

- 首次运行从 Hugging Face 下载 [google/siglip2-base-patch16-384](https://huggingface.co/google/siglip2-base-patch16-384)。Notebook 固定模型版本，使用 Transformers 的缓存目录，支持 `HF_HUB_CACHE`。
- 默认优先级为 CUDA、MPS、CPU，可通过 `EXP1_DEVICE` 设置 `cuda`、`mps` 或 `cpu`。
- 新结果写入 `outputs/siglip_noisy_labels.csv`。报告所用的 50 条预测保存在 [results/](results/siglip_noisy_labels.csv) 下。

## 计算方法

将 97 个类别填入英文模板 `This is a photo of {label}.`，每个类别只编码一次。图片转换为 RGB，按 4 张一批处理。模型对归一化的图像、文本向量计算相似度，应用缩放系数与偏置，得到 441 × 97 的匹配分数矩阵。

设图片为 $x$，原标注为 $y$，类别 $c$ 的匹配分数为 $z(x,c)$。比较原标注和分数最高的其他类别。

$$
d(x,y)=\max_{c\ne y} z(x,c)-z(x,y)
$$

441 张图片中有 73 张分差为正。按分差降序排列，同分时按文件名升序排列。根据题设给出的错标数量，选取前 50 张作为候选，分差范围为 7.811754 至 23.601131。

![原标注与最佳替代类别得分，以及第 40 至 60 名的分差](../docs/label-margins.svg)

图中实心点表示入选的 50 张图片。第 50 名与第 51 名相差 3.886，是本次排序中相邻两项的最大分差变化。

## 输出字段

| 字段 | 含义 |
| --- | --- |
| `rank` | 按可疑度从高到低排列的名次 |
| `filename` | 图片文件名 |
| `annotation_cls` | 数据集提供的原标注 |
| `predicted_label` | 模型在原标注以外得分最高的类别 |
| `noise_score` | 最佳替代类别与原标注的匹配分差 |
