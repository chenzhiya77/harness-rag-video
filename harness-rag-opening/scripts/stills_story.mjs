// Bundle once, render many stills (story-time aware). Usage: node scripts/stills.mjs <outDir> <storyT...>
import {bundle} from '@remotion/bundler';
import {renderStill, selectComposition, openBrowser} from '@remotion/renderer';
import path from 'node:path';
import fs from 'node:fs';
const CHROMIUM = process.env.CHROMIUM ?? (fs.existsSync('/usr/local/bin/chromium') ? '/usr/local/bin/chromium' : null);

const webpackOverride = (config) => {
  const rules = (config.module?.rules ?? []).map((rule) => {
    if (!rule || !Array.isArray(rule.use)) return rule;
    return {
      ...rule,
      use: rule.use.map((u) =>
        u && typeof u === 'object' && String(u.loader).includes('esbuild-loader')
          ? {...u, options: {...u.options, tsconfigRaw: {compilerOptions: {jsx: 'react-jsx'}}}}
          : u,
      ),
    };
  });
  return {...config, module: {...config.module, rules}};
};

const [outDir, ...args] = process.argv.slice(2);
const scale = Number(process.env.SCALE ?? 0.5);
fs.mkdirSync(outDir, {recursive: true});
let serveUrl = process.env.BUNDLE;
if (!serveUrl || !fs.existsSync(serveUrl)) {
  serveUrl = await bundle({entryPoint: path.resolve('src/index.ts'), webpackOverride, outDir: path.resolve(process.env.BUNDLE_OUT || 'out/bundle')});
}
const browser = await openBrowser('chrome', {browserExecutable: CHROMIUM, chromiumOptions: {gl: 'angle'}});
const inputProps = process.env.PROPS ? JSON.parse(process.env.PROPS) : {};
const comp = await selectComposition({serveUrl, id: process.env.COMP || 'Opening', inputProps, puppeteerInstance: browser, chromiumOptions: {gl: 'angle'}});
// story -> real via the same ramp the composition uses
const {storyToReal} = await import(path.resolve('out/timeline.mjs'));
for (const a of args) {
  // f<frame> = raw frame; RAW=1 → plain seconds (chapter comps have no slow-mo)
  const real = a.startsWith('f') ? Number(a.slice(1)) / comp.fps : process.env.RAW ? Number(a) : storyToReal(Number(a));
  const frame = Math.min(comp.durationInFrames - 1, Math.round(real * comp.fps));
  const file = path.join(outDir, `s${a.replace('.', '_')}.jpg`);
  const t0 = Date.now();
  await renderStill({composition: comp, serveUrl, output: file, frame, inputProps, imageFormat: 'jpeg', jpegQuality: 88, scale, puppeteerInstance: browser, chromiumOptions: {gl: 'angle'}});
  console.log(a, 'frame', frame, `${Date.now() - t0}ms`, file);
}
await browser.close({silent: true});
process.exit(0);
