// Uygulamayı yalnızca bu bilgisayarda sunar (127.0.0.1).
import http from 'node:http';
import { readFile } from 'node:fs/promises';
import { existsSync } from 'node:fs';
import path from 'node:path';
import { spawn } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const root = path.dirname(fileURLToPath(import.meta.url));
const port = Number(process.env.PORT) || 5210;
const url = `http://127.0.0.1:${port}/`;
const types = {
  '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8', '.glb': 'model/gltf-binary', '.json': 'application/json',
};
const mounts = [['/three/', path.join(root, 'node_modules', 'three')], ['/', path.join(root, 'app')]];

// Dizüstünde tarayıcı çoğu zaman zayıf ekran kartını seçer. Kendi penceresinde, güçlü kartla açılır.
function open() {
  if (!process.argv.includes('--open')) return;
  const { ProgramFiles: a, 'ProgramFiles(x86)': b } = process.env;
  const exe = [`${a}/Google/Chrome/Application/chrome.exe`, `${b}/Microsoft/Edge/Application/msedge.exe`].find(existsSync);
  if (exe) spawn(exe, [`--app=${url}`, '--force_high_performance_gpu', '--start-maximized', '--no-first-run', `--user-data-dir=${path.join(root, '.tarayici')}`], { stdio: 'ignore', detached: true }).unref();
  else spawn('cmd', ['/c', 'start', '', url], { stdio: 'ignore' });
}

const server = http.createServer(async (req, res) => {
  try {
    let p = decodeURIComponent(new URL(req.url, url).pathname);
    if (p.endsWith('/')) p += 'index.html';
    const [prefix, dir] = mounts.find(([m]) => p.startsWith(m));
    const file = path.resolve(dir, p.slice(prefix.length));
    if (!file.startsWith(dir + path.sep)) throw new Error('klasör dışı');
    const body = await readFile(file);
    res.writeHead(200, { 'Content-Type': types[path.extname(file)] ?? 'application/octet-stream', 'Cache-Control': 'no-cache' });
    res.end(body);
  } catch {
    res.writeHead(404, { 'Content-Type': 'text/plain; charset=utf-8' }).end('Bulunamadı');
  }
});
server.on('error', (e) => {
  if (e.code !== 'EADDRINUSE') throw e;
  console.log(`${port} numaralı kapı dolu. Uygulama zaten açık olabilir: ${url}`);
  open();
});
server.listen(port, '127.0.0.1', () => {
  console.log(`Kart Numaraları açık: ${url}\nKapatmak için bu pencereyi kapat.`);
  open();
});
