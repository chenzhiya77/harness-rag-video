import path from 'node:path';
export default (config) => {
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
  // three.js lives in vendor/ (kept out of the shared node_modules)
  const alias = {...(config.resolve?.alias ?? {}), three: path.resolve(process.cwd(), 'vendor/node_modules/three')};
  return {...config, module: {...config.module, rules}, resolve: {...config.resolve, alias}};
};
