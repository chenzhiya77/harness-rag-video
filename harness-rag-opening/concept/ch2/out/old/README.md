# 第二章旧版概念帧

上一级目录 `out/` 只放当前版；这里收着被替换掉的版本，按时间顺序排列。每一轮为什么改，见 [docs/ch2_design.md](../../../../../docs/ch2_design.md) 的「10. 反馈与修改记录」。

| 文件 | 画面 | 在哪一轮被替换 | 现在用的 |
| --- | --- | --- | --- |
| `ch2_F6.jpg` | 第一版 F6 · 0:33 冲出云底（−6°、74° 广角） | 第 3 轮：拆成出云平视、低头俯冲两张 | — |
| `ch2_F6a_v1.jpg` | F6a · 0:30 出云平视（−8°，70° 视角） | 第 7 轮 | `ch2_F6a.jpg`（0:27 云中化鸟） |
| `ch2_F6b_v1.jpg` | F6b · 0:33 低头俯冲（−35°，地平线出画） | 第 7 轮 | `ch2_F6b_bend.jpg`（中间经过月牙泉版） |
| `ch2_F6_curve_v1.png` | 俯仰角 / 高度曲线 | 第 7 轮 | `ch2_F6_curve.png`（26–40 s 镜头曲线） |
| `ch2_F6b_crescent.jpg` | F6b · 0:30 出云 1/9（月牙泉，水面实测约 6%） | 第 11–12 轮：改成河湾 | `ch2_F6b_bend.jpg` |
| `ch2_F6c_crescent.jpg` | F6c · 0:33 3/4 交棒（月牙泉，水面实测约 45%） | 第 11–12 轮：改成河湾 | `ch2_F6c_bend.jpg` |
| `ch2_F8.jpg` | 第一版 F8 · 0:54 莲根殿堂（一节藕里每孔一页 Wiki） | 第 15 轮：改成一叶一藕一页 | `ch2_F8w_v10.jpg`、`ch2_F8a_v9.jpg`、`ch2_F8b_v9.jpg` |
| `ch2_F8a_v8.jpg` | F8a · 0:52 入殿（藕全部闭合，鸟准备啄开） | 第 16 轮：藕原本就切好，水下换成鱼 | `ch2_F8a_v9.jpg` |
| `ch2_F8b_v8.jpg` | F8b · 0:54 开藕（鸟啄断，断面转向镜头） | 第 16 轮 | `ch2_F8b_v9.jpg` |
| `ch2_F8w_v9.jpg`、`ch2_F8w_v9_clean.jpg` | F8w · 0:49.5 入水（远景是低矮远山） | 第 17 轮：远景换成鸣沙山沙脊 + 篝火 | `ch2_F8w_v10.jpg`、`ch2_F8w_v10_clean.jpg` |
| `ch2_F8_curve_v6.svg`、`ch2_F8_layout_v6.svg` | 40–58 s 镜头曲线 / 机位布局（v6：鸟先朝月亮飞，在顶点的 0.2× 慢放里半空掉头约 155°；47.3 镜头离叶 11.4 m）。原图是 PNG（在 git 历史里），这里缩到 2/3、转成 JPEG 包进 SVG | 第 18 轮：顶点改「一弧掠月」 | `ch2_F8_curve.svg`、`ch2_F8_layout.svg` |

旧版对应的脚本：`frames6.py`（F6a、F6b 的 v1）、`curve6.py`（v1 曲线）、`frames7.py`（月牙泉版）、`frames4.py`（第一版 F8）；F8w v9 用 `F8W_V9=1 python3 f9w_base.py 1.333` 去掉鸣沙山重出（输出到 `ch2_concept/out9/`）。v6 的曲线 / 布局图要重出，就检出 v6 的 `m8.py` / `curve8.py` / `layout8.py`（提交 06cec60）再跑。重新渲染时会直接输出到 `out/old/`，不会覆盖当前版。
