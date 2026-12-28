// Kart yüzlerini ve arkasını tuvale çizer; Yaman'ın kırmızı destesine benzetildi. Hazır görsel kullanılmaz.

const W = 504, H = 704;
const RED = '#c01c36', INK = '#17171a';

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

function draw(fn) {
  const canvas = document.createElement('canvas');
  canvas.width = W; canvas.height = H;
  fn(canvas.getContext('2d'));
  return canvas;
}

export function faceCanvas(id) {
  const rank = id.slice(0, -1), suit = id.slice(-1);
  return draw((c) => {
    c.fillStyle = '#fbfbf8'; c.fillRect(0, 0, W, H);
    c.strokeStyle = '#d3d2cb'; c.lineWidth = 4; c.beginPath(); c.roundRect(3, 3, W - 6, H - 6, 27); c.stroke();
    c.fillStyle = suit === 'H' || suit === 'D' ? RED : INK;
    c.textAlign = 'center'; c.textBaseline = 'middle';
    const twice = (fn) => { for (const a of [0, Math.PI]) { c.save(); c.translate(W / 2, H / 2); c.rotate(a); fn(); c.restore(); } };
    twice(() => {
      for (const x of [-W / 2 + 46, W / 2 - 46]) { // İndeks dört köşede, ince ve düz yazı
        c.save(); c.translate(x, -H / 2 + 62); if (rank === '10') c.scale(0.74, 1);
        c.font = '400 84px Arial, Helvetica, sans-serif'; c.fillText(rank, 0, 0); c.restore();
        suitPath(c, suit, x, -H / 2 + 134, 52);
      }
    });
    if (rank === 'A') suitPath(c, suit, W / 2, H / 2, 250);
    else if (PIPS[rank]) {
      for (const [x, y] of PIPS[rank]) {
        c.save(); c.translate(x * W, y * H); if (y > 0.5) c.rotate(Math.PI);
        suitPath(c, suit, 0, 0, 92); c.restore();
      }
    } else {
      c.strokeStyle = c.fillStyle; c.lineWidth = 4; c.strokeRect(92, 70, W - 184, H - 140);
      c.save(); c.globalAlpha = 0.1; c.fillRect(92, 70, W - 184, H - 140); c.restore();
      c.beginPath(); c.moveTo(92, H / 2 + 60); c.lineTo(W - 92, H / 2 - 60); c.stroke();
      twice(() => {
        c.save(); c.translate(0, -212); crown(c, rank); c.restore();
        c.font = "700 150px Cambria, 'Times New Roman', serif";
        c.fillText(rank, -28, -98);
        suitPath(c, suit, 74, -112, 78);
      });
    }
  });
}

// Geniş beyaz kenar, örgülü kırmızı bordür, içinde dalgalı çizgilerin çevirdiği çiçekler.
export function backCanvas() {
  return draw((c) => {
    const X = 50, Y = 56, B = 32, x0 = X + B, y0 = Y + B, w = W - 2 * x0, h = H - 2 * y0;
    c.fillStyle = '#fbfbf8'; c.fillRect(0, 0, W, H);
    c.fillStyle = '#c42a43'; c.fillRect(X, Y, W - 2 * X, H - 2 * Y);

    c.strokeStyle = '#eeb3ba'; c.lineWidth = 2;
    const braid = (len) => { // Bordürün bir kenarı: iç içe eğik çizgiler
      for (let a = 0; a < len; a += 12) { c.beginPath(); c.moveTo(a, 5); c.lineTo(a + 9, 14); c.lineTo(a, 23); c.stroke(); }
    };
    for (const turn of [0, Math.PI]) {
      c.save(); c.translate(W / 2, H / 2); c.rotate(turn);
      c.save(); c.translate(-W / 2 + X + 6, -H / 2 + Y); braid(W - 2 * X - 18); c.restore();
      c.save(); c.translate(-W / 2 + X, H / 2 - Y - B); c.rotate(-Math.PI / 2); braid(H - 2 * Y - 2 * B - 6); c.restore();
      c.restore();
    }
    c.strokeStyle = '#f7dfe1'; c.lineWidth = 3; c.strokeRect(x0, y0, w, h);

    c.save();
    c.beginPath(); c.rect(x0, y0, w, h); c.clip();
    c.fillStyle = '#d4586a'; c.fillRect(x0, y0, w, h);
    const n = 10, s = w / n, rows = 6, P = h / rows, at = (i, y) => x0 + i * s + (i % 2 ? 1 : -1) * s * 0.42 * Math.cos(2 * Math.PI * y / P);
    for (const [style, width] of [['#f6dcdf', 8], ['#c9405a', 2]]) {
      c.strokeStyle = style; c.lineWidth = width;
      for (let i = 0; i <= n; i++) {
        c.beginPath();
        for (let y = 0; y <= h; y += 3) c.lineTo(at(i, y), y0 + y);
        c.stroke();
      }
    }
    for (let i = 0; i < n; i++) for (let k = 0; k <= rows; k++) {
      const x = x0 + (i + 0.5) * s, wide = y0 + (k + (i % 2 ? 0.5 : 0)) * P, tight = y0 + (k + (i % 2 ? 0 : 0.5)) * P;
      c.strokeStyle = '#f3ccd1'; c.lineWidth = 2.5;
      for (let q = 0; q < 6; q++) { const a = q * Math.PI / 3; c.beginPath(); c.ellipse(x + 10 * Math.cos(a), wide + 12 * Math.sin(a), 6, 7, a, 0, 7); c.stroke(); }
      c.fillStyle = '#b81f3a'; c.beginPath(); c.arc(x, wide, 5.5, 0, 7); c.fill();
      c.beginPath(); c.arc(x, tight, 5, 0, 7); c.fill();
    }
    c.restore();
  });
}
