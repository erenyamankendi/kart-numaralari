// Uygulamadan RTX ile kare çeker: node araclar/cek.mjs <numara> <bakış|x,y,z,ax,ay,az> <çıktı öneki> <an> [an ...]   (sunucu açık olmalı)
import { spawn } from 'node:child_process';
import { writeFileSync, existsSync } from 'node:fs';
const [id, look, out, ...times] = process.argv.slice(2);
const exe = ['C:/Program Files/Google/Chrome/Application/chrome.exe', 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'].find(existsSync);
const [w, h] = (process.env.BOYUT ?? '1280x800').split('x').map(Number);
const port = 9300 + Math.floor(Math.random() * 500);
const child = spawn(exe, ['--headless=new', '--force_high_performance_gpu', '--use-angle=d3d11', '--ignore-gpu-blocklist', `--remote-debugging-port=${port}`, `--user-data-dir=${process.cwd()}/indirilen/tarayici${port}`, `--window-size=${w},${h}`, '--no-first-run', 'about:blank'], { stdio: 'ignore' });
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
try {
  let page;
  for (let i = 0; i < 60 && !page; i++) { await wait(250); page = await fetch(`http://127.0.0.1:${port}/json`).then((r) => r.json()).then((l) => l.find((p) => p.type === 'page')).catch(() => null); }
  const ws = new WebSocket(page.webSocketDebuggerUrl), jobs = new Map();
  await new Promise((r) => { ws.onopen = r; });
  let n = 0;
  ws.onmessage = (e) => { const m = JSON.parse(e.data); jobs.get(m.id)?.(m); };
  const cdp = (method, params = {}) => new Promise((r) => { jobs.set(++n, r); ws.send(JSON.stringify({ id: n, method, params })); });
  const js = async (expression) => { const r = (await cdp('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true })).result; if (r.exceptionDetails) throw new Error(JSON.stringify(r.exceptionDetails.exception)); return r.result.value; };
  await cdp('Emulation.setDeviceMetricsOverride', { width: w, height: h, deviceScaleFactor: 1, mobile: false });
  await cdp('Page.navigate', { url: `http://127.0.0.1:${process.env.PORT ?? 5210}/` });
  for (let i = 0; i < 400; i++) { await wait(250); if (await js('!!(window.kart && document.querySelector("#list button"))')) break; }
  const cam = look.includes(',') ? look.split(',').map(Number) : null;
  await js(`(async () => { const T = (await import('/numaralar.js')).TRICKS.find((t) => t.id === '${id}');
    ${cam ? `T.views = { ...T.views, ozel: { pos: [${cam.slice(0, 3)}], at: [${cam.slice(3)}] } };` : ''}
    await kart.choose(T); kart.controls(); for (const q of ['#deck', '#menu', '#title', '#text']) document.querySelector(q).style.display = 'none'; kart.stage.view('${cam ? 'ozel' : look}'); kart.seek(0); })()`);
  await wait(2500);
  console.log(await js('JSON.stringify([kart.stage.gpu, kart.stage.measure(60)])'));
  for (const t of times) {
    await js(`kart.seek(${t}); new Promise((r) => setTimeout(r, 150))`);
    const s = await cdp('Page.captureScreenshot', { format: 'png' });
    writeFileSync(`${out}${t}.png`, Buffer.from(s.result.data, 'base64'));
  }
  await cdp('Browser.close');
} finally { child.kill(); }
