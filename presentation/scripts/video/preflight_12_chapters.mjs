import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import { spawn } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const PRES_ROOT = path.resolve(__dirname, '..', '..');
const DIST_DIR = path.join(PRES_ROOT, 'dist');

const CHAPTER_DURS = [38, 14, 15, 14, 15, 26, 27, 15, 25, 26, 27, 28]; // 270s total

const MIME_MAP = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'application/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.glb': 'model/gltf-binary',
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
  '.gif': 'image/gif',
  '.svg': 'image/svg+xml',
  '.woff': 'font/woff',
  '.woff2': 'font/woff2',
  '.ttf': 'font/ttf',
};

function startServer(rootDir) {
  return new Promise((resolve) => {
    const server = http.createServer((req, res) => {
      let rel = decodeURIComponent((req.url || '/').split('?')[0]);
      if (rel === '/') rel = '/index.html';
      const fp = path.join(rootDir, rel);
      if (!fp.startsWith(rootDir) || !fs.existsSync(fp) || fs.statSync(fp).isDirectory()) {
        res.writeHead(404);
        res.end();
        return;
      }
      res.writeHead(200, { 'Content-Type': MIME_MAP[path.extname(fp).toLowerCase()] || 'application/octet-stream' });
      fs.createReadStream(fp).pipe(res);
    });
    server.listen(0, '127.0.0.1', () => resolve({ server, port: server.address().port }));
  });
}

class CdpClient {
  constructor(wsUrl) {
    this.ws = new WebSocket(wsUrl);
    this.seq = 1;
    this.pending = new Map();
    this.ws.addEventListener('message', (ev) => {
      const msg = JSON.parse(typeof ev.data === 'string' ? ev.data : ev.data.toString());
      if (msg.id && this.pending.has(msg.id)) {
        const { resolve, reject } = this.pending.get(msg.id);
        this.pending.delete(msg.id);
        if (msg.error) reject(new Error(JSON.stringify(msg.error)));
        else resolve(msg.result);
      }
    });
  }
  async ready() {
    if (this.ws.readyState === WebSocket.OPEN) return;
    await new Promise((res, rej) => {
      this.ws.addEventListener('open', res, { once: true });
      this.ws.addEventListener('error', rej, { once: true });
    });
  }
  send(method, params = {}) {
    const id = this.seq++;
    return new Promise((resolve, reject) => {
      this.pending.set(id, { resolve, reject });
      this.ws.send(JSON.stringify({ id, method, params }));
    });
  }
  close() {
    try { this.ws.close(); } catch {}
  }
}

async function main() {
  const outDir = process.argv[2];
  fs.mkdirSync(outDir, { recursive: true });
  const { server, port } = await startServer(DIST_DIR);
  const tmpRoot = path.resolve(PRES_ROOT, '..', 'tmp');
  fs.mkdirSync(tmpRoot, { recursive: true });
  const profileDir = fs.mkdtempSync(path.join(tmpRoot, 'aigeo-pre-'));
  const chromeBin = 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe';

  const proc = spawn(
    chromeBin,
    [
      '--headless=new',
      '--remote-debugging-port=0',
      `--user-data-dir=${profileDir}`,
      '--window-size=1920,1080',
      '--force-device-scale-factor=1',
      '--hide-scrollbars',
      '--enable-webgl',
      '--ignore-gpu-blocklist',
      'about:blank',
    ],
    { stdio: ['ignore', 'pipe', 'pipe'] }
  );

  let cdp = null;
  try {
    const wsUrl = await new Promise((resolve, reject) => {
      let acc = '';
      proc.stderr.on('data', (d) => {
        acc += d.toString();
        const m = acc.match(/DevTools listening on (ws:\/\/[^\r\n]+)/);
        if (m) resolve(m[1]);
      });
      proc.on('exit', (c) => reject(new Error(`Chrome exited ${c}: ${acc}`)));
    });
    const host = new URL(wsUrl).host;
    const targets = await (await fetch(`http://${host}/json/list`)).json();
    cdp = new CdpClient(targets.find((t) => t.type === 'page').webSocketDebuggerUrl);
    await cdp.ready();
    await cdp.send('Page.enable');
    await cdp.send('Runtime.enable');
    await cdp.send('Emulation.setDeviceMetricsOverride', {
      width: 1920,
      height: 1080,
      deviceScaleFactor: 1,
      mobile: false,
    });

    await cdp.send('Page.navigate', {
      url: `http://127.0.0.1:${port}/#video?mode=full&theme=light-tsinghua&frame=0`,
    });
    for (let i = 0; i < 80; i++) {
      const r = await cdp.send('Runtime.evaluate', {
        expression: `Boolean(window.__videoAssetsReady && window.__setVideoFrame)`,
        returnByValue: true,
      });
      if (r?.result?.value === true) break;
      await new Promise((r) => setTimeout(r, 150));
    }
    await new Promise((r) => setTimeout(r, 900));

    let accSec = 0;
    for (let idx = 0; idx < CHAPTER_DURS.length; idx++) {
      const midSec = accSec + CHAPTER_DURS[idx] * 0.65;
      const frame = Math.floor(midSec * 30);
      const startSec = accSec;
      accSec += CHAPTER_DURS[idx];

      await cdp.send('Runtime.evaluate', {
        expression: `window.__setVideoFrame(${frame}); true;`,
      });
      await new Promise((r) => setTimeout(r, 120));

      // Comprehensive overflow audit on ALL text containers!
      const audit = await cdp.send('Runtime.evaluate', {
        expression: `(() => {
          const truncated = [];
          for (const el of document.querySelectorAll('h1, span, div')) {
            const st = getComputedStyle(el);
            if ((st.textOverflow === 'ellipsis' || st.overflowX === 'hidden') && el.children.length === 0) {
              if (el.scrollWidth > el.clientWidth + 2) {
                truncated.push(el.textContent.trim().slice(0, 40));
              }
            }
          }
          return truncated;
        })()`,
        returnByValue: true,
      });
      console.log(`ch_${String(idx).padStart(2, '0')} (f=${frame}): truncated=`, audit?.result?.value);

      const shot = await cdp.send('Page.captureScreenshot', { format: 'jpeg', quality: 94 });
      fs.writeFileSync(
        path.join(outDir, `ch_${String(idx).padStart(2, '0')}.jpg`),
        Buffer.from(shot.data, 'base64')
      );

      // Extra 3-state verification specifically for Task 01 (0°, 45°, 90°)
      if (idx === 1) {
        for (const [tag, frac] of [['0deg', 0.15], ['45deg', 0.56], ['90deg', 0.90]]) {
          const tf = Math.floor((startSec + CHAPTER_DURS[1] * frac) * 30);
          await cdp.send('Runtime.evaluate', { expression: `window.__setVideoFrame(${tf}); true;` });
          await new Promise((r) => setTimeout(r, 100));
          const ts = await cdp.send('Page.captureScreenshot', { format: 'jpeg', quality: 94 });
          fs.writeFileSync(path.join(outDir, `t01_${tag}.jpg`), Buffer.from(ts.data, 'base64'));
        }
      }
    }
  } finally {
    if (cdp) cdp.close();
    try { proc.kill(); } catch {}
    server.close();
    try { fs.rmSync(profileDir, { recursive: true, force: true }); } catch {}
  }
}

main().catch((e) => {
  console.error(e);
  process.exit(1);
});
