import { createStage, VIEWS } from './sahne.js';
import { STEPS, stepAt, advance } from './zaman.js';

const $ = (id) => document.getElementById(id);
const SPEEDS = [[0.1, 'Çok yavaş'], [0.25, 'Yavaş'], [1, 'Gerçek hız']];
const STEP_RATE = 0.2, REWIND = -2.2;
const clock = { t: 0, rate: 0, min: 0, max: 0 };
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
  $('start').hidden = $('deck').hidden = true;
  clock.t = 0;
  speed = 1;
  caption('İzle', 'Gerçek hızda, bir kez.');
  play(1, { then: () => {
    caption('Geri sarılıyor', 'Şimdi aynı hareketi yavaşça izleyeceksin.');
    play(REWIND, { then: () => {
      $('deck').hidden = false;
      setSpeed(0.25);
      play(0.25);
      $('play').focus({ preventScroll: true });
    } });
  } });
}

function goStep(i) {
  step = Math.max(0, Math.min(STEPS.length - 1, i));
  clock.t = STEPS[step].from;
  play(STEP_RATE, { min: STEPS[step].from, max: STEPS[step].to });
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
  const deck = !$('deck').hidden;
  document.body.classList.toggle('rewind', clock.rate < 0);
  if (!deck) return;
  $('time').value = Math.round((clock.t / stage.duration) * 1000);
  $('time').style.setProperty('--p', `${(clock.t / stage.duration) * 100}%`);
  const label = clock.rate ? 'Durdur' : 'Oynat';
  if ($('play').textContent !== label) $('play').textContent = label;
  $('steps').setAttribute('aria-pressed', step >= 0);
  for (const id of ['prev', 'again', 'next']) $(id).hidden = step < 0;
  $('prev').disabled = step === 0;
  $('next').disabled = step === STEPS.length - 1;
  $('speeds').hidden = step >= 0;
  document.querySelectorAll('#speeds button').forEach((b) => b.setAttribute('aria-pressed', Number(b.dataset.v) === speed));
  document.querySelectorAll('#views button').forEach((b) => b.setAttribute('aria-pressed', b.dataset.v === view));
  const i = step >= 0 ? step : stepAt(clock.t);
  caption(step >= 0 ? `${i + 1}. adım: ${STEPS[i].name}` : STEPS[i].name, step >= 0 ? STEPS[i].text : '');
}

function frame(now) {
  requestAnimationFrame(frame);
  const dt = Math.min(0.1, (now - last) / 1000);
  last = now;
  if (advance(clock, dt) && onEnd) { const f = onEnd; onEnd = null; f(); }
  refresh();
  stage.render(clock.t, now, dt);
}

function build() {
  for (const [v, name] of SPEEDS) {
    const b = Object.assign(document.createElement('button'), { textContent: name, onclick: () => setSpeed(v) });
    b.dataset.v = v; $('speeds').append(b);
  }
  for (const [v, { name }] of Object.entries(VIEWS)) {
    const b = Object.assign(document.createElement('button'), { textContent: name, onclick: () => { view = v; stage.view(v); } });
    b.dataset.v = v; $('views').append(b);
  }
  for (const s of STEPS.slice(1)) {
    const m = document.createElement('span');
    m.style.left = `${(s.from / stage.duration) * 100}%`; $('marks').append(m);
  }
  $('start').onclick = perform;
  $('play').onclick = toggle;
  $('steps').onclick = () => { if (step >= 0) { leaveSteps(); clock.rate = 0; } else goStep(stepAt(clock.t)); };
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
  window.kart = { stage, clock, goStep, seek: (t) => { leaveSteps(); clock.rate = 0; clock.t = t; }, controls: () => { $('start').hidden = true; $('deck').hidden = false; } };
  build();
  caption('Riffle ve köprü', 'Karşındaki eller numarayı bir kez gerçek hızda yapacak. Sonra zaman geri sarılacak.');
  $('start').hidden = false;
  last = performance.now();
  requestAnimationFrame(frame);
} catch (e) {
  console.error(e);
  caption('Sahne açılamadı', `Tarayıcı ayarlarında donanım hızlandırmanın açık olduğunu kontrol et ve sayfayı yenile. (${e.message ?? e})`);
}
