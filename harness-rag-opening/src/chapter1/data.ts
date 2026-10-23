/**
 * Chapter 1 sample corpus — one example carried through every step:
 * 玄奘 is called 玄奘 / 唐僧 / 三藏法师 in different documents (all six formats mention him);
 * normalisation merges every mention into one entity.
 */
export type DocId = 'pdf' | 'web' | 'scan' | 'ppt' | 'xls' | 'doc';
export type EType = 'P' | 'L' | 'W';
export const TYPE_ZH: Record<EType, string> = {P: '人物', L: '地点', W: '作品'};

export const DOCS: {id: DocId; badge: string; color: string; name: string; w: number; h: number; x: number; y: number; rot: number}[] = [
  {id: 'pdf', badge: 'PDF', color: '#E5534B', name: '玄奘西行.pdf', w: 300, h: 390, x: 960, y: 520, rot: 0},
  {id: 'web', badge: 'WEB', color: '#4C8DF6', name: '西游记 · 百科', w: 360, h: 270, x: 480, y: 470, rot: -5},
  {id: 'scan', badge: 'IMG', color: '#B8925A', name: '三藏法师传（扫描）', w: 270, h: 360, x: 1450, y: 480, rot: 4},
  {id: 'ppt', badge: 'PPT', color: '#E9814A', name: '丝路讲座.pptx', w: 360, h: 203, x: 500, y: 840, rot: 3},
  {id: 'xls', badge: 'XLS', color: '#3FA66B', name: '高僧年表.xlsx', w: 340, h: 230, x: 960, y: 870, rot: -2},
  {id: 'doc', badge: 'DOC', color: '#3D7BE0', name: '取经读书笔记.docx', w: 290, h: 370, x: 1470, y: 860, rot: -4},
];
export const docById = (id: DocId) => DOCS.find((d) => d.id === id)!;

// ---------------------------------------------------------------- the hero document (玄奘西行.pdf, 300×390 page coords)
export type BlockKind = 'H1' | 'H2' | 'P' | 'T' | 'I';
export const HERO_BLOCKS: {kind: BlockKind; label: string; box: [number, number, number, number]; tree: string}[] = [
  {kind: 'H1', label: '标题', box: [16, 24, 268, 34], tree: '玄奘西行'},
  {kind: 'P', label: '段落', box: [16, 64, 268, 46], tree: '玄奘（602—664），唐代高僧，俗姓陈，名祎……'},
  {kind: 'H2', label: '小标题', box: [16, 120, 268, 24], tree: '一、出玉门关'},
  {kind: 'P', label: '段落', box: [16, 148, 268, 38], tree: '出玉门关后，玄奘独行穿越莫贺延碛……'},
  {kind: 'T', label: '表格', box: [16, 190, 268, 54], tree: '行程表：长安 → 凉州 → 瓜州 → 玉门关 → 高昌'},
  {kind: 'H2', label: '小标题', box: [16, 250, 268, 24], tree: '二、归国译经'},
  {kind: 'I', label: '图片', box: [16, 278, 268, 62], tree: '图片：西行路线示意图'},
  {kind: 'P', label: '段落', box: [16, 344, 268, 38], tree: '贞观十九年，玄奘回到长安……'},
];
export const TREE_DEPTH = [0, 1, 1, 2, 2, 1, 2, 2];
/** leaves of the structure tree = the chunks of this document */
export const HERO_CHUNKS = [
  {b: 1, id: '#01', path: '玄奘西行'},
  {b: 3, id: '#02', path: '玄奘西行 › 一、出玉门关'},
  {b: 4, id: '#03', path: '玄奘西行 › 一、出玉门关'},
  {b: 6, id: '#04', path: '玄奘西行 › 二、归国译经'},
  {b: 7, id: '#05', path: '玄奘西行 › 二、归国译经'},
];
/** hero chunk → slot in the extraction row (or -1: flows on with the stream) */
export const HERO_TO_ROW = [0, 3, -1, -1, 7];

// ---------------------------------------------------------------- the extraction row (8 chunks from 6 documents)
export type Ent = {name: string; type: EType; line: number; at: number; ctx?: string};
export type RowChunk = {doc: DocId; id: string; path: string; lines: string[]; ents: Ent[]};
export const ROW: RowChunk[] = [
  {doc: 'pdf', id: '#01', path: '玄奘西行', lines: ['玄奘（602—664），', '唐代高僧，俗姓陈，', '名祎。贞观初年从', '长安出发，西行求法。'], ents: [{name: '玄奘', type: 'P', line: 0, at: 0}, {name: '长安', type: 'L', line: 3, at: 0}]},
  {doc: 'web', id: '#03', path: '西游记 › 人物', lines: ['《西游记》中的唐僧，', '原型就是唐代高僧', '玄奘。'], ents: [{name: '《西游记》', type: 'W', line: 0, at: 0}, {name: '唐僧', type: 'P', line: 0, at: 7}, {name: '玄奘', type: 'P', line: 2, at: 0}]},
  {doc: 'scan', id: '#07', path: '三藏法师传 › 卷一', lines: ['三藏法师独涉', '莫贺延碛，长八百', '余里，古曰沙河。'], ents: [{name: '三藏法师', type: 'P', line: 0, at: 0, ctx: '唐'}, {name: '莫贺延碛', type: 'L', line: 1, at: 0}, {name: '沙河', type: 'L', line: 2, at: 5}]},
  {doc: 'pdf', id: '#02', path: '玄奘西行 › 一、出玉门关', lines: ['出玉门关后，玄奘', '独行穿越莫贺延碛，', '四夜五日滴水未进。'], ents: [{name: '玉门关', type: 'L', line: 0, at: 1}, {name: '玄奘', type: 'P', line: 0, at: 6}, {name: '莫贺延碛', type: 'L', line: 1, at: 4}]},
  {doc: 'doc', id: '#04', path: '读书笔记 › 高昌', lines: ['唐僧途经高昌，', '高昌王麴文泰挽留', '不成，二人结为兄弟。'], ents: [{name: '唐僧', type: 'P', line: 0, at: 0}, {name: '高昌', type: 'L', line: 0, at: 4}, {name: '麴文泰', type: 'P', line: 1, at: 3}]},
  {doc: 'xls', id: '#02', path: '高僧年表 › 第 3 行', lines: ['玄奘｜602—664', '唐｜译《心经》'], ents: [{name: '玄奘', type: 'P', line: 0, at: 0}, {name: '《心经》', type: 'W', line: 1, at: 3}]},
  {doc: 'ppt', id: '#06', path: '丝路讲座 › 译经', lines: ['《心经》：', '唐三藏法师', '玄奘译。'], ents: [{name: '《心经》', type: 'W', line: 0, at: 0}, {name: '三藏法师', type: 'P', line: 1, at: 1, ctx: '唐'}, {name: '玄奘', type: 'P', line: 2, at: 0}]},
  {doc: 'pdf', id: '#05', path: '玄奘西行 › 二、归国译经', lines: ['贞观十九年，玄奘', '回到长安，译经75部、', '1335卷，口述', '《大唐西域记》。'], ents: [{name: '玄奘', type: 'P', line: 0, at: 6}, {name: '长安', type: 'L', line: 1, at: 2}, {name: '《大唐西域记》', type: 'W', line: 3, at: 0}]},
];
export const ROW_CARD = {w: 210, h: 224, y: 900, cx: 3610, gap: 228};
export const rowX = (i: number) => ROW_CARD.cx + (i - 3.5) * ROW_CARD.gap;

/** every mention = one token; home = where it settles in the sky after extraction */
export const TOKENS: {c: number; e: number; home: [number, number]}[] = [
  {c: 0, e: 0, home: [2770, 470]},
  {c: 0, e: 1, home: [3000, 760]}, // 长安: kept clear of the far 玉门关 (left edge in S3)
  {c: 1, e: 0, home: [2990, 420]},
  {c: 1, e: 1, home: [3070, 560]},
  {c: 1, e: 2, home: [3140, 440]},
  {c: 2, e: 0, home: [3250, 315]},
  {c: 2, e: 1, home: [3340, 535]},
  {c: 2, e: 2, home: [3215, 655]},
  {c: 3, e: 0, home: [3460, 390]},
  {c: 3, e: 1, home: [3560, 610]},
  {c: 3, e: 2, home: [3540, 265]},
  {c: 4, e: 0, home: [3705, 345]},
  {c: 4, e: 1, home: [3790, 520]},
  {c: 4, e: 2, home: [3690, 655]},
  {c: 5, e: 0, home: [3930, 410]},
  {c: 5, e: 1, home: [4010, 600]},
  {c: 6, e: 0, home: [4140, 320]},
  {c: 6, e: 1, home: [4245, 495]},
  {c: 6, e: 2, home: [4150, 655]},
  {c: 7, e: 0, home: [4360, 420]},
  {c: 7, e: 1, home: [4465, 590]},
  {c: 7, e: 2, home: [4390, 295]},
];
export const tokName = (k: number) => ROW[TOKENS[k].c].ents[TOKENS[k].e].name;
export const tokType = (k: number) => ROW[TOKENS[k].c].ents[TOKENS[k].e].type;

// ---------------------------------------------------------------- normalisation plan
export type Entity = {name: string; type: EType; pos: [number, number]; members: number[]; aliases?: number[]; mode: 'hero' | 'bg'; bg?: number};
export const ENTITIES: Entity[] = [
  {name: '玄奘', type: 'P', pos: [3300, 450], members: [0, 4, 9, 14, 18, 19], aliases: [3, 11, 5, 17], mode: 'hero'},
  {name: '长安', type: 'L', pos: [2860, 330], members: [1, 20], mode: 'bg', bg: 0},
  {name: '莫贺延碛', type: 'L', pos: [3590, 275], members: [6, 10], aliases: [7], mode: 'bg', bg: 1},
  {name: '《心经》', type: 'W', pos: [4160, 480], members: [15, 16], mode: 'bg', bg: 2},
  {name: '《大唐西域记》', type: 'W', pos: [2850, 565], members: [21], mode: 'bg', bg: 3},
  {name: '玉门关', type: 'L', pos: [3075, 250], members: [8], mode: 'bg', bg: 4},
  {name: '高昌', type: 'L', pos: [3830, 560], members: [12], mode: 'bg', bg: 5},
  {name: '《西游记》', type: 'W', pos: [3030, 625], members: [2], mode: 'bg', bg: 6},
  {name: '麴文泰', type: 'P', pos: [3990, 685], members: [13], mode: 'bg', bg: 7},
];
export const HERO_E = 0;
/** the 玉门关 mention (PDF #02) — its emergence makes the far fort flash */
export const YUMEN_K = 8;
export const entityOf = (k: number) => ENTITIES.findIndex((e) => e.members.includes(k) || (e.aliases ?? []).includes(k));

// ---------------------------------------------------------------- the wiki page for 玄奘
/** chunks linked to 玄奘 (all 8, RING index = row index) → ring slot angle (deg) around the entity.
 *  PDF #02 (row 3, footnote ③) sits low-right, nearest the page, so the provenance line stays short. */
export const RING = [
  {row: 0, ang: 292.5},
  {row: 1, ang: 337.5},
  {row: 2, ang: 22.5},
  {row: 3, ang: 67.5},
  {row: 4, ang: 112.5},
  {row: 5, ang: 157.5},
  {row: 6, ang: 202.5},
  {row: 7, ang: 247.5},
];
export type Run = {t?: string; fn?: number; src?: number[]};
/** summary runs; src = RING indices the sentence is distilled from; fn = footnote number */
export const WIKI_RUNS: Run[] = [
  {t: '玄奘（602—664），唐代高僧，俗姓陈，名祎', src: [0]},
  {fn: 1},
  {t: '，即《西游记》中唐僧的原型', src: [1]},
  {fn: 2},
  {t: '。贞观初年自长安西行求法', src: [0]},
  {fn: 1},
  {t: '，出玉门关后独行穿越莫贺延碛，四夜五日滴水未进', src: [3]},
  {fn: 3},
  {t: '；莫贺延碛古称沙河，长八百余里', src: [2]},
  {fn: 4},
  {t: '。途经高昌，与高昌王麴文泰结为兄弟', src: [4]},
  {fn: 5},
  {t: '。贞观十九年回到长安，主持译经 75 部、1335 卷，并口述《大唐西域记》', src: [7]},
  {fn: 6},
  {t: '；通行本《心经》即出自他的译笔', src: [6, 5]},
  {fn: 7},
  {fn: 8},
  {t: '。'},
];
/** footnote number → RING index */
export const FOOTNOTE_SRC: Record<number, number> = {1: 0, 2: 1, 3: 3, 4: 2, 5: 4, 6: 7, 7: 6, 8: 5};
/** the provenance demo: footnote ③ → PDF #02 › 一、出玉门关 */
export const PROV_FN = 3;
export const PROV_RUN = 6;
export const WIKI_RELATED = ['长安', '玉门关', '莫贺延碛', '高昌', '麴文泰', '《大唐西域记》', '《西游记》', '《心经》'];
export const WIKI_PAGE = {x: 3420, y: 110, w: 640, h: 770};

/** other entity pages for the closing constellation */
export const MORE_PAGES = ['长安', '玉门关', '莫贺延碛', '高昌', '麴文泰', '《大唐西域记》', '《西游记》', '《心经》', '敦煌', '那烂陀寺', '戒贤', '凉州', '瓜州', '辩机', '唐太宗', '义净', '龟兹', '于阗', '莫高窟', '阳关', '天竺', '五烽', '大雁塔', '慈恩寺', '法显', '丝绸之路', '河西走廊', '伊吾', '疏勒', '碎叶', '楼兰', '般若', '译场', '贞观', '佛经', '实叉难陀'];
