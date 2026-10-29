// Full render: node scripts/render.mjs [out.mp4]   (BUNDLE=out/bundle to reuse a bundle, RANGE=540-720 for a frame range, PROPS='{"hud":false}' input props)
import {bundle} from '@remotion/bundler';
import {renderMedia, selectComposition, openBrowser} from '@remotion/renderer';
import path from 'node:path';
import fs from 'node:fs';
const CHROMIUM = process.env.CHROMIUM ?? (fs.existsSync('/usr/local/bin/chromium') ? '/usr/local/bin/chromium' : null);
import webpackOverride from './webpack-override.mjs';
const out = process.argv[2] || 'out/opening.mp4';
const gl = process.env.GL || 'angle';
const inputProps = JSON.parse(process.env.PROPS || '{}');
let serveUrl = process.env.BUNDLE && fs.existsSync(process.env.BUNDLE) ? path.resolve(process.env.BUNDLE) : null;
if (!serveUrl) serveUrl = await bundle({entryPoint: path.resolve('src/index.ts'), outDir: path.resolve('out/bundle'), webpackOverride});
const browser = await openBrowser('chrome', {browserExecutable: CHROMIUM, chromiumOptions: {gl}});
const composition = await selectComposition({serveUrl, id: process.env.COMP || 'Opening', puppeteerInstance: browser, chromiumOptions: {gl}, inputProps});
const t0 = Date.now();
let last = -1;
await renderMedia({
  composition, serveUrl, codec: 'h264', crf: 19, outputLocation: out, inputProps,
  ...(process.env.RANGE ? {frameRange: process.env.RANGE.split('-').map(Number)} : {}),
  concurrency: Number(process.env.CONC || 1), scale: Number(process.env.SCALE || 1), imageFormat: 'jpeg', jpegQuality: 92, timeoutInMilliseconds: 120000,
  puppeteerInstance: browser, chromiumOptions: {gl}, logLevel: 'error',
  onProgress: ({renderedFrames, encodedFrames, stitchStage}) => {
    if (renderedFrames - last >= 30 || stitchStage === 'muxing') {
      last = renderedFrames;
      const el = (Date.now() - t0) / 1000;
      console.log(`${new Date().toISOString().slice(11, 19)} rendered ${renderedFrames}/${composition.durationInFrames} encoded ${encodedFrames} ${stitchStage} ${el.toFixed(0)}s`);
    }
  },
});
console.log('DONE', out, ((Date.now() - t0) / 1000).toFixed(0) + 's');
await browser.close({silent: true});
process.exit(0);
