import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { STEPS, stepAt, advance } from '../app/zaman.js';

const dir = new URL('../app/bodrum/', import.meta.url);
const meta = JSON.parse(readFileSync(new URL('riffle.json', dir)));
const raw = readFileSync(new URL('kartlar.bin', dir));
const f = new Float32Array(raw.buffer, raw.byteOffset, raw.byteLength / 4);
const at = (t, i, n) => f[(Math.round(t * meta.fps) * 52 + i) * 6 + n];

test('adımlar boşluksuz ve animasyonun içinde', () => {
  STEPS.forEach((s, i) => { assert.ok(s.to > s.from && s.to <= meta.sure); if (i) assert.equal(s.from, STEPS[i - 1].to); });
  assert.equal(stepAt(0), 0);
  assert.equal(stepAt(meta.sure), STEPS.length - 1);
});
test('saat iki yöne de akar ve sınırda durur', () => {
  const c = { t: 1, rate: -2, min: 0, max: 5 };
  assert.equal(advance(c, 0.25), false); assert.equal(c.t, 0.5);
  assert.equal(advance(c, 1), true); assert.equal(c.t, 0); assert.equal(c.rate, 0);
});
test('kart verisi eksiksiz ve deste başta, sonda düzgün', () => {
  assert.equal(f.length, meta.kare * 52 * 6);
  assert.ok(f.every(Number.isFinite));
  for (const t of [0, meta.sure]) {
    const zs = Array.from({ length: 52 }, (_, i) => at(t, i, 2)).sort((a, b) => a - b);
    zs.forEach((z, i) => assert.ok(Math.abs(z - i * meta.T) < 1e-4));
    for (let i = 0; i < 52; i++) assert.ok(Math.abs(at(t, i, 0)) < 1e-3);
  }
});
test('karıştırma sırayı gerçekten değiştirir, iki yarı iç içe geçer', () => {
  assert.equal(meta.taraf.filter((s) => s === 1).length, 26);
  assert.ok(meta.taraf.filter((s, i) => i && s !== meta.taraf[i - 1]).length > 30);
});
