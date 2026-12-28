// Kart yüzlerini ve arkasını tuvale çizer. Hazır görsel kullanılmaz.
import { CanvasTexture, SRGBColorSpace } from 'three';

const W = 504, H = 704;
const RED = '#b5203a', INK = '#1c2444';

function suitPath(c, suit, x, y, s) {
  c.save();
  c.translate(x, y);
  c.scale(s, s);
  c.beginPath();
  if (suit === 'D') {
    c.moveTo(0, -0.55); c.quadraticCurveTo(0.18, -0.22, 0.42, 0); c.quadraticCurveTo(0.18, 0.22, 0, 0.55);
    c.quadraticCurveTo(-0.18, 0.22, -0.42, 0); c.quadraticCurveTo(-0.18, -0.22, 0, -0.55);
  } else if (suit === 'H') {
    c.moveTo(0, 0.5); c.bezierCurveTo(-0.2, 0.2, -0.5, 0.05, -0.5, -0.2);
    c.bezierCurveTo(-0.5, -0.56, -0.1, -0.56, 0, -0.25); c.bezierCurveTo(0.1, -0.56, 0.5, -0.56, 0.5, -0.2);
    c.bezierCurveTo(0.5, 0.05, 0.2, 0.2, 0, 0.5);
  } else {
    if (suit === 'S') {
      c.moveTo(0, -0.52); c.bezierCurveTo(-0.15, -0.25, -0.5, -0.08, -0.5, 0.15);
      c.bezierCurveTo(-0.5, 0.45, -0.12, 0.42, 0, 0.18); c.bezierCurveTo(0.12, 0.42, 0.5, 0.45, 0.5, 0.15);
      c.bezierCurveTo(0.5, -0.08, 0.15, -0.25, 0, -0.52);
    } else {
      for (const [a, b] of [[0, -0.27], [-0.26, 0.1], [0.26, 0.1]]) { c.moveTo(a + 0.24, b); c.arc(a, b, 0.24, 0, 7); }
      c.rect(-0.09, -0.15, 0.18, 0.3);
    }
    c.moveTo(0, 0.05); c.quadraticCurveTo(-0.03, 0.42, -0.2, 0.52); c.lineTo(0.2, 0.52); c.quadraticCurveTo(0.03, 0.42, 0, 0.05);
  }
  c.fill();
  c.restore();
}

const L = 0.31, M = 0.5, R = 0.69;
const four = [[L, 0.17], [R, 0.17], [L, 0.83], [R, 0.83]];
const six = [...four, [L, 0.5], [R, 0.5]];
const eightSides = [...four, [L, 0.39], [R, 0.39], [L, 0.61], [R, 0.61]];
const PIPS = {
  2: [[M, 0.17], [M, 0.83]], 3: [[M, 0.17], [M, 0.5], [M, 0.83]], 4: four, 5: [...four, [M, 0.5]], 6: six,
  7: [...six, [M, 0.335]], 8: [...six, [M, 0.335], [M, 0.665]], 9: [...eightSides, [M, 0.5]],
  10: [...eightSides, [M, 0.28], [M, 0.72]],
};

function crown(c, rank) {
  c.beginPath();
  if (rank === 'K') { c.moveTo(-62, 30); c.lineTo(-78, -38); c.lineTo(-34, -6); c.lineTo(0, -58); c.lineTo(34, -6); c.lineTo(78, -38); c.lineTo(62, 30); }
  else if (rank === 'Q') { c.moveTo(-62, 30); c.quadraticCurveTo(-80, -20, -58, -34); c.quadraticCurveTo(-30, -8, 0, -48); c.quadraticCurveTo(30, -8, 58, -34); c.quadraticCurveTo(80, -20, 62, 30); }
  else { c.moveTo(-68, 30); c.quadraticCurveTo(-60, -44, 14, -34); c.quadraticCurveTo(60, -56, 84, -30); c.quadraticCurveTo(48, -18, 68, 30); }
  c.closePath();
  c.fill();
}

function canvasTexture(draw, anisotropy) {
  const canvas = document.createElement('canvas');
  canvas.width = W; canvas.height = H;
  draw(canvas.getContext('2d'));
  const t = new CanvasTexture(canvas);
  t.flipY = false; // GLB dosyalarının doku yönü
  t.colorSpace = SRGBColorSpace;
  t.anisotropy = anisotropy;
  return t;
}

export function faceTexture(id, anisotropy) {
  const rank = id.slice(0, -1), suit = id.slice(-1);
  return canvasTexture((c) => {
    c.fillStyle = '#fbfbf8'; c.fillRect(0, 0, W, H);
    c.strokeStyle = '#9aa3b5'; c.lineWidth = 6; c.beginPath(); c.roundRect(3, 3, W - 6, H - 6, 27); c.stroke();
    c.fillStyle = suit === 'H' || suit === 'D' ? RED : INK;
    c.textAlign = 'center'; c.textBaseline = 'middle';
    const twice = (fn) => { for (const a of [0, Math.PI]) { c.save(); c.translate(W / 2, H / 2); c.rotate(a); fn(); c.restore(); } };
    twice(() => {
      c.font = `700 ${rank === '10' ? 98 : 122}px Cambria, 'Times New Roman', serif`;
      c.fillText(rank, -W / 2 + 60, -H / 2 + 66);
      suitPath(c, suit, -W / 2 + 60, -H / 2 + 166, 76);
    });
    if (rank === 'A') suitPath(c, suit, W / 2, H / 2, 250);
    else if (PIPS[rank]) {
      for (const [x, y] of PIPS[rank]) {
        c.save(); c.translate(x * W, y * H); if (y > 0.5) c.rotate(Math.PI);
        suitPath(c, suit, 0, 0, 92); c.restore();
      }
    } else {
      c.strokeStyle = c.fillStyle; c.lineWidth = 4; c.strokeRect(118, 70, W - 236, H - 140);
      c.save(); c.globalAlpha = 0.1; c.fillRect(118, 70, W - 236, H - 140); c.restore();
      c.beginPath(); c.moveTo(118, H / 2 + 60); c.lineTo(W - 118, H / 2 - 60); c.stroke();
      twice(() => {
        c.save(); c.translate(0, -212); crown(c, rank); c.restore();
        c.font = "700 150px Cambria, 'Times New Roman', serif";
        c.fillText(rank, -28, -98);
        suitPath(c, suit, 74, -112, 78);
      });
    }
  }, anisotropy);
}

export function backTexture(anisotropy) {
  return canvasTexture((c) => {
    c.fillStyle = '#fbfbf8'; c.fillRect(0, 0, W, H);
    c.save();
    c.beginPath(); c.rect(30, 30, W - 60, H - 60); c.clip();
    c.fillStyle = '#26397f'; c.fillRect(0, 0, W, H);
    c.strokeStyle = '#dfe5f5'; c.lineWidth = 3;
    for (let y = 30; y <= H; y += 46) for (let x = 30 - 37; x <= W + 37; x += 74) {
      for (const r of [36, 24, 12]) { c.beginPath(); c.arc(x + ((y - 30) / 46 % 2 ? 37 : 0), y, r, Math.PI, 0); c.stroke(); }
    }
    c.restore();
  }, anisotropy);
}
