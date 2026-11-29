import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const PRES_ROOT = path.resolve(__dirname, '..');
const REPO_ROOT = path.resolve(PRES_ROOT, '..');
const DIST_DIR = path.join(PRES_ROOT, 'dist');
const PUBLIC_DIR = path.join(PRES_ROOT, 'public');
const OUT_DIR = path.join(REPO_ROOT, 'showcase');
const OUT_HTML = path.join(OUT_DIR, 'AI_Geometry_Interactive_Showcase.html');

const MIME_MAP = {
  '.glb': 'model/gltf-binary',
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
  '.jpeg': 'image/jpeg',
  '.svg': 'image/svg+xml',
  '.woff2': 'font/woff2',
};

function collectPublicAssets(dir, baseDir = dir, result = {}) {
  if (!fs.existsSync(dir)) return result;
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) {
      collectPublicAssets(full, baseDir, result);
    } else {
      const ext = path.extname(entry.name).toLowerCase();
      const mime = MIME_MAP[ext] || 'application/octet-stream';
      const relKey = path.relative(baseDir, full).split(path.sep).join('/');
      const b64 = fs.readFileSync(full).toString('base64');
      result[relKey] = `data:${mime};base64,${b64}`;
    }
  }
  return result;
}

function buildStandaloneHtml() {
  const assetsDir = path.join(DIST_DIR, 'assets');
  if (!fs.existsSync(assetsDir)) {
    throw new Error(`Missing ${assetsDir}. Run "npm run build" first.`);
  }

  const assetFiles = fs.readdirSync(assetsDir);
  const cssFile = assetFiles.find((f) => f.endsWith('.css'));
  const jsFile = assetFiles.find((f) => f.endsWith('.js'));
  if (!cssFile || !jsFile) {
    throw new Error(`Expected .css and .js in ${assetsDir}, found: ${assetFiles.join(', ')}`);
  }

  // 1. Inline KaTeX .woff2 fonts into CSS and drop legacy .woff/.ttf fallbacks
  let cssText = fs.readFileSync(path.join(assetsDir, cssFile), 'utf8');
  cssText = cssText.replace(
    /url\((['"]?)(?:\.\/|\.\.\/assets\/)?([^)'"]+\.woff2)\1\)\s*format\((['"]?)woff2\3\)(?:\s*,\s*url\([^)]+\.woff['"]?\)\s*format\(['"]?woff['"]?\))?(?:\s*,\s*url\([^)]+\.ttf['"]?\)\s*format\(['"]?truetype['"]?\))?/g,
    (match, _q, fileName) => {
      const woff2Path = path.join(assetsDir, path.basename(fileName));
      if (!fs.existsSync(woff2Path)) return match;
      const b64 = fs.readFileSync(woff2Path).toString('base64');
      return `url("data:font/woff2;base64,${b64}") format("woff2")`;
    }
  );

  // 2. Collect all 3D .glb meshes and brand images as embedded data URIs
  const inlineAssets = collectPublicAssets(PUBLIC_DIR);

  // 3. Read JS bundle and escape any literal "</script" sequence
  const rawJs = fs.readFileSync(path.join(assetsDir, jsFile), 'utf8');
  const safeJs = rawJs.replace(/<\/script/gi, '<\\/script');

  const html = `<!doctype html>
<html lang="zh-CN">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <title>AI-Geometry · 交互式三维几何演示展厅（13页3D幻灯片 + 10题动态演算台）</title>
    <style>${cssText}</style>
  </head>
  <body style="margin:0;padding:0;background:#0B0D17;overflow:hidden;">
    <div id="root"></div>
    <script>window.__INLINE_ASSETS__ = ${JSON.stringify(inlineAssets)};</script>
    <script type="module">${safeJs}</script>
  </body>
</html>
`;

  fs.mkdirSync(OUT_DIR, { recursive: true });
  fs.writeFileSync(OUT_HTML, html, 'utf8');
  const mb = (fs.statSync(OUT_HTML).size / 1024 / 1024).toFixed(2);
  console.log(`[build_single_html] Built standalone interactive HTML: ${OUT_HTML} (${mb} MB, ${Object.keys(inlineAssets).length} embedded assets)`);
}

buildStandaloneHtml();
