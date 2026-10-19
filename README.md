# 什么是 Harness RAG？—— 一场关于知识的旅程

动画项目工作区：Remotion 成片工程 + 第二章概念帧的 Python 渲染脚本。

## 目录

| 路径 | 内容 |
| --- | --- |
| `harness-rag-opening/` | Remotion 工程：开场（暮光原野 / 夜·大漠）、第一章「入库流程」、第二章 previz。详见其中的 README |
| `harness-rag-opening/concept/ch2/out/` | 第二章「一问到底」概念帧，只放当前版（F1 – F7，以及 v9 的 F8w / F8a / F8b；带标注版 + `_clean` 干净版）；旧版在 `old/`，里面有说明 |
| `ch2_concept/` | 第二章概念帧的 Python 渲染脚本（numpy / OpenCV / Pillow，自写光追与合成） |
| `docs/` | 设计文档；`docs/img/` 是文档里用到的对比图和反馈草图 |

## 文档

- [第二章「一问到底」设计方案](docs/ch2_design.md)：三个世界、与第一章的「反向」对照、整章节拍、镜头规则、关键帧，以及每一轮的反馈与修改记录。Notion 同步页：[第二章「一问到底」设计方案](https://app.notion.com/p/d743d21e227f43bc94f88e26641c4b78)

## 运行

```bash
# Remotion
cd harness-rag-opening
npm install
npm --prefix vendor ci      # three.js 单独放在 vendor/
npm run studio
COMP=Ch2Previz node scripts/render.mjs out/ch2_previz.mp4   # 第二章 previz（26–40 s 3D 粗模预演）

# 概念帧（Python 3.13 + numpy / opencv-python-headless / Pillow）
cd ch2_concept
python3 <帧脚本>.py         # 输出到 out*/；脚本默认工作目录为 /data/ch2_concept
```

### 第二章 v9 概念帧（2560×1440，每帧约 1–1.5 分钟）

```bash
cd ch2_concept
python3 f9w_base.py 1.333 && python3 f9w.py 1.333 out9/F8w_v9      # F8w 0:49.5 半水半天（base 先把光追缓存写到 /tmp）
python3 f9a.py 1.333 out9/F8a_v9                                     # F8a 0:51 入殿
python3 f9b.py 1.3333 out9/F8b_v9 all 2.5 0.7 1.0 0.35               # F8b 0:54 读
```

共用模块：`uw9.py` / `uw9r.py`（水下藕殿光追）、`ov9.py`（叠层）、`air9.py`（水面以上）、`fish9.py`（字迹鱼）。
每帧输出 `_clean.png` 和 `_labeled.png`；缩到 1920×1080 后与交付的 `ch2_F8*_v9*.jpg` 一致。

## 未入库

- `harness-rag-opening/out/`、`ch2_concept/out*/` 里的成片和中间渲染（只保留 `ch2_*` 交付图）
- 缓存 `*.npy` / `*.npz` / `*.pkl`（首次运行时自动重建）
- `node_modules`
