// Bundle once, render many stills. Two modes:
//   frames      FRAMES=30,126 COMP=Ch2Previz SCALE=0.5 GL=swangle node scripts/stills.mjs [outDir]          (第二章预演；默认 out/previz)
//   story time  COMP=Chapter1 RAW=1 node scripts/stills.mjs <outDir> <storyT...>                           (片头 / 第一章)
//               f<frame> = raw frame; RAW=1 → plain seconds (chapter comps have no slow-mo); otherwise story → real via
//               out/timeline.mjs (npx esbuild src/lib/timeline.ts --bundle --format=esm --platform=node --outfile=out/timeline.mjs)
// Common env: BUNDLE (reuse a bundle), SCALE (0.5), FMT (jpeg | png), PROPS (JSON), GL (frames: swangle, story: angle), TIMEOUT (ms, 30000; Ch2Final loads > 30 s)
import {bundle} from '@remotion/bundler';
import {renderStill, selectComposition, openBrowser} from '@remotion/renderer';
import path from 'node:path';
import fs from 'node:fs';
import webpackOverride from './webpack-override.mjs';
const CHROMIUM = process.env.CHROMIUM ?? (fs.existsSync('/usr/local/bin/chromium') ? '/usr/local/bin/chromium' : null);
const [dirArg, ...storyArgs] = process.argv.slice(2);
const frameMode = Boolean(process.env.FRAMES) || storyArgs.length === 0;
const outDir = dirArg || 'out/previz';
fs.mkdirSync(outDir, {recursive: true});
const gl = process.env.GL || (frameMode ? 'swangle' : 'angle');
const fmt = process.env.FMT || 'jpeg';
const ext = fmt === 'jpeg' ? 'jpg' : fmt;
const scale = Number(process.env.SCALE || 0.5);
const inputProps = JSON.parse(process.env.PROPS || '{}');
let serveUrl = process.env.BUNDLE && fs.existsSync(process.env.BUNDLE) ? path.resolve(process.env.BUNDLE) : null;
const tb = Date.now();
if (!serveUrl) {
  const bundleOut = process.env.BUNDLE_OUT || (frameMode ? 'out/bundle_previz' : 'out/bundle');
  serveUrl = await bundle({entryPoint: path.resolve('src/index.ts'), outDir: path.resolve(bundleOut), webpackOverride});
  console.log('bundle', ((Date.now() - tb) / 1000).toFixed(0) + 's');
}
const browser = await openBrowser('chrome', {browserExecutable: CHROMIUM, chromiumOptions: {gl}});
const composition = await selectComposition({serveUrl, id: process.env.COMP || (frameMode ? 'Ch2Previz' : 'Opening'), puppeteerInstance: browser, chromiumOptions: {gl}, inputProps});
let jobs;
if (frameMode) {
  jobs = (process.env.FRAMES || '126').split(',').map(Number).map((f) => ({frame: f, name: `s${String(f).padStart(3, '0')}`, label: f}));
} else {
  // story -> real via the same ramp the composition uses (only needed without RAW / f<frame>)
  const needRamp = !process.env.RAW && storyArgs.some((a) => !a.startsWith('f'));
  const storyToReal = needRamp ? (await import(path.resolve('out/timeline.mjs'))).storyToReal : null;
  jobs = storyArgs.map((a) => {
    const real = a.startsWith('f') ? Number(a.slice(1)) / composition.fps : process.env.RAW ? Number(a) : storyToReal(Number(a));
    return {frame: Math.min(composition.durationInFrames - 1, Math.round(real * composition.fps)), name: `s${a.replace('.', '_')}`, label: a};
  });
}
for (const {frame, name, label} of jobs) {
  const t0 = Date.now();
  const out = path.join(outDir, `${name}.${ext}`);
  await renderStill({composition, serveUrl, frame, output: out, scale, imageFormat: fmt, ...(fmt === 'jpeg' ? {jpegQuality: 88} : {}), puppeteerInstance: browser, chromiumOptions: {gl}, logLevel: 'error', inputProps, timeoutInMilliseconds: Number(process.env.TIMEOUT || 30000)});
  console.log(label, 'frame', frame, out, ((Date.now() - t0) / 1000).toFixed(1) + 's');
}
await browser.close({silent: true});
process.exit(0);
