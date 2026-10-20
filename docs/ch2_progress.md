# 第二章「一问到底」进度记录（第 17 轮）

> 规则：动工前先把目标写进本文件并推送；每完成一步就更新状态并推送。
> 沙盒随时可能重置——只有推到 GitHub 的才算保存（/tmp 缓存、未提交的文件都会丢）。

## 接手（2026-10-20 新会话）

- 代码起点是 af95f10。HEAD 2bba6b0 和它之前的 3064cf9 只加了 `docs/chat-archive/` 归档和进度更正，没有代码。
- af95f10 之后在沙盒里做的调色已丢失（下面 ⚠️ 那条），要先重做，不能以为仓库里已有。
- docs/ch2_design.md 还停在第 16 轮：第 92 行仍是旧句，反馈记录止于第 16 轮，不能当最新计划。
- 接手后按下面「进度」的顺序做，每完成一步就勾掉并推送。

## 本轮目标（用户第 17 轮决定）

1. F8w 只重画远景：加鸣沙山沙脊 + 篝火（前景、鸟、水下半边都不动）
2. 入水点移到离镜头 ≈3.4 m（同一视线方向；鸟 ≈12% 画宽，和已定的 F8w 一致）
3. 改断面措辞：§4「51.5–52.5」行的「断面从一条窄椭圆慢慢转成正圆」→
   「由远及近、从正对转到斜看（F8a 5% 画高、长宽比 0.93 → F8b 39%、斜 38°、0.79），斜着才看得出「西行」滑出来」
4. previz：「玄奘」改成 1.05 m 立叶；潭心挖深到 −4.6 m
5. 写回 Notion §4 / §8 / §9 / §10（第 17 轮记录）/ §11 / §12 和 docs/ch2_design.md；脚本、图片提交推送

## 进度

- [x] 沙盒重置后恢复：仓库 reset 到 a8d40bb；m8 / sketch8 / curve8 / layout8 + tools8 由历史重放恢复，
      重出的曲线图、布局图和第 16 轮版本逐字节一致（提交 f306426）
- [x] 目标 2：m8.py 入水点 `E_D = 3.4` → E ≈ (−3.53, −4.04, 0)；鱼的 50.20 关键帧改为 (−3.90, −2.50, −1.70)
  - 核对：49.5 入水点在屏幕 (850, 442)，鸟占画宽 12.2%（原 1.7 m 时 24%）
  - 俯冲路径 10.1 m，入水 ≈11.5 m/s；水下鱼速 2.4–4.0 m/s；50.0 鱼 7.1%；51.0 起接 F8a，不变
- [x] 接手恢复：gh 登录 → 仓库 reset 到 origin/main（9207e39）→ 已核对 af95f10..HEAD 只改了 docs/，无代码差异
- [ ] 目标 1：F8w v10 远景 ← 进行中
  - 做法：用 previz 地形（terrain_h.bin）从 F8w 机位算沙脊环境图，接进 air9 天空（可选开关，不影响其他帧）
  - 数据：月亮正下方脊线 12.2°（月亮 15°、月盘 4.7°，下缘离脊 ≈0.5°）；篝火方位 −4.9°、仰角 14.4°，正落在脊线上；
    左侧脊顶 ≈18°（方位 −24°），右侧降到 4–5°，画面最左、最右是缺口
  - 输出：ch2_F8w_v10.jpg / ch2_F8w_v10_clean.jpg；v9 移到 out/old/
  - 已写好：ch2_concept/dune10.py（沙脊环境图 + 篝火 + 烟）；air9.py 加可选参数 `dune=`（默认不开，其他帧不受影响）
  - 下一步：调色（沙脊暗面、月光面、脊线亮边）→ f9w_base.py 接上 dune10 → 1.0 出图
  - ⚠️ af95f10 已推送之后的调色改动未提交、已丢失：air9.py 加 `tree_profile(..., hills=)` 并把岸边改 30 m；
    dune10.py 的 `SAND_AMB` 提到 `#3A4268` 并调环境光；预览在 running 状态被取消。仓库仍是旧版（`#2A3054`、
    无 `hills=` 参数）；重放命令见 `docs/chat-archive/2026-10-17_2026-10-20/notion_chat_final_segment.md` seq 13512 / 13526
  - [x] 1a 重做丢失的改动：air9 `tree_profile(..., hills=)`、有沙脊时去掉低矮远山、岸边 30 m（seq 13512）；
        dune10 `SAND_AMB` → `#3A4268`、`k_amb` / `k_moon` / `k_crest`、滑落纹、近脊亮脚下暗（seq 13526）
        ✅ 已重做并推送；另加预览工具 `tools8/band10.py`（只渲远景带：`PYTHONPATH=. python3 tools8/band10.py SS TAG Y0 Y1 [k=v]`，TAG=v9 为无沙脊对照）
  - [ ] 1b 远景带 1.0 预览并调色：沙脊暗面、月光面、脊线亮边、篝火
  - [ ] 1c f9w_base.py 接 dune10 → 出图 ch2_F8w_v10.jpg / ch2_F8w_v10_clean.jpg；v9 移到 out/old/
- [ ] 目标 4：previz 立叶 + 潭心挖深
- [ ] 重出 curve8 / layout8（缩略图换 F8w v10，⚠ 注释改成已解决）
- [ ] 目标 3 + 5：docs/ch2_design.md、Notion 设计页
- [ ] 最终提交推送

## 沙盒重置后怎么恢复

- gh：`~/.local/bin/gh`（设备码登录 chenzhiya77）→ `gh auth setup-git`
- 仓库：`cd /data && git init -b main && git remote add origin https://github.com/chenzhiya77/harness-rag-video.git && git fetch && git reset --hard origin/main`
- F8w 缓存：`cd ch2_concept && python3 f9w_base.py 1.0`（水下半边 ≈30 s）
