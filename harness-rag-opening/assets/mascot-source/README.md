# 开场角色源快照（冻结）

这里是开场鸭/马角色的**源层快照**，用于从主线仓库重新导出 `public/mascot/`。运行层只保留导出结果，源层放这里，两者不要混用。

## 来源

- 仓库：`https://github.com/chenzhiya77/duck-mascot.git`
- 提交：`8bae42a`（2026-10-24，`main`）
- 本机另有同远端克隆 `deer-flow-mascot`（`504ee30`），内容基本一致；快照取自 `duck-mascot`。

## 主线改动

- 2026-10-25：补绘马眼 blink / happy（`assets/horse-head/draw_eye_states.py` 生成），源包只有 normal / surprised；manifest 的 `eyeStates` 增加两态，`horse-upper/motion/rig.py` 按状态出眼层，`scripts/export_mascot.py` 导出四态。原 6 个马头分件未改。
- 2026-10-25：新增 `assets/horse-legs/idle_preview.py` 站立待机预览（8 秒循环，复用现有分件与腿 / 脖子 rig；产物写主线 `harness-rag-opening/out/`，不写快照 `out/`，也不改运行时导出）。

## 内容

```
assets/
  final-duck/       15 个鸭子分件 + 18 张眼态 + manifest/assemble + motion（duckrig/keyframes/opening_preview）
  horse-head/       8 个马头分件（6 源件 + 2 主线补绘眼态） + manifest/assemble/draw_eye_states
  horse-upper/      2 个上半身源件 + placements/assemble + motion（rig/preview/mane）
  horse-saddle/     马鞍源件 + manifest
  horse-legs/       腿/尾的生成与装配脚本（12 个 .py）
out/
  horse-legs/       12 条腿 + 尾巴的生成件 + pieces.json
```

## 未包含

- 组装参考图：`duck-final-*.png`、`horse-upper.png`、`horse-bust.png`、`horse-head*.png`。它们只用于对位/校验，不参与 `export_mascot.py`。
- 源仓的 `public/parts-*`、`src/*-manifest.ts`、`horse-lantern/`：前者供 mascot 仓自己的 Remotion 场景使用，马灯已在主线用 TS 实现。
- `node_modules`、`__pycache__`、渲染产物。

注意：如果要从头重新生成 `out/horse-legs/`（而不是直接使用本快照里的生成件），`assets/horse-legs/gen.py` 会读 `horse-upper/horse-bust.png`；该参考图未纳入本快照，需要从源仓补上。

## 重导出

在 `harness-rag-opening/` 下：

```bash
python scripts/export_mascot.py
# 默认读取 assets/mascot-source/；要改用另一个 duck-mascot 源树：
DUCK_MASCOT=/path/to/duck-mascot python scripts/export_mascot.py
```

导出会覆盖 `public/mascot/` 下的同名 PNG 和 `duck.json` / `horse.json` / `motion.json`。运行时 TS 的修复（例如 `DuckMascot.tsx` 的尾带范围、`canvas.ts` 的尾部映射）在 `src/`，不会被这次导出覆盖。

## 校验

2026-10-24：从本快照运行 `python scripts/export_mascot.py`，输出 62 个文件，与 `public/mascot/` 逐文件校验和一致。
2026-10-25：补 blink / happy 后重导出 65 个文件；原 62 个逐文件校验和不变，新增 `horse_head_eye_surprised.png`、`horse_head_eye_blink.png`、`horse_head_eye_happy.png`。

## 约定

- 这个目录是**冻结快照**；角色美术继续演进时，要么更新快照并记录新提交，要么用 `DUCK_MASCOT` 指向活跃源仓。
- 不要直接手改 `public/mascot/` 后期待跨重导出保留；要改就改这里的源件/参数，再导出。
- 鸭子源件的帽檐裁剪等规则在 `final-duck/manifest.json` 的 `clipPolygon` 里，不在运行层的 `duck.json` 里。
