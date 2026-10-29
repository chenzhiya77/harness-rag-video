# 什么是 Harness RAG ？—— 片头（Remotion）

**风格：暮光知识原野 · 2.5D 多层景深电影感插画**（另有 **夜 · 大漠旷野** 版，见第 8 节）
1920×1080 · 60fps · 10.5s（630 帧）· 程序化音效逐帧对齐 · 全部由 `useCurrentFrame()` 驱动（没有 CSS 动画）

| 合成 ID | 场景 | 音轨 |
|---|---|---|
| `Opening` | 暮光知识原野（书脊山、灯塔、萤火） | `public/sfx.wav` |
| `OpeningDesert` | 夜 · 大漠旷野（钩月银河、绵延沙丘、藏经洞崖壁、驼队、马灯） | `public/sfx_desert.wav` |
| `Chapter1` | 第一章「入库流程」正文 · 粗分镜 v2 + 崖顶篝火（30fps · 64s，接在大漠版片头之后；末帧就是第二章的首帧，见第 9 节） | `public/sfx_ch1.wav`（临时音效） |
| `Ch2Previz` | 第二章「一问到底」6–62.2 s 的 3D 粗模预演（three.js，30fps · 1686 帧；6–26 s 星云段是第 26 轮加的，58–62.2 s 回程是第 28 轮加的，帧号 = (t − 6) × 30；见 `../docs/ch2_design.md` §9） | — |
| `MascotPose` | 开发合成（`src/dev/MascotPose.tsx`）：方块马站着歇脚（走路里四条腿最竖直的那帧）+ 指定眼神，渲成透明 PNG，给第二章篝火关键帧用（`../ch2_concept/camp24.py`） | — |
| `Ch2Bookend` | 开发合成（`src/dev/Ch2Bookend.tsx`）：定格第一章第 1919 帧 = 第二章首帧 F0；`PROPS='{"end":true}'` 是 68 s 收尾版 F12（标题换成第二章，九层楼的门暖一下，#02、#07 变亮，篝火上空一粒暖光）。要 `GL=angle` | — |
| `Ch2Camp` | 第二章 0–6 s、62.2–68 s 的 2.5D 篝火段（WebGL2 合成关键帧的层，30fps · 68 s，帧号 = 章节时间 × 30，6–62.2 s 是黑场；见第 10 节）。要 `GL=angle` | — |
| `Ch1Parts` | 开发合成（`src/dev/Ch1Parts.tsx`）：只渲第一章末帧的某几部分，透明底（`PROPS='{"parts":["land"]}'`），出 `Ch2Camp` 用的 `public/ch2camp/ch1/` | — |
| `Ch2Animatic` | 第二章「一问到底」整章 animatic（30fps · 68 s · 2040 帧，帧号 = 章节时间 × 30）：0–6 s、62.2–68 s 挂 `Ch2Camp`，6–62.2 s 套 `Ch2Previz`，加字幕和时间码；见第 11 节。要 `GL=angle` | `public/sfx_ch2.wav`（临时音效） |

```bash
npm i
npm run studio                 # 预览 / 拖时间轴
npm run render                 # 输出 out/opening.mp4（2 核机器上 --concurrency=1 最快）
npm run render:desert          # 输出 out/opening-desert.mp4（夜 · 大漠版）
npm run sfx                    # 改了节拍后重新生成 public/sfx.wav（需要 python3 + numpy）
npm run sfx:desert             # 同上，生成大漠版 public/sfx_desert.wav
npm run render:ch1             # 第一章粗分镜 → out/chapter1.mp4（2 核约 15 分钟）
npm run sfx:ch1                # 第一章临时音效 public/sfx_ch1.wav
npm run sfx:ch2                # 第二章临时音效 public/sfx_ch2.wav（Windows 没有 python3：npx tsx scripts/events_ch2.ts，再 python scripts/sfx_ch2.py）
COMP=Chapter1 RAW=1 node scripts/stills.mjs out/ch1 60 63.5 f1919   # 片头 / 第一章静帧：参数是秒（RAW=1），f<帧号> 按帧
FRAMES=1020,1239 node scripts/stills.mjs out/stills                   # 第二章预演 Ch2Previz：按帧号出静帧（帧号 = (t − 6) × 30；1596 = F9，1662 = F10）
GL=angle FRAMES=0 COMP=Ch2Bookend PROPS='{"end":true}' SCALE=1 FMT=png node scripts/stills.mjs out/bookend_end   # 第二章首尾宽景（不给 PROPS = F0，end = F12）
COMP=Ch2Camp RANGE=0-179 node scripts/render.mjs out/ch2_camp_0-6s.mp4                 # 第二章 2.5D 篝火段：0–6 s；RANGE=1866-2039 是 62.2–68 s（带 HUD、颗粒、字幕）
GL=angle FRAMES=90,1944 COMP=Ch2Camp PROPS='{"hud":false}' node scripts/stills.mjs out/camp   # 单帧：帧号 = t × 30（90 = F0b，1944 = F11）
COMP=Ch2Animatic node scripts/render.mjs out/ch2_animatic.mp4                         # 第二章整章 animatic（带临时声音、时间码、字幕，约 3 分钟）；PROPS='{"tc":false}' 去掉时间码，RANGE= 只渲一段
```

---

## 1. 节拍表（story 时间 = 动画时间；real = 成片时间，跳跃顶点附近有升格慢放）

| story | real | 画面 | 文字 |
|---|---|---|---|
| 0.00 | 0.00 | 淡入。鸭子站在书堆上（画面中间偏左、和文字同一水平带），马从左侧入画并**一直向右走** | — |
| 0.45 | 0.45 | 镜头缓慢推进（dolly-in），远景视差 | 开始流式输出「什么是 Harness RAG」 |
| 1.55 | 1.55 | 鸭子注意到马、低头看 | 光标呼吸，「思考中」 |
| 2.35 | 2.35 | **马正好在鸭子正下方 → 鸭子垂直下落**（先小跳，再卡通式滞空 0.2s，然后掉） | **「？」弹出**（与下落同一帧） |
| 3.00 | 3.00 | 落地：挤压/拉伸、尘土、晕星；落在马的前方车道 | 第二行开始：「这是一场…」 |
| 3.28–4.18 | — | 原地空转起步（peel-out）→ 冲刺追马，镜头急推 + 急刹 | 逐字输出 |
| 4.26 | 4.26 | 起跳 | — |
| 4.77 | 4.93 | **跳跃顶点：升格到 0.3×**，金色拖尾、光晕 | — |
| 4.90 | 5.18 | **骑上马背** | **「旅程」最后一个字恰好在这一帧写完**，随后「知识的旅程」变金 |
| 5.12 | 5.41 | 鸭子挥翅“出发！”，马由走转跑 | — |
| 5.45 | 5.74 | **拉幕开始**：马拖着世界的边缘向右跑，金色幕边揭开后面的第一章舞台 | — |
| 6.05 | 6.34 | 镜头停住，骑手冲出画面（带运动模糊） | — |
| 6.30 | 6.59 | 画幅 2.39:1 → 16:9 打开 | — |
| 6.1–7.0 | — | 六张卡片随幕边依次点亮：文档 LOAD → 解析 PARSE → 切片 CHUNK → 抽取 EXTRACT → 归一 MERGE → Wiki WIKI（与第一章正文的六步一一对应） | CHAPTER 01 · 入库流程 |
| 7.0–10.2 | –10.5 | 数据包沿流程线变形流动（页面→解析→切块→向量），缓慢推镜 → **接正片** | 把知识，安放到可以被找到的地方 |

改时间只需要动 `src/lib/timeline.ts` 的 `BEAT` / `SLOWMO`，文字时间在 `src/title/StreamingTitle.tsx`（L1/L2），然后 `npm run sfx` 让音效跟着重算。

## 2. 视觉系统

- **多层景深（multiplane）**：天空 → 云 → 远山（书脊山）→ 书页鸟群 → 中远丘 → 远雾 → 标题 → 中景 → 近雾 → 地面 → 角色 → 近景草（两层，带 DOF 模糊）→ 散景光斑。每层有 z 值，`src/lib/story.tsx` 的 `layerXform/project` 统一做视差投影。
- **大气透视**：越远越偏暖紫、越低对比；远处灯塔是“知识的目的地”，带变形镜头光晕（anamorphic flare）。
- **知识母题**：书堆、书脊山、会飞的书页、灯塔；拉幕后切到冷色靛蓝的“数据舞台”，色温从暖到冷 = 从故事进入技术。
- **成片质感**：暗角、胶片颗粒（`public/grain*.png`）、2.39:1 遮幅 → 16:9 的画幅变化。

## 3. 镜头语言

推镜（开场 dolly-in）→ 跟拍（追马）→ 冲刺时急推 + 急刹（overshoot）→ 落地/骑上时镜头震动 → 跳跃顶点升格慢放（时间重映射 `storyToReal`）→ 拉幕时镜头停住让角色冲出画面 → 舞台缓推。全部在 `src/lib/timeline.ts` 的 `camX/camY/camZ/camRoll/camShake`。

## 4. 角色（duck-mascot 切件 + Remotion canvas）

当前鸭子和马使用 `duck-mascot` 的美术切件与运动参数（源快照冻结在 `assets/mascot-source/`，基础来自 `duck-mascot@8bae42a`，另含主线补绘的马眼 blink / happy 两态），运行层是 `public/mascot/`，由 Remotion 在浏览器里逐帧绘制，**不是 Python 预渲染视频或角色整帧序列**。多平面镜头、标题、拉幕、光影、尘埃和音轨仍由原场景负责。

- **马**：腿部 IK / 地面锁定、链条马尾、脖子弯曲、六块鬃毛、头部与前刘海、臀部局部网格变形，以及近后腿与身体接缝的减淡。绘制顺序为马尾 → 远腿 → 近后腿 → 脖子 / 头 / 身体 / 鞍 → 近前腿。眼态沿用旧矢量马 `horseExpr` 的节奏（1.2 / 3.55 / 7.3 眨眼，上马瞬间睁大，5.10 后笑眼），由 `src/characters/mascot/horseExpr.ts` 的 `horseEye(T)` 选 `horse_head_eye[_state].png`。
- **鸭子**：保留 `duckPose(T)` 的表演时间轴；身体、手、靴子、眼睛、嘴和帽子独立变换，方巾沿弧长脊柱变形。书堆阶段在马后，追逐阶段在马前，上马后按身体中线拆成 far / near 两层。
- **场景接口**：`mascotRig.ts` 提供新马的 `bodyFrame / legPoses / seatWorld / recentFootfalls`；鞍座驱动飞跃落点和骑乘弹簧，马灯挂点、阴影和马蹄尘埃也读新 rig。
- **实现**：`src/characters/mascot/` 是 canvas 渲染器；`public/mascot/` 是静态切件、预处理层和 120Hz 骨架参数。脖子、臀部、马尾和方巾的像素变形仍在运行时计算。
- **源 / 运行分层**：`public/mascot/` 是运行层（62 张导出 PNG + `duck.json` / `horse.json` / `motion.json`），`assets/mascot-source/` 是冻结的源快照（分件、眼态、manifest、duckrig/keyframes、马 rig 与生成件）。改分件、裁剪规则或 rig 后重跑导出；不要只改运行层。

美术源或运动参数变更后重新导出（需要 NumPy、OpenCV、Pillow、pycairo）：

```bash
python scripts/export_mascot.py
# 默认从 assets/mascot-source/ 导出；要用活跃的 duck-mascot 源仓：
DUCK_MASCOT=/path/to/duck-mascot python scripts/export_mascot.py
```

## 5. 音效

`scripts/events.ts` 把所有动画事件（蹄声、鸭子脚步、每个字出现、「？」、下落、落地、起跳、顶点、骑上、拉幕、卡片点亮…）导出成**成片时间**的 `out/events.json`，`scripts/sfx.py` 用 numpy 程序化合成：暮光 pad、风、虫鸣、左右声像的蹄声、八音盒逐字旋律、「？」上滑音、滞空/下落滑哨、落地闷响 + 星星、空转起步、冲刺、慢放吸气 + 顶点钟声、骑上和弦、"嘎嘎"、拉幕 swish、卡片玻璃音、遮幅低频、舞台 pad。约 −16 LUFS。正式版可替换为配乐，节拍点不变。

## 6. 目录

```
src/
  Opening.tsx            分层合成（舞台 → 幕影 → 被裁切的世界 → 角色 → 前景 → 幕边 → 成片处理）+ 音轨
  lib/timeline.ts        BEAT 节拍、升格时间重映射、马的步态、镜头
  lib/story.tsx          StoryProvider（每帧的 T / 镜头）、多层视差 Layer
  lib/theme.ts           当前主题（dusk / desert），角色调色、尘土颜色等按主题切换
  world/                 天空、山、地面、前景（草、光斑、书页鸟群）
  desert/                夜 · 大漠版：DesertOpening（分层合成）、NightSky、Dunes、SandGround、DesertFX、lantern
  characters/            mascot/（新马 / 新鸭 canvas 渲染）、mascotRig（场景接口）、duckMotion（表演时间轴）、Characters（影子、尘土、速度线、拖尾…）
  title/StreamingTitle   流式文字 + 光标 + 「？」弹出 + 金色扫光
  fx/Curtain.tsx         拉幕：波动的布边、褶皱、金色幕边、投影
  fx/Finishing.tsx       光晕、暗角、颗粒、遮幅、淡入
  stage/                 第一章「入库流程」舞台：卡片、图标、流程线、数据包
  ch2previz/             第二章预演（three.js 场景 + HUD：6–26 s 星云段 world1.ts、26–40 s world.ts、40–58 s world8.ts、57–62.2 s 回程 world28.ts、HUD Ch2Previz.tsx；数据在 public/ch2previz/，回程的在 ret.json）
  ch2camp/               第二章 2.5D 篝火段 Ch2Camp（第 10 节）：model.ts 镜头模型和时间轴，motion.ts 自己的动作，question.ts 问题逐字飞，answer.ts 回答气泡，gl.ts WebGL2 合成器；贴图在 public/ch2camp/
  ch2animatic/           第二章整章 animatic Ch2Animatic（第 11 节）：两条合成按章节时间拼起来，6–62.2 s 的字幕、时间码、临时声音
  dev/                   开发合成：MascotPose（方块马站姿透明 PNG）、Ch2Bookend（第二章首尾宽景 F0 / F12）、Ch1Parts（第一章末帧的某几部分，透明底）
  chapter1/              第一章正文（粗分镜）：model.ts 节拍 B / 镜头 / 每个元素的时间函数，data.ts 示例语料，ground.ts 地面透视，Docs / Extract / Wiki / Finale / Hud 各场景，Land（沙丘、烽燧、关城、投影）/ Life（驼队、脚印、风沙、涟漪）环境层；Finale 里有崖顶篝火；layers.ts 的 Ch1Only 只画某几部分（Ch2Camp 拆第一章末帧用，不传时第一章逐像素不变），Ch1Mute 让它不出声（Ch2Animatic 用）
assets/mascot-source/   冻结的角色源快照（分件/眼态/manifest/duckrig/keyframes/马 rig 与生成件；见其中 README）
public/mascot/          运行层：导出后的 62 张切件 + duck.json / horse.json / motion.json
public/ch2camp/         Ch2Camp 的贴图：ask/ 营地的层（camp.json 记层序、深度、镜头模型），ask/q/、ask/a/ 问题和回答的字形，ch1/ 第一章的几部分，wall/ 崖壁（由 ../ch2_concept/camp27_*.py 出）
scripts/                 render.mjs（PROPS 传 props）、stills.mjs（两种用法：给时间参数 → 片头 / 第一章，按 story 时间出静帧，COMP=OpeningDesert / Chapter1 切换合成，RAW=1 按秒、f<帧号> 按帧；给 FRAMES= 或不给时间 → 第二章预演按帧号）、export_mascot.py（导出角色静态切件与运动参数）、events.ts、sfx.py（THEME=desert）、events_ch1.ts + sfx_ch1.py（第一章音效）、events_ch2.ts + sfx_ch2.py（第二章临时音效）、desert_sky.py（生成银河星空底图 public/desert_sky.png）、dump_ch1_cliff.ts（导出第一章崖壁上窟窗的位置，给 ../ch2_concept/camp27_wall.py）
```

## 7. 渲染备注

- 2 核 / 4GB 机器：`--concurrency=1` + `--gl=angle` 最快（约 0.8–0.9s/帧），并发 2 反而更慢。
- 环境里是 TypeScript 7（原生版，没有 JS API），`remotion.config.ts` 里给 esbuild-loader 传了 `tsconfigRaw` 绕过；用 TS 5.x 的机器可以删掉这段。
- 想要更强的运动模糊：可以把角色层包进 `@remotion/motion-blur` 的 `<CameraMotionBlur>`（多帧采样，渲染时间 × 采样数）；现在用的是按速度计算的方向模糊 + 速度线，成本低。
- 每个 `Layer` 的 `bounds` 是该层内容的包围盒（也决定模糊滤镜的计算区域）。往某层加高出原范围的元素时记得一起扩大 `bounds`，否则镜头移动、开启运动模糊后会被裁掉。

## 8. 夜 · 大漠旷野版（`OpeningDesert`）

表演完全复用（鸭子、马、标题、拉幕、第一章舞台、节拍表都不变），只换世界。思路：**夜色让画面安静，旷野让“旅程”有尺度，远处的灯火给旅程一个方向，而光由马带来。**

| 层（远 → 近） | 内容 | 作用 |
|---|---|---|
| 天空底图 `NightSkyPlate` | 由 `scripts/desert_sky.py` 生成的银河星空（带暗尘带） | 大漠夜空的纵深 |
| 天空 `NightSky` | 钩月（带晕）、闪烁星点、流星；**星图**：提问「？」时星座连线点亮，骑上马后连线变金 | 知识 = 被连接起来的点（知识图谱母题） |
| 薄云 `NightWisps` | 月光照亮的稀薄云絮，缓慢漂移 | 空气感 |
| 远沙丘 ×3 `FarDunesC/A/B` | 层层绵延起伏的沙丘，越远越蓝、越淡（大气透视）；最近一层上有 **藏经洞崖壁**（窟窗灯火）+ **烽燧孤烟** | 旅程的目的地：远方亮着的知识宝库 |
| 远雾 | 低空冷雾带 | 拉开层次 |
| 中远丘 `MidFarDunes` | 鲸背沙丘、迎风面月光 / 背风面阴影、**天际线驼队剪影**、丘顶流沙飞旋 | 丝路 = 知识之路；风在动，世界是活的 |
| 中景 `MidDunes` | 古城残垣、胡杨（枯 / 活）、灌木、流沙 | 时间感、苍凉感 |
| 地面 `SandGround` | 月光沙地、沙纹、石英闪光（沙如雪）、骆驼刺、半埋的书、卷轴、挂经幡和铜铃的路标、石堆、风滚草；书堆带月光边缘光；**马蹄印、鸭掌印、落地坑一路留在沙上** | 知识母题散落在路上；脚印 = 走过的路 |
| 地面风沙 `SandDrift` | 前后两层贴地流沙 | 速度感、风向 |
| 角色 | 冷月调色 + 月光边缘光；**马灯**随步伐摆动，在沙地上投下暖色光池 | 冷色世界里唯一的暖光跟着主角走 |
| 前景 | 近景沙草剪影（冷色边缘光）、冷色浮尘、散景 | 前景遮挡 + 景深 |
| 成片 | `Finishing light="lantern"`：变形镜头光晕跟随马灯、夜景暗角、颗粒 | 电影感 |

### 8.1 v2 新增的故事细节

共享时间轴都在 `src/desert/extras.ts`（`FOX / CAMP / SWEEP`），画面和音效（`scripts/events.ts → desert`）读同一份数据，保证声画对位。

| 细节 | 文件 | 时间（real） | 说明 |
|---|---|---|---|
| 篝火营地 | `Camp.tsx`（`Camp` 挂在中远丘，`CampRim` 挂在中景丘） | 全程，随视差移动 | 右侧沙丘背后：帐篷、卧驼、烤火人影、火星与细烟；近处丘脊被火光映暖。和马灯呼应：旷野里“有人在” |
| 沙狐 | `Fox.tsx`（在 `SandGround` 里） | 0.5s 探头 → ~1.1s 马灯照到眼睛反光 → 1.16s 受惊 → 两跳越过沙脊（约 2.1s 消失） | 沙脊遮罩（`foxHide`）让它真的“从沙后探头”；落爪扬起沙尘 |
| 沙 → 数据流 | `Sweep.tsx`（`SandSweep` 叠在幕布上，`SweepOnLine` 在第一章舞台 svg 内） | 拉幕时 ≈5.9s 起卷 → 6.5–7.6s 书页入卡、沙粒上线 | 幕布边缘卷起约 260 粒沙 + 16 片书页；书页沿弧线飞进「文档」卡，沙粒先悬成一条带，流程线画过时逐粒“吸附”上线，点亮成琥珀 / 青色数据光点继续流动 |

音效（`THEME=desert`）：阵风 + 沙粒沙沙声、远处驼铃、沙地上的闷蹄声、D 小调五声音阶八音盒逐字旋律，骑上马的瞬间转 D 大调和弦。v2 追加：篝火噼啪（随镜头声像移动）；沙狐的窸窣、眼睛反光“叮”、两声短叫、落爪与逃跑；拉幕时的沙粒嘶嘶、书页翻飞 / 入卡声，以及沙粒吸附上线时的五声音阶细碎提示音。

单独关掉某层（排查 / 对比用）：`--props='{"skip":["camp","sweep"]}'`（沙狐属于 `ground` 层）。

> 远处的沙暴前锋试做过，会抢戏，已去掉。

### 8.2 v5：卡片后的烽燧

第一章舞台（6 张步骤卡）的地平线上，每张卡片背后立一座烽燧（`IngestionStage.tsx` 的 `StageBeacons`，只在大漠版出现）。流程线画到哪张卡片，那座烽燧就点燃（`beaconIgniteT`，real ≈ 6.3–7.4s），火光、烟柱和第一章里的进度烽燧是同一套造型——片头点燃的火，正片里一站一站传下去。音效：每座烽燧点燃时一声远处的闷响 + 噼啪火声（`scripts/events.ts → beacons`）。

```bash
npm run render:desert                                  # CLI 渲染
COMP=OpeningDesert node scripts/render.mjs out/x.mp4   # 或用脚本渲染（与暮光版相同参数）
COMP=OpeningDesert node scripts/stills.mjs out/stills 0.6 2.35 4.9 6.0
python3 scripts/desert_sky.py                          # 重新生成星空底图（numpy + Pillow）
```

## 9. 第一章 · 入库流程（`Chapter1`，粗分镜 v2 + 崖顶篝火）

片头最后镜头推进「文档」卡片，**第一帧和片头最后一帧完全一致**（`Portal` 直接渲染片头末帧再放大穿入），之后进入正文。角色不出镜，但它们留下了脚印。

**概念「从沙到星」**：一份份原文像沙粒，经过 解析 → 切片 → 抽取 → 归一 → Wiki，最后变成夜空里彼此相连的星（知识页），安放进莫高窟的窟窗。
**空间语法**：左 → 右 = 流程推进；下 → 上 = 原文 → 知识；连线 = 出处。颜色：切片琥珀、实体青、合并后的实体金。
**示例**：玄奘 / 唐僧 / 三藏法师（同一个人，三种叫法，分散在 PDF、网页、扫描件、PPT、表格、Word 里）。

| 时间 (s) | 步骤 | 画面 | 字幕 |
|---|---|---|---|
| 0–2.2 | 衔接 | 穿入「文档」卡片图标；火从玉门关传到第一座烽燧 | — |
| 2.2–13 | ② 解析 | 六种格式的文档扇开 → 主文档《玄奘西行.pdf》扫描 → 识别出标题 / 段落 / 表格 / 图片 → 爆开成结构树；远处驼队走过 | 不管原来长什么样，出来都是同一种结构 |
| 13–21 | ③ 切片 | 沿结构边界下刀 → 每片带标题路径 → 镜头拉远：沙里半埋着的其他文档也碎成切片（扬尘、残页沉回沙里）→ 排成一行；阵风卷起流沙 | 每个切片都记得自己在文档里的位置 / 结构的边界，就是切片的边界 |
| 21–31 | ④ 抽取 | 马灯（大模型）从左到右照过切片，人物 / 地点 / 作品浮出，连线回到原句；读到「玉门关」时远处的关城回应一下 | 一个切片 → 多个实体；每条线，都记着出处 |
| 31–43 | ⑤ 归一 | 玄奘 = 唐僧 = 三藏法师 合并成金色实体，沙面上荡开一圈涟漪；其他实体在背景里合并；卡片和实体在沙上投影 | 不同切片里，同一个实体有不同的叫法 / 合并成一个实体，它连着所有提到它的切片 |
| 43–58 | ⑥ Wiki | 关联切片围成一圈 → 马灯飞到页面逐句书写（每句一条光带连回切片）→ 相关实体、来源 → 脚注 ③ 追溯到原文；Wiki 页立在沙里（页脚沙堆） | 大模型读完这些切片，写成一页 Wiki / 每一句都有出处 |
| 58–64 | 收尾 | 镜头拉远：沙粒从地面升起，变成天上的知识星图并连线 → 近景沙丘滚入、前景驼道上驼队走向九层楼 → 莫高窟崖壁从沙中升起，星落进窟窗 → ⑥ 烽燧的火最后一跳（62.4–63.05 s），飞上九层楼右上方的崖顶，点着一小堆篝火：入库完成，可以提问了。末帧就是第二章的首帧 | 「把知识，安放到可以被找到的地方。」 |

**v2 的环境层（玉门关外 · 夜色大漠，克制为先）**

| 元素 | 文件 | 作用 |
|---|---|---|
| 烽燧进度 + 传火 | `Land.tsx`（`Landmarks` / `Beacon` / `Pass` / `RelayFire`），`model.ts`（`STEP_AT` / `RELAY`） | 地平线上 玉门关 + 5 座烽燧 = 5 个步骤；每进入下一步，火从上一座烽燧飞到下一座并点燃 |
| 驼队 | `Life.tsx`（`Caravan`，`CARAVAN_WIN`）；收尾的驼道驼队在 `Finale.tsx` | 1.9–7.6s、14.4–20.4s 远处丘脊上走过；收尾走向九层楼 |
| 脚印 | `Life.tsx`（`Tracks`） | 片头的马和鸭子从这片沙地走过：马蹄印 + 鸭掌印伸向远方 |
| 阵风 / 流沙 | `Life.tsx`（`gust` / `Streamers` / `GroundDrift`） | 换步骤时起风，丘顶流沙飘带、骆驼刺随风倒伏 |
| 半埋的语料 | `model.ts`（`GDOCS`）+ `Life.tsx`（`GroundDocs` / `MainDust`） | 切片拉远时，沙里半埋的文档一直铺到地平线，依次碎成切片 |
| 投影 / 沙堆 | `Land.tsx`（`DocShadows` / `CardShadows` / `CardMounds`），`Life.tsx`（`EntityShadows`） | 让卡片真正"站"在沙地上 |
| 涟漪 | `Life.tsx`（`Ripple`，35.8s） | 第一次合并成功时沙面荡开一圈 |
| Wiki 页脚 | `Wiki.tsx`（`PageFoot` / `PageMound`） | 页面插在沙里，下半屏不再空 |
| 天空星图 | `Wiki.tsx`（`Constellation`，`CONST` / `CONST_TA`）+ `Finale.tsx`（`PageMotes`） | 36 页知识在天上排成星图，每颗星都是从沙里升起的一粒光 |
| 近景沙丘 | `Land.tsx`（`NearDunes`） | 收尾拉远时前景滚入三层沙丘，给出纵深 |
| 莫高窟 · 九层楼 | `Finale.tsx`（`Tower` / `WINDOWS` / `ASSIGN`） | 崖壁从沙中升起：栈道、九层楼、30 个窟窗，主页面落进九层楼的门 |
| 崖顶篝火 + 最后一跳 | `Finale.tsx`（`CliffCamp` / `CAMP` / `LastRelay`），`model.ts`（`LAST_RELAY`），`Land.tsx`（`markFlameAt`） | 九层楼右上方崖沿的小凹处，营地小剪影按第二章的过肩对坐摆（第 24 轮）：用户背影坐在火右边的崖沿（左边被火勾亮边），戴帽小黄鸭在火的左边、正面朝外（朝火的右半边被照亮），方块马侧身站在它身后、头朝右（朝火），马灯挂在鞍前，和第二章篝火关键帧的左右一致，跟着崖一起升起。⑥ Wiki 烽燧的火 62.4 s 起飞，弧线越过 ④ ⑤，63.05 s 落到崖顶把篝火点着。第二章从这里推上崖顶提问，最后也退回这里（`../docs/ch2_design.md` §3、§6.5） |

- 所有节拍都在 `src/chapter1/model.ts` 的 `B` 里（秒），改节奏只改这里；画面、HUD、音效都读同一份时间。
- 粗分镜用 **30fps** 渲染（代码全部按秒计算，正式版把 `FPS_CH` 改成 60 即可）。
- 右上角的数字（文档 120、切片 3,460、实体提及 9,812 → 合并后 2,145、Wiki 页 2,145）是**示意占位**。
- 音效是临时的 scratch track（`scripts/events_ch1.ts → out/events_ch1.json → scripts/sfx_ch1.py`）：D 小调 pad → 收尾转 D 大调；每个被抽出的实体一个八音盒音（会被合并到一起的提及用同一个音高）；合并时金色钟声；书写时的细碎打字声；窟窗亮起的闪烁音。v2 追加：传火的呼啸 + 烽燧点燃的闷响与噼啪；阵风（声像从右吹到左）；驼铃；半埋文档碎开的噼啪与扬尘；玉门关回应的钟声；涟漪的低频涌动；沙粒升空的细响和落成星时的高音铃；丘脊升起的沙浪声；崖壁升起的低频轰鸣与流沙声。崖顶篝火：最后一跳的呼啸、小一号的点燃闷响、一直响到结尾的噼啪（单独的随机数和总线，62.4 s 之前和 v2 逐样本一致）。

```bash
COMP=Chapter1 CONC=2 node scripts/render.mjs out/chapter1.mp4      # 1920 帧，2 核约 15 分钟
COMP=Chapter1 RAW=1 SCALE=0.5 node scripts/stills.mjs out/ch1 3.5 22.5 36.5 55 60 63.5 f1919   # 按秒出静帧；f1919 = 末帧
COMP=Chapter1 CONC=2 RANGE=1710-1919 node scripts/render.mjs out/ch1_end.mp4   # 只渲 57–64 s（最后一跳和篝火）
npm run sfx:ch1                                                     # 改了节拍后重新生成音效
```

单独关掉某层：`--props='{"skip":["hud","land","finale","finish","audio"]}'`（`land` = 整个大漠环境层）。

## 10. 第二章 · 崖顶篝火的 2.5D 段（`Ch2Camp`）

第二章（`../docs/ch2_design.md`）的开头和结尾在崖顶篝火边：0–6 s 从第一章末帧推上崖顶、提问、推进小黄鸭的右眼；62.2–68 s 从瞳孔里退出来、回答、退回宽景。6–62.2 s 是 3D 预演 `Ch2Previz`（58–62.2 s 的回程第 28 轮做好，最后落进预演开头的暗蓝 sRGB 7 / 6 / 26，62.2 s 接 `Ch2Camp`）。三段拼成的整章 animatic 见第 11 节。

`Ch2Camp` 不是粗模：画面就是关键帧 F0b / F11 的层（`../ch2_concept/camp27_layers.py` 拆，`camp27_export.py` 转成 8 位 PNG，放在 `public/ch2camp/`），在 WebGL2 里按线性光叠，收尾（泛光、色调、暗角、颗粒）和 `camp24.py` 一样。

| 时间 (s) | 画面 |
|---|---|
| 0–1.6 | 第一章末帧拆成几部分（`Ch1Only`），当广告牌摆进营地的世界；镜头贴近崖壁、沉到崖沿下，0.98 s 升过崖沿，1.6 s 停在过肩机位 |
| 1.6–3.2 | 营地自己的动作（火苗、火光闪、火星、烟、烽燧、驼队、吹沙、星、围巾），问题从用户头上逐字飞向小黄鸭的右眼；3.0 s = F0b |
| 3.2–6.0 | 换「呆萌」圆眼、马惊讶、马灯跳；一路加速推进右眼（矢量眼睛、失焦），5.93 s 起是预演开头的暗蓝 |
| 62.2–65.2 | 退出瞳孔、在篝火前急刹；答案珠出来、压扁成气泡（模糊它后面的画面），流式出字，小黄鸭说话、说完眯眼笑；64.8 s = F11 |
| 65.2–68 | 沿 0–1.6 s 的路倒着退回宽景，气泡缩成一粒暖光；66.6 s 起淡入收尾字，67.2 s 起就是 `Ch2Bookend`（`end=true`） |

- 改节奏：镜头和时间点在 `src/ch2camp/model.ts`，动作在 `motion.ts`，问题 / 回答的字在 `question.ts` / `answer.ts`。每样会动的东西在 3.0 s / 64.8 s 都正好是关键帧的样子（`motion.ts` 的 `keyOf`），改的时候要保住这一点。
- props：`hud`、`grain`、`subs`（默认都开）；核对用的 `still: 'static'`（3.0 s 不加动作，和 F0b 的层直接比）、`noHold`（0 s 起就用拆开的第一章，应该和 F0 一样）；`hang`（第 29 轮，默认关，`Ch2Animatic` 里开）：①② 挂在珠上从瞳孔里出来，压扁时 ① 跟着胶囊右头、② 在「延碛」上沿，63.8 / 64.2 s 跳进句尾，64.8 s 仍 = F11。
- 要 `GL=angle`：第一章那几层和第一章同一个后端，第 0 帧才和 F0 逐像素一样。贴图怎么重出见仓库根目录的 README。

## 11. 第二章 · 整章 animatic（`Ch2Animatic`）

第二章（`../docs/ch2_design.md` §9）按章节时间拼成一条：0–6 s、62.2–68 s 挂 `Ch2Camp`，6–62.2 s 用 `<Sequence from={180}>` 套 `Ch2Previz`，同一时刻只挂一条。两处接缝本来就落在预演的暗蓝里（sRGB 7 / 6 / 26），不用再调。帧号 = 章节时间 × 30，和 `Ch2Camp` 一样。

- 自己画的一层：6–62.2 s 九句字幕（关键帧上配过的那几句，表在 `src/ch2animatic/Ch2Animatic.tsx` 的 `SUBS`，样式用 `Ch2Camp` 导出的 `Subtitle`）；左上角一行时间码（时间 · 关键帧 · 段落名 · 2.5D / 3D 白模）
- props：`tc`、`subs`、`grain`（默认开）、`hud`（两条合成自己的开发 HUD，默认关）；`hang`、`silk`、`audio`（默认开）——`hang` / `silk` 是两条合成第 29 轮加的开关（`Ch2Camp` 的 ①② 挂着出瞳孔、`Ch2Previz` 殿堂里的银丝），关掉就是两条合成原来的样子
- `Ch2Camp` 里冻住的第一章本来带着第一章的音轨，animatic 用 `Ch1Mute` 把它静掉
- 临时声音 `public/sfx_ch2.wav`：`scripts/events_ch2.ts` 从两条合成的模型和预演的数据（`public/ch2previz/*.json`）导出每个出声的节拍 → `out/events_ch2.json` → `scripts/sfx_ch2.py` 合成（同 `sfx_ch1.py` 一家：轻的 pad 从 D 小调走到 D 大调，问题 / 回答是片头那段八音盒，49.85–59.2 s 水下整条过低通，19.9–20.0 s 整条静音）。银丝的时间在 `events_ch2.ts` 里照抄了一份（`world8.ts` 要 three，Node 里 import 不了），改 `world8.ts` 的 `SILK_T0` / `SILK_D` 时一起改
- 渲出来的视频里音轨比画面晚 43 ms（AAC 编码垫在前面的 2048 个采样，MP4 里没有剪掉）
- 核对两条合成有没有被动到：`GL=swangle` 渲同一批帧逐像素比。第一章（和 `Ch2Camp` 首尾的第一章）用软件渲染时同一帧会有几种结果，改代码之前也一样，按「重渲几遍里有没有和改前一样的」判

```bash
COMP=Ch2Animatic node scripts/render.mjs out/ch2_animatic.mp4                          # 整章（GL=angle，本机约 3 分钟）
COMP=Ch2Animatic RANGE=1818-1956 node scripts/render.mjs out/ch2_animatic_60.6-65.2s.mp4  # 只渲一段（帧号 = t × 30）
GL=angle FRAMES=90,1587,1944 COMP=Ch2Animatic PROPS='{"tc":false}' node scripts/stills.mjs out/anim   # 单帧
npm run sfx:ch2                                                                         # 改了节拍后重新生成声音
```
