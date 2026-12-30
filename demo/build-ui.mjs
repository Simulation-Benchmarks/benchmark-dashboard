// Builds the UI into one script and one stylesheet, for make_demo.py:
//   node demo/build-ui.mjs <output folder>
// It uses ui/vite.config.ts and changes nothing in ui/.
import { fileURLToPath } from 'node:url';
import { build } from '../ui/node_modules/vite/dist/node/index.js';

const ui = fileURLToPath(new URL('../ui/', import.meta.url));

await build({
  root: ui,
  configFile: `${ui}vite.config.ts`,
  logLevel: 'warn',
  build: {
    outDir: process.argv[2],
    emptyOutDir: true,
    assetsInlineLimit: () => true,
    cssCodeSplit: false,
    modulePreload: false,
    chunkSizeWarningLimit: 50000,
    rollupOptions: { output: { inlineDynamicImports: true } },
  },
});
