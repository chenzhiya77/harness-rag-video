// 第 27 轮：把第一章崖壁上的窟窗、小洞窟的位置导出来（第一章末帧的像素坐标），ch2_concept/camp27_wall.py 照着画营地尺度的崖壁
//   npx tsx scripts/dump_ch1_cliff.ts > ../ch2_concept/ch1_cliff.json
import {MINOR, WINDOWS} from '../src/chapter1/Finale';
const r = (v: number) => Math.round(v * 100) / 100;
console.log(JSON.stringify({
  note: 'chapter 1 last frame (px): cave windows (WINDOWS, [0] = the 九层楼 door), small caves (MINOR); walkways at each row y + 17',
  rows: [686, 754, 822],
  windows: WINDOWS.map((w) => ({x: r(w.x), y: r(w.y), w: r(w.w), h: r(w.h), row: w.row})),
  minor: MINOR.map((w) => ({x: r(w.x), y: r(w.y), w: r(w.w), h: r(w.h)})),
}, null, 1));
