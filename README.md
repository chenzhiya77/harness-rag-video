# 什么是 Harness RAG？—— 一场关于知识的旅程
https://github.com/user-attachments/assets/d341be52-f6a9-4ad1-847b-3754988e9872

https://github.com/user-attachments/assets/89b74d7f-94f9-4dc2-9948-9f3183363a86


动画项目工作区：Remotion 成片工程 + 第二章概念帧的 Python 渲染脚本。

## 目录

| 路径 | 内容 |
| --- | --- |
| `harness-rag-opening/` | Remotion 工程：开场（暮光原野 / 夜·大漠）、第一章「入库流程」v2（末帧崖顶加了篝火，第二章首尾接它）、第二章 previz（6–62.2 s 3D 粗模）、第二章 0–6 s / 62.2–68 s 的 2.5D 篝火段 `Ch2Camp`、第二章整章 animatic `Ch2Animatic`（0–68 s，带临时声音）、第二章 6–62.2 s 的成片 `Ch2Final`（WebGL2，60 fps）和整章成片 `Chapter2`（0–68 s，60 fps）。详见其中的 README |
| `harness-rag-opening/concept/ch2/out/` | 第二章「一问到底」概念帧，只放当前版（F0、F0b、F1 – F7（F1 是第 26 轮照预演机位重出的，F7 是第 25 轮按河湾重出的 `ch2_F7_bend`），以及 F8m、F8w v13（这两张第 32 轮起由重排 animatic 出）、F8a v9 / F8b v10（F8b、F4 第 32 轮起也由重排 animatic 出）、F8r，F9 – F12（F9 / F10 是第 28 轮照预演机位重出的）；带标注版 + `_clean` 干净版；6–26 s 镜头曲线 `ch2_F1_curve.svg`，40–58 s 镜头曲线 / 机位布局 `ch2_F8_curve.svg`、`ch2_F8_layout.svg`。F8m、F8w v13 和这三张是 SVG 里包一张 JPEG，因为经 GitHub 连接只能推文本）；旧版在 `old/`，里面有说明 |
| `ch2_concept/` | 第二章概念帧的 Python 渲染脚本（numpy / OpenCV / Pillow，自写光追与合成）；成片每段的 Python 标准答案 `final30_*.py`（第 30 轮） |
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
COMP=Chapter1 CONC=2 node scripts/render.mjs out/chapter1.mp4      # 第一章 v2（64 s，1920 帧）；RANGE=1710-1919 只渲 57–64 s
COMP=Chapter1 RAW=1 node scripts/stills.mjs out/ch1 60 63.5 f1919  # 第一章静帧：参数是秒，f<帧号> 按帧；f1919 = 末帧 = 第二章首帧
npm run sfx:ch1 && npm run sfx:desert                              # 重新生成第一章 / 大漠片头音效（public/*.wav，需要 numpy）
npm run sfx:ch2                                                    # 第二章临时声音 public/sfx_ch2.wav（scripts/events_ch2.ts 导出节拍 → scripts/sfx_ch2.py 合成）；Windows 没有 python3 就分两步：npx tsx scripts/events_ch2.ts，再 python scripts/sfx_ch2.py
COMP=Ch2Animatic node scripts/render.mjs out/ch2_animatic.mp4      # 第二章整章 animatic（0–68 s、2040 帧，帧号 = 章节时间 × 30；带临时声音、时间码、字幕；默认 GL=angle，本机约 3 分钟）；PROPS='{"tc":false}' 去掉时间码，'{"hud":true}' 带两条合成的开发 HUD，'{"hang":false,"silk":false}' 是两条合成原来的样子；RANGE=1572-1626 只渲 52.4–54.2 s（render.mjs 也认 PROPS）
GL=angle FRAMES=90,1587,1944 COMP=Ch2Animatic node scripts/stills.mjs out/anim   # 整章单帧：帧号 = t × 30（90 = F0b，1587 = 52.9 s，1944 = F11）
COMP=Chapter2 node scripts/render.mjs out/ch2_chapter2_60fps.mp4   # 第二章整章成片（0–68 s、60 fps、4080 帧，帧号 = 章节时间 × 60；6–62.2 s 是成片 Ch2Final，首尾是 Ch2Camp；带临时声音、字幕、颗粒；默认 GL=angle，本机约 21 分钟）；要先导 public/ch2final/ 的数据（约 280 MB 不入库，见 harness-rag-opening/README 第 12 节）；PROPS='{"subs":false}' 去掉字幕，'{"audio":false}' 不带声音，RANGE= 只渲一段
TIMEOUT=240000 GL=angle FRAMES=660,2838,3888 COMP=Chapter2 node scripts/stills.mjs out/ch2   # 整章成片单帧：帧号 = t × 60（660 = F1，2838 = F8m 47.3 s，3888 = F11）；Ch2Final 加载要 30 s 以上，给 TIMEOUT
COMP=Ch2Animatic32 node scripts/render.mjs out/r32_animatic_0-73s.mp4   # 第 32 轮的重排 animatic（0–73 s、60 fps、4380 帧，本机约 20 分钟）：画面还是现在的成片，按新时间表走（src/ch2r32/timemap.json：新时间 → 旧章节时间）；四句新字幕、左缘的深度计、时间码、重排的临时声音；PROPS='{"tc":false}' 去掉时间码，'{"gauge":false}' 去掉深度计，'{"pill":true}' 字幕带底条
PYTHONUTF8=1 python scripts/sfx_ch2_r32.py                              # 重排 animatic 的临时声音 public/sfx_ch2_r32.wav：sfx_ch2.py 那份合成，事件按同一张表挪到新时间（要先有 out/events_ch2.json：npx tsx scripts/events_ch2.ts）
COMP=Ch2Previz node scripts/render.mjs out/ch2_previz.mp4   # 第二章 previz（6–62.2 s 3D 粗模预演，1686 帧）；没有 GPU 时加 GL=swangle（逐像素核对也要用它），SCALE=0.5 出半尺寸，CONC=2 并行，RANGE=0-750 只渲 6–31 s，RANGE=1560-1685 只渲 58–62.2 s 回程
FRAMES=1020,1239 COMP=Ch2Previz node scripts/stills.mjs out/stills   # 单帧：帧号 = (t − 6) × 30（59.2 s = F9 是 1596，61.4 s = F10 是 1662）；PROPS='{"hud":false,"flash":false}' 去掉 HUD 和 26.0 s 的白闪（回程的挂水、白、暗蓝是画面内容，不受影响），FMT=png，SCALE；PROPS='{"warm":53}' 先渲 53 s 再渲这一帧（检查 40–58 s 有没有把场景还原）；PROPS='{"silk":true}' 加殿堂里的银丝（第 29 轮，animatic 里默认开）
python3 ../ch2_concept/previz_export.py                      # 重新导出 previz 数据（public/ch2previz/：机位、鸟、地形、叶子；40–58 s 来自 m8.py），约 15 s
python3 ../ch2_concept/previz_export.py sky                  # 只重导 6–26 s（m15.py）→ public/ch2previz/sky.json、galaxy.bin、cloud_h.bin，scene.json 一个字节都不动，约 30 s
python3 ../ch2_concept/previz_export.py ret                  # 只重导 57–62.2 s 回程（m28.py）→ public/ch2previz/ret.json，scene.json、sky.json 都不动；两份 previz_export.py（ch2_concept/、concept/ch2/）要同步
                                                             # Windows 上要 PYTHONUTF8=1；导出和 Linux 版差最后一位小数（镜头 / 鸟 / 云的取整、地形），提交时只带有意改的部分
                                                             # public/ch2previz/f8m|f8w|f8a|f8r|f8b.svg：HUD 弹出的概念图缩略图，SVG 里包一张 640×360 JPEG（经 GitHub 连接提交时只能推文本文件）；f1 … f5.jpg 是 6–26 s 的，f9、f10.jpg 是回程的（640×360，JPEG 质量 85–86）
python3 ../ch2_concept/svgjpg.py thumb concept/ch2/out/ch2_F8m_clean.svg public/ch2previz/f8m.svg   # 重出缩略图（输入可以是 SVG / PNG / JPG，默认 640×360）
COMP=Ch2Camp node scripts/render.mjs out/ch2_camp.mp4      # 第二章 0–6 s、62.2–68 s 的 2.5D 篝火段（68 s、30 fps，帧号 = 章节时间 × 30，6–62.2 s 是黑场）；RANGE=0-179 只渲 0–6 s，RANGE=1866-2039 只渲 62.2–68 s；用默认 GL=angle（第一章那几层要和第一章同一个后端）；带 HUD、颗粒、字幕
GL=angle FRAMES=90,1944 COMP=Ch2Camp PROPS='{"hud":false}' node scripts/stills.mjs out/camp   # 单帧（3.0 s = F0b，64.8 s = F11）；PROPS 里 hud / grain / subs 设 false 关掉 HUD、颗粒、字幕，hang 设 true 让 ①② 挂着出瞳孔（第 29 轮，animatic 里默认开）；SCALE=1 FMT=png 出原大

# 概念帧（Python 3.13 + numpy / opencv-python-headless / Pillow）
cd ch2_concept
python3 <帧脚本>.py         # 输出到 out*/；脚本默认工作目录为 /data/ch2_concept
                            # Windows：/data 用目录联接指向仓库根（mklink /J E:\data <仓库>），字体放 E:\usr\share\fonts\google-noto-cjk\，
                            # 先 set PYTHONUTF8=1（Python 默认 cp936，脚本按 UTF-8 读源码和中文）
python3 m15.py                            # 6–26 s 运动模型（第 26 轮）：打印路线、速度、俯冲、三条臂、开场的蚀、撞击、坠落的读数
python3 m28.py                            # 58–62.2 s 回程运动模型（第 28 轮）：打印 57–58 s 交接、珠上浮、抬头、地上 / 星云里的推进、窗占画高、收星、出瞳孔的读数
python3 frames.py F1 1.0                  # F1 0:11 星系现身（机位取 m15.py 的 11.0 s）；F2–F5 同理 → out/F?_full.png（交付图 concept/ch2/out/ch2_F?.jpg 是它存的 JPEG）
python3 curve15.py                        # 6–26 s 镜头曲线（m15.py）→ out/ch2_F1_curve.png（本地，不入库）+ harness-rag-opening/concept/ch2/out/ch2_F1_curve.svg（要 matplotlib）
python3 curve8.py && python3 layout8.py   # 40–58 s 镜头曲线 / 机位布局（运动模型 m8.py）→ out/*.png（本地，不入库），同时直接写 harness-rag-opening/concept/ch2/out/ch2_F8_curve.svg、ch2_F8_layout.svg（svgjpg.py 包 JPEG；要 matplotlib）
python3 f7bend25.py && python3 f7bend25_notes.py   # F7 0:40 蔓延，按河湾重出（第 25 轮；机位、叶子、关系网、水下取 previz，光和色按关键帧；约 25 s）→ out25/，交付图拷到 concept/ch2/out/；F7_DEBUG=1 另存叶子遮罩，F7_NO_OU=1 等做 A/B
```

### 第二章 F8 概念帧（F8m、F8w v12、F8a / F8b v9、F8r；2560×1440，每帧约 1–2 分钟）

```bash
cd ch2_concept
python3 f8m.py 1.333 out9/F8m                                         # F8m 0:47.3 顶点 · 一弧掠月（首次约 30 s，之后用 /tmp 缓存约 10 s；F8M_FRESH=1 重渲缓存）
python3 f9w_base.py 1.333 && python3 f9w.py 1.333 out9/F8w_v12     # F8w 0:49.5 半水半天，远景鸣沙山 + 篝火，金色轨迹取 m8 的鸟路径（base 先把光追缓存写到 /tmp，文件名带版本号）
python3 f9a.py 1.333 out9/F8a_v9                                     # F8a 0:51 入殿
python3 f9b.py 1.3333 out9/F8b_v9 all 2.5 0.7 1.0 0.35               # F8b 0:54 读
python3 reveal25.py && python3 reveal25_notes.py                     # F8r 0:52.9 显影（第 25 轮；reveal25.py 0.75 试渲约 35 s，base 只出底图，face 摊平断面贴图）
```

共用模块：`uw9.py` / `uw9r.py`（水下藕殿光追）、`ov9.py`（叠层）、`air9.py`（水面以上）、`dune10.py`（F8w 远景：鸣沙山沙脊 + 篝火，地形取自 previz）、`fish9.py`（字迹鱼）、`m8.py`（40–58 s 运动模型：F8m 的机位、F8w 的轨迹）。
每帧输出 `_clean.png` 和 `_labeled.png`；缩到 1920×1080 后与交付的 `ch2_F8a_v9*.jpg`、`ch2_F8b_v9*.jpg` 一致；F8m、F8w v12 缩到 1920×1080 后用 `svgjpg.write(图, 目标.svg, quality=86)` 包成 `ch2_F8m*.svg`、`ch2_F8w_v12*.svg`。F8w / F8m 的粉荷用 `uw9r.move_lotus()` 挪到叶沿外（第 25 轮），水下帧还用 `pond9()` 的原位。

第 32 轮起 F8m、F8w 由重排 animatic 出（`Ch2Animatic32` 默认 s8=50 的单帧：`GL=angle SCALE=1 FMT=png COMP=Ch2Animatic32 PROPS='{"tc":false,"subs":false,"gauge":false}' FRAMES=2561,2663 node scripts/stills.mjs out/r32/f8_s8f`，再 `python ch2_concept/s8f_notes.py` 加批注 → `ch2_F8m*.svg`、`ch2_F8w_v13*.svg`；F4、F8b 同理：`FRAMES=1262,3130 … out/r32/kf_reads`，`python ch2_concept/reads_notes.py` → `ch2_F4*.jpg`、`ch2_F8b_v10*.jpg`）；上面这些命令出的是第 31 轮那版（`old/` 里的 `ch2_F8m_v2*.svg`、`ch2_F8w_v12*.svg`）。
F8r 分两步：`reveal25.py` 出 `out25/reveal_raw.png`（1920×1080，不带字）和 `reveal_info.json`（批注用的屏幕坐标），`reveal25_notes.py` 加字幕、标签和批注，`ch2_F8r(_clean).jpg` 写到 `out25/` 并拷到 `concept/ch2/out/`。
远景单独调色：`PYTHONPATH=. python3 tools8/band10.py 1.0 v10 160 480 [k_amb=0.19 …]` → `/tmp/ex/band_v10.png`（只渲天空 + 远景带，约 15 s）。

### 第二章 0–6 s / 58–68 s 关键帧（第 24 轮：F0、F0b、F9 – F12；1920×1080；F0b / F11 的环境第 25 轮重做，F9 / F10 第 28 轮照预演机位重出）

```bash
cd harness-rag-opening
# 方块马站姿（透明 PNG，篝火帧用）：3.183 = 正常眼，4.95 = 惊讶（Ch2Camp 3.2 s 接住），5.3 = 开心
for E in 3.183 4.95 5.3; do PROPS='{"T":3.183,"eyeT":'$E'}' BUNDLE=out/bundle_dev BUNDLE_OUT=out/bundle_dev COMP=MascotPose FRAMES=0 SCALE=1.5 FMT=png node scripts/stills.mjs out/horsestand15_$E; done
# 首尾宽景：F0 = 第一章第 1919 帧，F12 = 收尾版（要 GL=angle，和第一章同一个后端）
GL=angle BUNDLE=out/bundle_b BUNDLE_OUT=out/bundle_b FRAMES=0 COMP=Ch2Bookend SCALE=1 FMT=png node scripts/stills.mjs out/bookend_0
GL=angle BUNDLE=out/bundle_b BUNDLE_OUT=out/bundle_b FRAMES=0 COMP=Ch2Bookend PROPS='{"end":true}' SCALE=1 FMT=png node scripts/stills.mjs out/bookend_end
cd ../ch2_concept
python3 bookend24_notes.py                                            # → ch2_F0_open、ch2_F12_end
python3 camp24.py ask && python3 camp24.py answer                     # 篝火帧（默认 S=2；环境在 camp25_env.py：沙海、烽燧、光池和长影、崖沿缺口）
python3 camp24_notes.py ask && python3 camp24_notes.py answer         # → ch2_F0b_ask、ch2_F11_answer
python3 camp25_layers.py ask                                          # 拆成 2.5D 用的 13 层 → out24/layers/（并和整帧比对）
python3 camp25_parallax.py ask 3 0.4 30                               # 3 秒前推视差测试（要 ffmpeg）→ out24/layers/ask_parallax.mp4
python3 return24.py breach && python3 return24.py stars && python3 return24_notes.py   # → ch2_F9_breach、ch2_F10_stars（第 28 轮照预演 59.2 / 61.4 s 的机位；S=2 时约 60 s / 10 s）
# RET24_V1=1 python3 return24.py breach / stars，再跑 return24_notes.py：出第 24 轮版，带 _v1 写到 concept/ch2/out/old/（跑完不带开关再渲一遍，out24/ 才回到当前版）
```

输出在 `ch2_concept/out24/`，`*_notes.py` 同时拷到 `harness-rag-opening/concept/ch2/out/`。

### 第二章 2.5D 篝火段 `Ch2Camp` 的贴图（第 27 轮 → `harness-rag-opening/public/ch2camp/`，已入库，改了画法才要重出）

```bash
cd ch2_concept
python3 camp27_layers.py ask          # 拆 20 层（画布留边、会动的东西各成一层、火光 / 马灯单拆、火苗 / 围巾 / 表情帧）→ out24/layers_motion/，camp24 渲 12 遍约 20 分钟；--expr 只重做表情帧
python3 camp27_export.py ask          # 转 8 位 PNG → public/ch2camp/ask/（并叠回去和 .npz 比）
python3 camp27_glyphs.py ask          # 问题的字形贴图 → ask/q/
python3 camp27_answer.py ask          # 回答的字形、出处珠 → ask/a/（字的位置是 camp24.py 排回答时记下的）
python3 camp32_answer.py ask          # 第 32 轮 S11：回答的新版式（答案词 84 px + 一句话 50 px，圆角的板）→ ask/a32/；Ch2Camp 的 ans32 开关用它，a/ 不动
python3 camp27_wall.py                # 崖沿下的崖壁 → wall/；窟窗位置 ch1_cliff.json 由 harness-rag-opening/scripts/dump_ch1_cliff.ts 导出（npx tsx）
cd ../harness-rag-opening              # 第一章末帧的夜空、远处的地（透明底）→ 各自的 s000.png 拷成 public/ch2camp/ch1/sky.png、land.png
PROPS='{"parts":["bg","sky"]}' COMP=Ch1Parts FRAMES=0 SCALE=1 FMT=png GL=angle node scripts/stills.mjs out/r27/ch1_sky
PROPS='{"parts":["land"]}' COMP=Ch1Parts FRAMES=0 SCALE=1 FMT=png GL=angle node scripts/stills.mjs out/r27/ch1_land
```

## 未入库

- `harness-rag-opening/out/`、`ch2_concept/out*/` 里的成片和中间渲染（只保留 `ch2_*` 交付图）
- 缓存 `*.npy` / `*.npz` / `*.pkl`（首次运行时自动重建）
- `harness-rag-opening/public/ch2final/` 里大的 `.bin.gz` 和 `galaxy.bin`（第二章成片的数据，约 280 MB；`ch2_concept/final30_*.py` 重导，见 harness-rag-opening/README 第 12 节）
- `node_modules`
