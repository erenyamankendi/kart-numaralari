import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { TRICKS } from '../app/numaralar.js';
import { clean, DEFAULT, PRESETS } from '../app/deste.js';

const dir = new URL('../app/bodrum/', import.meta.url);
const load = (id) => {
  const meta = JSON.parse(readFileSync(new URL(`${id}.json`, dir))), raw = readFileSync(new URL(`${id}.bin`, dir));
  const f = new Float32Array(raw.buffer.slice(raw.byteOffset, raw.byteOffset + raw.byteLength)), N = 52 * meta.alan;
  return { meta, f, at: (t, i) => { const k = Math.round(t * meta.fps) * N + i * meta.alan; return f.subarray(k, k + meta.alan); } };
};
const dist = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]);
// Kartın üst yönü: dördeyin döndürdüğü z ekseni
const up = ([, , , , x, y, z, w]) => [2 * (x * z + w * y), 2 * (y * z - w * x), 1 - 2 * (x * x + y * y)];
const above = (a, b) => { const n = up(b); return (a[0] - b[0]) * n[0] + (a[1] - b[1]) * n[1] + (a[2] - b[2]) * n[2]; };

for (const t of TRICKS.filter((q) => q.id !== 'riffle')) {
  const d = load(t.id);
  test(`${t.name}: veri eksiksiz, adımlar bitişik`, () => {
    assert.equal(d.f.length, d.meta.kare * 52 * 8);
    assert.ok(d.f.every(Number.isFinite));
    t.steps.forEach((s, i) => { assert.ok(s.to > s.from && s.to <= d.meta.sure); if (i) assert.equal(s.from, t.steps[i - 1].to); });
  });
  test(`${t.name}: deste başta ve sonda düzgün, kart masaya girmiyor`, () => {
    for (const e of [0, d.meta.sure]) {
      const mid = [0, 1, 2].map((n) => Array.from({ length: 52 }, (_, i) => d.at(e, i)[n]).reduce((a, b) => a + b) / 52);
      for (let i = 0; i < 52; i++) assert.ok(dist(d.at(e, i), mid) <= 26 * d.meta.T + 1e-3);
    }
    for (let k = 2; k < d.f.length; k += 8) assert.ok(d.f[k] > 0.1);
  });
  test(`${t.name}: kartlar ışınlanmaz`, () => {
    let far = 0;
    for (let k = 52 * 8; k < d.f.length; k += 8) far = Math.max(far, dist(d.f.subarray(k, k + 3), d.f.subarray(k - 416, k - 413)));
    assert.ok(far < (t.id === 'yay' ? 0.3 : 0.1), `kare başı ${far}`);
  });
}
for (const id of ['kes', 'doner']) test(`${id}: alt ve üst yarının yeri gerçekten değişir`, () => {
  const d = load(id);
  assert.ok(above(d.at(0, 51), d.at(0, 0)) > 0.1);
  assert.ok(above(d.at(d.meta.sure, 0), d.at(d.meta.sure, 51)) > 0);
});
test('döner kesmede üst yarı yarım tur atar, alt yarının yüzü açılır', () => {
  const d = load('doner'), side = ([, , , , x, y, z, w]) => [1 - 2 * (y * y + z * z), 2 * (x * y + w * z), 2 * (x * z - w * y)];
  const dot = (a, b) => a.reduce((s, v, n) => s + v * b[n], 0);
  assert.ok(dot(side(d.at(0.5, 40)), side(d.at(2.9, 40))) < -0.95);
  assert.ok(up(d.at(2.1, 5))[2] < -0.5 && up(d.at(2.9, 5))[2] > 0.8);
});
test('döner kesmede iki yarı birbirinin içine girmez', () => {
  const d = load('doner'), { W, L, T } = d.meta, half = [L / 2, W / 2, 13 * T]; // Kartta x uzun kenar
  const axes = ([, , , , x, y, z, w]) => [[1 - 2 * (y * y + z * z), 2 * (x * y + w * z), 2 * (x * z - w * y)], [2 * (x * y - w * z), 1 - 2 * (x * x + z * z), 2 * (y * z + w * x)], up([0, 0, 0, 0, x, y, z, w])];
  for (let t = 0; t < d.meta.sure; t += 1 / 60) {
    const [p, q] = [[12, 13], [38, 39]].map(([i, j]) => ({ c: [0, 1, 2].map((n) => (d.at(t, i)[n] + d.at(t, j)[n]) / 2), a: axes(d.at(t, i)) }));
    for (const [me, other] of [[p, q], [q, p]]) for (let x = -4; x <= 4; x++) for (let y = -5; y <= 5; y++) for (const z of [-1, 0, 1]) {
      const v = [0, 1, 2].map((n) => me.c[n] + me.a[0][n] * x * half[0] / 4 + me.a[1][n] * y * half[1] / 5 + me.a[2][n] * z * half[2] - other.c[n]);
      const deep = Math.min(...other.a.map((a, k) => half[k] - Math.abs(a[0] * v[0] + a[1] * v[1] + a[2] * v[2])));
      assert.ok(deep < 0.03, `t=${t.toFixed(2)} ${deep.toFixed(3)}`);
    }
  }
});
test('kesmede iki yarı birbirinin içinden geçmez', () => {
  const d = load('kes'), { W, T } = d.meta, half = 13 * T;
  for (let t = 0; t < d.meta.sure; t += 1 / 60) {
    // Bir yarının iki uzun kenarı öbür yarının kalınlığı içinde olmamalı
    for (const [me, other] of [[[0, 25], [26, 51]], [[26, 51], [0, 25]]]) {
      const [p, o] = [me, other].map((q) => { const a = d.at(t, q[0]), b = d.at(t, q[1]); return { c: [0, 1, 2].map((n) => (a[n] + b[n]) / 2), q: a }; });
      const wide = (q) => { const [, , , , x, y, z, w] = q; return [2 * (x * y - w * z), 1 - 2 * (x * x + z * z), 2 * (y * z + w * x)]; };
      for (const s of [-1, 1]) {
        const e = wide(p.q).map((v, n) => p.c[n] + s * v * W / 2 - o.c[n]), n = up(o.q), v = wide(o.q);
        const h = Math.abs(e[0] * n[0] + e[1] * n[1] + e[2] * n[2]), a = Math.abs(e[0] * v[0] + e[1] * v[1] + e[2] * v[2]);
        assert.ok(h > half * 0.4 || a > W / 2 - 0.05, `t=${t.toFixed(2)} h=${h.toFixed(3)} a=${a.toFixed(3)}`);
      }
    }
  }
});
test('kart yayında çok sayıda kart aynı anda havada', () => {
  const d = load('yay'), t = 1.7, end = d.at(t, 0);
  const air = Array.from({ length: 52 }, (_, i) => d.at(t, i)).filter((c, i) => dist(c, end) > 0.3 && dist(c, d.at(t, 51)) > 0.2).length;
  assert.ok(air >= 8, `${air} kart`);
});
test('renk değiştirmede ikinci kart en üste geçer', () => {
  const d = load('renk'), face = (t) => above(d.at(t, 50), d.at(t, 51)); // Deste yüzü yukarı: üst, kartın alt yönü
  assert.ok(face(0) > 0 && face(d.meta.sure) < 0);
});
test('deste tasarımı bozuk kaydı kabul etmez', () => {
  assert.deepEqual(clean(null), DEFAULT);
  assert.deepEqual(clean({ back: 'red;}', pattern: 'toString', photo: 'https://x' }), DEFAULT);
  assert.equal(clean({ ...PRESETS.Gece }).back, PRESETS.Gece.back);
});
