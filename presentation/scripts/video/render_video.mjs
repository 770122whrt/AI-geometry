import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import { spawn } from 'node:child_process';
import { once } from 'node:events';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const PRES_ROOT = path.resolve(__dirname, '..', '..');
const DIST_DIR = path.join(PRES_ROOT, 'dist');

const MIME_MAP = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'application/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.glb': 'model/gltf-binary',
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
  '.jpeg': 'image/jpeg',
  '.gif': 'image/gif',
  '.svg': 'image/svg+xml',
  '.woff': 'font/woff',
  '.woff2': 'font/woff2',
  '.ttf': 'font/ttf',
};

function parseArgs() {
  const args = process.argv.slice(2);
  const out = {
    mode: 'sample',
    theme: 'dark-hud',
    audio: '',
    output: '',
    startFrame: 0,
    endFrame: -1,
    fps: 30,
    workers: 4,
  };
  for (let i = 0; i < args.length; i++) {
    const k = args[i];
    const v = args[i + 1];
    if (k === '--mode') out.mode = v;
    else if (k === '--theme') out.theme = v;
    else if (k === '--audio') out.audio = v;
    else if (k === '--output') out.output = v;
    else if (k === '--start-frame') out.startFrame = parseInt(v, 10);
    else if (k === '--end-frame') out.endFrame = parseInt(v, 10);
    else if (k === '--workers') out.workers = Math.max(1, parseInt(v, 10));
  }
  return out;
}

function findBrowserBinary() {
  const candidates = [
    'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe',
    'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe',
    'C:\\Program Files\\Microsoft\\Edge\\Application\\msedge.exe',
  ];
  for (const c of candidates) {
    if (fs.existsSync(c)) return c;
  }
  throw new Error('No local Chrome/Edge binary found for headless WebGL rendering.');
}

function startStaticServer(rootDir) {
  return new Promise((resolve, reject) => {
    const server = http.createServer((req, res) => {
      const cleanUrl = (req.url || '/').split('?')[0];
      let rel = decodeURIComponent(cleanUrl);
      if (rel === '/') rel = '/index.html';
      const filePath = path.join(rootDir, rel);
      if (!filePath.startsWith(rootDir) || !fs.existsSync(filePath) || fs.statSync(filePath).isDirectory()) {
        res.writeHead(404);
        res.end('Not found');
        return;
      }
      const ext = path.extname(filePath).toLowerCase();
      res.writeHead(200, {
        'Content-Type': MIME_MAP[ext] || 'application/octet-stream',
        'Cache-Control': 'public, max-age=3600',
      });
      fs.createReadStream(filePath).pipe(res);
    });
    server.on('error', reject);
    server.listen(0, '127.0.0.1', () => {
      const addr = server.address();
      resolve({ server, port: addr.port });
    });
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
    await new Promise((resolve, reject) => {
      this.ws.addEventListener('open', resolve, { once: true });
      this.ws.addEventListener('error', reject, { once: true });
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
    try {
      this.ws.close();
    } catch {
      // ignore
    }
  }
}

async function launchHeadlessChrome(browserBin, profileDir) {
  const proc = spawn(
    browserBin,
    [
      '--headless=new',
      '--remote-debugging-port=0',
      `--user-data-dir=${profileDir}`,
      '--window-size=1920,1080',
      '--force-device-scale-factor=1',
      '--hide-scrollbars',
      '--mute-audio',
      '--no-first-run',
      '--no-default-browser-check',
      '--disable-background-timer-throttling',
      '--disable-renderer-backgrounding',
      '--disable-backgrounding-occluded-windows',
      '--enable-webgl',
      '--ignore-gpu-blocklist',
      'about:blank',
    ],
    { stdio: ['ignore', 'pipe', 'pipe'] }
  );

  const wsEndpoint = await new Promise((resolve, reject) => {
    let stderrAcc = '';
    const timer = setTimeout(() => {
      reject(new Error(`Timed out waiting for Chrome DevTools WS. stderr=${stderrAcc}`));
    }, 15000);

    proc.stderr.on('data', (chunk) => {
      stderrAcc += chunk.toString();
      const m = stderrAcc.match(/DevTools listening on (ws:\/\/[^\r\n]+)/);
      if (m) {
        clearTimeout(timer);
        resolve(m[1]);
      }
    });
    proc.on('exit', (code) => {
      clearTimeout(timer);
      reject(new Error(`Chrome exited prematurely with code ${code}: ${stderrAcc}`));
    });
  });

  return { proc, browserWsUrl: wsEndpoint };
}

async function createReadyWorkerPage(httpHost, baseUrl) {
  const putRes = await fetch(`http://${httpHost}/json/new?${encodeURIComponent(baseUrl)}`, {
    method: 'PUT',
  });
  const targetInfo = await putRes.json();
  const cdp = new CdpClient(targetInfo.webSocketDebuggerUrl);
  await cdp.ready();

  await cdp.send('Page.enable');
  await cdp.send('Runtime.enable');
  await cdp.send('Emulation.setDeviceMetricsOverride', {
    width: 1920,
    height: 1080,
    deviceScaleFactor: 1,
    mobile: false,
  });

  for (let retry = 0; retry < 80; retry++) {
    const check = await cdp.send('Runtime.evaluate', {
      expression: `Boolean(window.__videoAssetsReady && window.__setVideoFrame)`,
      returnByValue: true,
    });
    if (check?.result?.value === true) break;
    await new Promise((r) => setTimeout(r, 150));
  }
  await new Promise((r) => setTimeout(r, 650));
  return cdp;
}

async function captureFrameBuffer(cdp, f) {
  await cdp.send('Runtime.evaluate', {
    expression: `window.__setVideoFrame(${f}); true;`,
  });
  const shot = await cdp.send('Page.captureScreenshot', {
    format: 'jpeg',
    quality: 96,
    optimizeForSpeed: true,
  });
  return Buffer.from(shot.data, 'base64');
}

async function main() {
  const cfg = parseArgs();
  if (!cfg.output) throw new Error('--output is required');
  fs.mkdirSync(path.dirname(path.resolve(cfg.output)), { recursive: true });

  const { server, port } = await startStaticServer(DIST_DIR);
  const workspaceTmp = path.resolve(PRES_ROOT, '..', 'tmp');
  fs.mkdirSync(workspaceTmp, { recursive: true });
  const profileDir = fs.mkdtempSync(path.join(workspaceTmp, 'aigeo-vid-'));
  const browserBin = findBrowserBinary();

  let chromeProc = null;
  const workerClients = [];

  try {
    const launched = await launchHeadlessChrome(browserBin, profileDir);
    chromeProc = launched.proc;
    const httpHost = new URL(launched.browserWsUrl).host;
    const baseUrl = `http://127.0.0.1:${port}/#video?mode=${cfg.mode}&theme=${cfg.theme}&frame=${cfg.startFrame}`;

    console.log(`[render] Initializing ${cfg.workers} parallel WebGL worker pages...`);
    for (let w = 0; w < cfg.workers; w++) {
      const client = await createReadyWorkerPage(httpHost, baseUrl);
      workerClients.push(client);
    }

    const totalRes = await workerClients[0].send('Runtime.evaluate', {
      expression: `window.__videoTotalFrames || 600`,
      returnByValue: true,
    });
    const totalFrames = Number(totalRes?.result?.value || 600);
    const startF = cfg.startFrame;
    const endF = cfg.endFrame >= 0 ? Math.min(totalFrames - 1, cfg.endFrame) : totalFrames - 1;
    const frameCount = endF - startF + 1;
    const startSec = startF / cfg.fps;
    const durSec = frameCount / cfg.fps;

    console.log(`[render] Rendering frames ${startF}..${endF} (${frameCount} frames, ${durSec.toFixed(1)}s) with ${cfg.workers} workers -> ${cfg.output}`);

    const ffArgs = [
      '-y',
      '-f',
      'image2pipe',
      '-vcodec',
      'mjpeg',
      '-framerate',
      String(cfg.fps),
      '-i',
      '-',
    ];
    if (cfg.audio && fs.existsSync(cfg.audio)) {
      ffArgs.push('-ss', startSec.toFixed(3), '-t', durSec.toFixed(3), '-i', cfg.audio);
    }
    ffArgs.push(
      '-c:v',
      'libx264',
      '-preset',
      'fast',
      '-crf',
      '15',
      '-pix_fmt',
      'yuv420p'
    );
    if (cfg.audio && fs.existsSync(cfg.audio)) {
      ffArgs.push('-c:a', 'aac', '-b:a', '192k', '-shortest');
    }
    ffArgs.push('-movflags', '+faststart', path.resolve(cfg.output));

    const ff = spawn('ffmpeg', ffArgs, { stdio: ['pipe', 'ignore', 'pipe'] });
    let ffErr = '';
    ff.stderr.on('data', (d) => {
      ffErr += d.toString();
    });

    const t0 = Date.now();
    const W = workerClients.length;

    // Render in ordered batches of W frames in parallel, piping strictly in order!
    for (let batchStart = startF; batchStart <= endF; batchStart += W) {
      const promises = [];
      for (let k = 0; k < W && batchStart + k <= endF; k++) {
        promises.push(captureFrameBuffer(workerClients[k], batchStart + k));
      }
      const buffers = await Promise.all(promises);
      for (const buf of buffers) {
        if (!ff.stdin.write(buf)) {
          await once(ff.stdin, 'drain');
        }
      }

      const done = Math.min(frameCount, batchStart - startF + buffers.length);
      if (done % (W * 25) < W || batchStart + W > endF) {
        const elapsed = ((Date.now() - t0) / 1000).toFixed(1);
        const fpsRate = (done / Math.max(0.1, (Date.now() - t0) / 1000)).toFixed(1);
        console.log(`[render] ${done}/${frameCount} frames (${elapsed}s, ${fpsRate} fps)`);
      }
    }

    ff.stdin.end();
    const [exitCode] = await once(ff, 'close');
    if (exitCode !== 0) {
      throw new Error(`FFmpeg exited with ${exitCode}: ${ffErr.slice(-800)}`);
    }
    console.log(`[render] DONE -> ${cfg.output}`);
  } finally {
    for (const c of workerClients) c.close();
    if (chromeProc) {
      try {
        chromeProc.kill();
      } catch {
        // ignore
      }
    }
    server.close();
    try {
      fs.rmSync(profileDir, { recursive: true, force: true });
    } catch {
      // ignore
    }
  }
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
