# 什么是 Harness RAG？—— 一场关于知识的旅程

动画项目工作区：Remotion 成片工程 + 第二章概念帧的 Python 渲染脚本。

## 目录

| 路径 | 内容 |
| --- | --- |
| `harness-rag-opening/` | Remotion 工程：开场（暮光原野 / 夜·大漠）、第一章「入库流程」、第二章 previz。详见其中的 README |
| `harness-rag-opening/concept/ch2/out/` | 第二章「一问到底」概念帧（F1 – F8w，带标注版 + `_clean` 干净版） |
| `ch2_concept/` | 第二章概念帧的 Python 渲染脚本（numpy / OpenCV / Pillow，自写光追与合成） |

## 运行

```bash
# Remotion
cd harness-rag-opening
npm install
npm --prefix vendor ci      # three.js 单独放在 vendor/
npm run studio

# 概念帧（Python 3.13 + numpy / opencv-python-headless / Pillow）
cd ch2_concept
python3 <帧脚本>.py         # 输出到 out*/；脚本默认工作目录为 /data/ch2_concept
```

## 未入库

- `harness-rag-opening/out/`、`ch2_concept/out*/` 里的成片和中间渲染（只保留 `ch2_*` 交付图）
- 缓存 `*.npy` / `*.npz` / `*.pkl`（首次运行时自动重建）
- `node_modules`
