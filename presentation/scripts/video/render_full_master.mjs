import fs from 'node:fs';
import path from 'node:path';
import { spawn } from 'node:child_process';
import { once } from 'node:events';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const RENDER_SINGLE = path.join(__dirname, 'render_video.mjs');
const VIDEO_OUT_DIR = path.resolve(__dirname, '..', '..', 'video_out');
const CHUNKS_DIR = path.join(VIDEO_OUT_DIR, 'chunks_light');

// 270.0s * 30fps = 8100 frames (0 .. 8099), split into 4 parallel Chrome GPU workers!
const TOTAL_FRAMES = 8100;
const NUM_PROCS = 4;

function runSegment(idx, startF, endF, outMp4) {
  return new Promise((resolve, reject) => {
    const child = spawn(
      process.execPath,
      [
        RENDER_SINGLE,
        '--mode',
        'full',
        '--theme',
        'light-tsinghua',
        '--workers',
        '3',
        '--start-frame',
        String(startF),
        '--end-frame',
        String(endF),
        '--output',
        outMp4,
      ],
      { stdio: ['ignore', 'pipe', 'pipe'] }
    );

    child.stdout.on('data', (d) => {
      for (const line of d.toString().trim().split(/\r?\n/)) {
        if (line) console.log(`[seg-${idx}] ${line}`);
      }
    });
    let errAcc = '';
    child.stderr.on('data', (d) => {
      errAcc += d.toString();
    });
    child.on('close', (code) => {
      if (code === 0) resolve(outMp4);
      else reject(new Error(`Segment ${idx} exited with code ${code}: ${errAcc}`));
    });
  });
}

async function main() {
  const audioWav = process.argv[2] || path.join(VIDEO_OUT_DIR, 'full_audio.wav');
  const finalMp4 = process.argv[3] || path.join(VIDEO_OUT_DIR, 'AI_Geometry_Hackathon_Demo_4m30s.mp4');

  fs.mkdirSync(CHUNKS_DIR, { recursive: true });
  const perProc = Math.ceil(TOTAL_FRAMES / NUM_PROCS);
  const segFiles = [];
  const tasks = [];

  const t0 = Date.now();
  for (let i = 0; i < NUM_PROCS; i++) {
    const s = i * perProc;
    const e = Math.min(TOTAL_FRAMES - 1, (i + 1) * perProc - 1);
    const segMp4 = path.join(CHUNKS_DIR, `seg_${i}.mp4`);
    segFiles.push(segMp4);
    tasks.push(runSegment(i, s, e, segMp4));
  }

  console.log(`[master] Launched ${NUM_PROCS} parallel Chrome GPU render processes covering frames 0..${TOTAL_FRAMES - 1}...`);
  await Promise.all(tasks);

  const concatList = path.join(CHUNKS_DIR, 'concat.txt');
  fs.writeFileSync(
    concatList,
    segFiles.map((f) => `file '${f.replace(/\\/g, '/')}'`).join('\n') + '\n',
    'utf-8'
  );

  console.log(`[master] Concatenating ${NUM_PROCS} segments + muxing 48kHz stereo audio -> ${finalMp4}`);
  const ff = spawn(
    'ffmpeg',
    [
      '-y',
      '-f',
      'concat',
      '-safe',
      '0',
      '-i',
      concatList,
      '-i',
      path.resolve(audioWav),
      '-c:v',
      'copy',
      '-c:a',
      'aac',
      '-b:a',
      '192k',
      '-movflags',
      '+faststart',
      path.resolve(finalMp4),
    ],
    { stdio: ['ignore', 'pipe', 'pipe'] }
  );

  let ffErr = '';
  ff.stderr.on('data', (d) => {
    ffErr += d.toString();
  });
  const [code] = await once(ff, 'close');
  if (code !== 0) {
    throw new Error(`FFmpeg concat failed (${code}): ${ffErr.slice(-800)}`);
  }

  const totalSec = ((Date.now() - t0) / 1000).toFixed(1);
  console.log(`[master] ALL DONE in ${totalSec}s -> ${finalMp4}`);
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
