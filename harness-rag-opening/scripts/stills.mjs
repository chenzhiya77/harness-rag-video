// Stills: FRAMES=30,126 COMP=Ch2Previz SCALE=0.5 GL=swangle node scripts/stills.mjs outdir
import {bundle} from '@remotion/bundler';
import {renderStill, selectComposition, openBrowser} from '@remotion/renderer';
import path from 'node:path';
import fs from 'node:fs';
import webpackOverride from './webpack-override.mjs';
const CHROMIUM = process.env.CHROMIUM ?? (fs.existsSync('/usr/local/bin/chromium') ? '/usr/local/bin/chromium' : null);
const outDir = process.argv[2] || 'out/previz';
fs.mkdirSync(outDir, {recursive: true});
const gl = process.env.GL || 'swangle';
const frames = (process.env.FRAMES || '126').split(',').map(Number);
let serveUrl = process.env.BUNDLE && fs.existsSync(process.env.BUNDLE) ? path.resolve(process.env.BUNDLE) : null;
const tb = Date.now();
if (!serveUrl) serveUrl = await bundle({entryPoint: path.resolve('src/index.ts'), outDir: path.resolve('out/bundle_previz'), webpackOverride});
console.log('bundle', ((Date.now() - tb) / 1000).toFixed(0) + 's');
const browser = await openBrowser('chrome', {browserExecutable: CHROMIUM, chromiumOptions: {gl}});
const composition = await selectComposition({serveUrl, id: process.env.COMP || 'Ch2Previz', puppeteerInstance: browser, chromiumOptions: {gl}, inputProps: JSON.parse(process.env.PROPS || '{}')});
for (const f of frames) {
  const t0 = Date.now();
  const out = path.join(outDir, `s${String(f).padStart(3, '0')}.${process.env.FMT || 'jpeg'}`.replace('.jpeg', '.jpg'));
  await renderStill({composition, serveUrl, frame: f, output: out, scale: Number(process.env.SCALE || 0.5), imageFormat: process.env.FMT || 'jpeg', ...((process.env.FMT || 'jpeg') === 'jpeg' ? {jpegQuality: 88} : {}), puppeteerInstance: browser, chromiumOptions: {gl}, logLevel: 'error', inputProps: JSON.parse(process.env.PROPS || '{}')});
  console.log(f, out, ((Date.now() - t0) / 1000).toFixed(1) + 's');
}
await browser.close({silent: true});
process.exit(0);
