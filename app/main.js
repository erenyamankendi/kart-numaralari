import { createStage, VIEWS } from './sahne.js';
import { stepAt, advance } from './zaman.js';
import { TRICKS } from './numaralar.js';
import { PATTERNS, COLORS, PRESETS, DEFAULT, loadDeck, saveDeck, readPhoto } from './deste.js';

const $ = (id) => document.getElementById(id);
const SPEEDS = [[0.1, 'Çok yavaş'], [0.25, 'Yavaş'], [1, 'Gerçek hız']];
const STEP_RATE = 0.2, REWIND = -2.2;
const clock = { t: 0, rate: 0, min: 0, max: 0 };
let trick = TRICKS[0], deck = loadDeck(), loading = 0;
let stage, speed = 1, step = -1, onEnd = null, last = 0, view = 'karsi';

function caption(title, text) {
  if ($('title').textContent !== title) $('title').textContent = title;
  if ($('text').textContent !== text) $('text').textContent = text;
}
function play(rate, { min = 0, max = stage.duration, then = null } = {}) {
  Object.assign(clock, { rate, min, max });
  onEnd = then;
}
function setSpeed(v) {
  speed = v;
  if (clock.rate > 0) clock.rate = v;
}
function leaveSteps() { step = -1; onEnd = null; Object.assign(clock, { min: 0, max: stage.duration }); }

// Önce gerçek hızda, sonra geri sarılır, sonra yavaşça izlenir.
function perform() {
  leaveSteps();
  screen('izle');
  clock.t = 0;
  speed = 1;
  caption('İzle', 'Gerçek hızda, bir kez.');
  play(1, { then: () => {
    caption('Geri sarılıyor', 'Şimdi aynı hareketi yavaşça izleyeceksin.');
    play(REWIND, { then: () => {
      screen('kontrol');
      setSpeed(0.25);
      play(0.25);
      $('play').focus({ preventScroll: true });
    } });
  } });
}

function goStep(i) {
  step = Math.max(0, Math.min(trick.steps.length - 1, i));
  clock.t = trick.steps[step].from;
  play(STEP_RATE, { min: trick.steps[step].from, max: trick.steps[step].to });
}
function toggle() {
  if (clock.rate) { clock.rate = 0; onEnd = null; return; }
  if (step >= 0) { if (clock.t >= clock.max) clock.t = clock.min; clock.rate = STEP_RATE; return; }
  if (clock.t >= stage.duration) clock.t = 0;
  play(speed);
}
function hold(button, dir) {
  const down = () => { leaveSteps(); play(dir * Math.max(0.5, speed)); };
  const up = () => { if (clock.rate) clock.rate = 0; };
  button.addEventListener('pointerdown', (e) => { button.setPointerCapture(e.pointerId); down(); });
  button.addEventListener('pointerup', up);
  button.addEventListener('pointercancel', up);
  button.addEventListener('keydown', (e) => { if ((e.key === 'Enter' || e.key === ' ') && !e.repeat) { e.preventDefault(); e.stopPropagation(); down(); } });
  button.addEventListener('keyup', (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); e.stopPropagation(); up(); } });
}

function refresh() {
  const shown = !$('deck').hidden;
  document.body.classList.toggle('rewind', clock.rate < 0);
  if (!shown) return;
  $('time').value = Math.round((clock.t / stage.duration) * 1000);
  $('time').style.setProperty('--p', `${(clock.t / stage.duration) * 100}%`);
  const label = clock.rate ? 'Durdur' : 'Oynat';
  if ($('play').textContent !== label) $('play').textContent = label;
  $('steps').setAttribute('aria-pressed', step >= 0);
  for (const id of ['prev', 'again', 'next']) $(id).hidden = step < 0;
  $('prev').disabled = step === 0;
  $('next').disabled = step === trick.steps.length - 1;
  $('speeds').hidden = step >= 0;
  document.querySelectorAll('#speeds button').forEach((b) => b.setAttribute('aria-pressed', Number(b.dataset.v) === speed));
  document.querySelectorAll('#views button').forEach((b) => b.setAttribute('aria-pressed', b.dataset.v === view));
  const i = step >= 0 ? step : stepAt(clock.t, trick.steps);
  caption(step >= 0 ? `${i + 1}. adım: ${trick.steps[i].name}` : trick.steps[i].name, step >= 0 ? trick.steps[i].text : '');
}

function frame(now) {
  requestAnimationFrame(frame);
  const dt = Math.min(0.1, (now - last) / 1000);
  last = now;
  if (advance(clock, dt) && onEnd) { const f = onEnd; onEnd = null; f(); }
  refresh();
  stage.render(clock.t, now, dt);
}

// Ekranlar: liste, izle, kontrol, tasarim
function screen(name) {
  $('home').hidden = name !== 'liste';
  $('deck').hidden = name !== 'kontrol';
  $('designer').hidden = name !== 'tasarim';
  $('menu').hidden = name !== 'kontrol';
  document.body.dataset.screen = name;
}
function menu() {
  leaveSteps(); clock.rate = 0; clock.t = 0;
  stage.display(false);
  view = 'karsi';
  caption('Hangi numara?', 'Eller numarayı bir kez gerçek hızda yapar. Sonra zaman geri sarılır ve yavaşça izlersin.');
  screen('liste');
}
async function choose(t) {
  const ticket = ++loading;
  $('home').inert = true;
  try {
    await stage.load(t);
    if (ticket !== loading) return;
    trick = t; view = t.start ?? 'karsi';
    $('marks').replaceChildren(...t.steps.slice(1).map((s) => { const m = document.createElement('span'); m.style.left = `${(s.from / stage.duration) * 100}%`; return m; }));
    perform();
  } catch (e) {
    console.error(e);
    caption('Numara açılamadı', 'Hareket dosyası yüklenemedi. Uygulamanın açık olduğunu kontrol edip yeniden seç.');
  } finally { $('home').inert = false; }
}

// Deste tasarımı
let drawing = false, dirty = false;
async function redraw() { // Renk seçici sürüklenirken en son hali çizilir
  dirty = true;
  if (drawing) return;
  drawing = true;
  while (dirty) { dirty = false; await stage.dress(deck); await new Promise(requestAnimationFrame); }
  drawing = false;
}
function change(part) {
  Object.assign(deck, part);
  $('note').textContent = saveDeck(deck) ? '' : 'Tasarım kaydedilemedi. Sayfayı kapatınca kaybolur.';
  syncDesigner(); redraw();
}
function syncDesigner() {
  for (const [k] of COLORS) $(`c-${k}`).value = deck[k];
  const same = (p) => !deck.photo && Object.entries(p).every(([k, v]) => deck[k] === v);
  document.querySelectorAll('#presets button').forEach((b) => b.setAttribute('aria-pressed', same(PRESETS[b.textContent])));
  document.querySelectorAll('#patterns button').forEach((b) => b.setAttribute('aria-pressed', !deck.photo && b.dataset.v === deck.pattern));
  $('nophoto').hidden = !deck.photo;
}
function design() {
  clock.rate = 0;
  stage.display(true);
  caption('Desteni tasarla', 'Seçtiğin deste bütün numaralarda kullanılır.');
  screen('tasarim');
  syncDesigner();
}
function buildDesigner() {
  for (const name of Object.keys(PRESETS)) $('presets').append(Object.assign(document.createElement('button'), { textContent: name, onclick: () => change({ ...PRESETS[name], photo: null }) }));
  for (const [v, name] of Object.entries(PATTERNS)) {
    const b = Object.assign(document.createElement('button'), { textContent: name, onclick: () => change({ pattern: v, photo: null }) });
    b.dataset.v = v; $('patterns').append(b);
  }
  for (const [k, name] of COLORS) {
    const l = document.createElement('label'), i = Object.assign(document.createElement('input'), { type: 'color', id: `c-${k}`, oninput: (e) => change({ [k]: e.target.value }) });
    l.append(i, name); $('colors').append(l);
  }
  $('photo').onchange = async (e) => {
    const f = e.target.files[0];
    e.target.value = '';
    if (!f) return;
    try { change({ photo: await readPhoto(f) }); } catch { $('note').textContent = 'Bu dosya açılamadı. JPG ya da PNG bir fotoğraf seç.'; }
  };
  $('nophoto').onclick = () => change({ photo: null });
  $('reset').onclick = () => change({ ...DEFAULT });
}

function build() {
  for (const [v, name] of SPEEDS) {
    const b = Object.assign(document.createElement('button'), { textContent: name, onclick: () => setSpeed(v) });
    b.dataset.v = v; $('speeds').append(b);
  }
  for (const [v, { name }] of Object.entries(VIEWS)) {
    if (!name) continue;
    const b = Object.assign(document.createElement('button'), { textContent: name, onclick: () => { view = v; stage.view(v); } });
    b.dataset.v = v; $('views').append(b);
  }
  for (const t of TRICKS) {
    const b = document.createElement('button');
    b.append(Object.assign(document.createElement('b'), { textContent: t.name }), Object.assign(document.createElement('span'), { textContent: t.level }), Object.assign(document.createElement('small'), { textContent: t.text }));
    b.onclick = () => choose(t);
    $('list').append(b);
  }
  $('menu').onclick = menu;
  $('design').onclick = design;
  $('done').onclick = menu;
  buildDesigner();
  $('watch').onclick = perform;
  $('play').onclick = toggle;
  $('steps').onclick = () => { if (step >= 0) { leaveSteps(); clock.rate = 0; } else goStep(stepAt(clock.t, trick.steps)); };
  $('prev').onclick = () => goStep(step - 1);
  $('again').onclick = () => goStep(step);
  $('next').onclick = () => goStep(step + 1);
  $('time').oninput = (e) => { leaveSteps(); clock.rate = 0; clock.t = (e.target.value / 1000) * stage.duration; };
  hold($('back'), -1);
  hold($('fwd'), 1);
  addEventListener('keydown', (e) => {
    if ($('deck').hidden || e.target.matches('input')) return;
    if (e.key === ' ' && !e.target.matches('button')) { e.preventDefault(); toggle(); }
    if (e.key === 'ArrowLeft' || e.key === 'ArrowRight') {
      const d = e.key === 'ArrowLeft' ? -1 : 1;
      if (step >= 0) { if (!e.repeat) goStep(step + d); } else if (!e.repeat) { leaveSteps(); play(d * Math.max(0.5, speed)); }
    }
  });
  addEventListener('keyup', (e) => { if (e.key.startsWith('Arrow') && step < 0 && !$('deck').hidden && !e.target.matches('input')) clock.rate = 0; });
}

try {
  stage = await createStage($('canvas'));
  await stage.load(trick);
  window.kart = { stage, clock, goStep, seek: (t) => { leaveSteps(); clock.rate = 0; clock.t = t; }, controls: () => screen('kontrol'), choose, design, menu };
  build();
  menu();
  last = performance.now();
  requestAnimationFrame(frame);
} catch (e) {
  console.error(e);
  caption('Sahne açılamadı', `Tarayıcı ayarlarında donanım hızlandırmanın açık olduğunu kontrol et ve sayfayı yenile. (${e.message ?? e})`);
}
