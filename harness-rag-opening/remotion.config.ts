import fs from 'node:fs';
import path from 'node:path';
import {Config} from '@remotion/cli/config';

// The sandbox ships TypeScript 7 (native), which has no JS API.
// Remotion's esbuild-loader tries typescript.sys.readFile -> give it a raw tsconfig instead.
Config.overrideWebpackConfig((config) => {
  const rules = (config.module?.rules ?? []).map((rule: any) => {
    if (!rule || !Array.isArray(rule.use)) return rule;
    return {
      ...rule,
      use: rule.use.map((u: any) =>
        u && typeof u === 'object' && String(u.loader).includes('esbuild-loader')
          ? {...u, options: {...u.options, tsconfigRaw: {compilerOptions: {jsx: 'react-jsx'}}}}
          : u,
      ),
    };
  });
  // three.js lives in vendor/ (kept out of the shared node_modules)
  const alias = {...(config.resolve?.alias as object), three: path.resolve(process.cwd(), 'vendor/node_modules/three')};
  return {...config, module: {...config.module, rules}, resolve: {...config.resolve, alias}};
});
// pin a system Chromium only if present (sandbox); otherwise Remotion downloads its own headless shell
if (fs.existsSync('/usr/local/bin/chromium')) Config.setBrowserExecutable('/usr/local/bin/chromium');
Config.setChromiumOpenGlRenderer('angle');
Config.setVideoImageFormat('jpeg');
Config.setJpegQuality(92);
