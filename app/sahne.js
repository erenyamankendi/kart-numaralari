// Karanlık bodrum: masa, eller, kartlar. show(t) her anı doğrudan kurar, bu yüzden zaman iki yöne de akar.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { faceCanvas, backCanvas } from './kartyuzu.js';
import { loadDeck } from './deste.js';
import { createImage } from './goruntu.js';

const DIR = 'bodrum/';
const MIN_SCALE = 0.6; // Ekran kartı zorlanırsa çözünürlük en çok buraya iner
const SUITS = ['S', 'H', 'D', 'C'], RANKS = ['A', '2', '3', '4', '5', '6', '7', '8', '9', '10', 'J', 'Q', 'K'];

export const VIEWS = {
  karsi: { name: 'Karşıdan', pos: [0, 1.62, 3.05], at: [0, 0.26, -0.2] },
  kendi: { name: 'Kendi gözünden', pos: [0, 2.6, -2.3], at: [0, 0.02, -0.12] },
  yakin: { name: 'Yakından', pos: [0.5, 0.85, 1.55], at: [0, 0.16, 0] },
  deste: { pos: [0, 3.15, 2.15], at: [0, 0, 0.62] },
};

// Kart sırası karışık başlar. top: en üstteki kartlar, üstten aşağı.
function deal(top = []) {
  const order = Array.from({ length: 52 }, (_, i) => (i * 23 + 5) % 52);
  top.forEach((c, i) => { const at = order.indexOf(c); [order[51 - i], order[at]] = [c, order[51 - i]]; });
  return order;
}

function gpuName(gl) {
  const info = gl.getExtension('WEBGL_debug_renderer_info');
  return String(gl.getParameter(info ? info.UNMASKED_RENDERER_WEBGL : gl.RENDERER));
}

// Yumuşak kenarlı toz zerresi
function dot() {
  const c = document.createElement('canvas');
  c.width = c.height = 32;
  const g = c.getContext('2d'), r = g.createRadialGradient(16, 16, 0, 16, 16, 16);
  r.addColorStop(0, '#ffff'); r.addColorStop(1, '#fff0');
  g.fillStyle = r; g.fillRect(0, 0, 32, 32);
  return new THREE.CanvasTexture(c);
}

function texture(canvas, aniso) {
  const t = new THREE.CanvasTexture(canvas);
  t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = aniso;
  return t;
}

// Bükülebilen, köşeleri yuvarlatılmış kart. X uzun kenar, Y kalınlık (üst = arka yüz).
function cardGeometry({ L, W, T }) {
  const R = 0.035, us = [];
  for (let i = 0; i <= 4; i++) us.push(-L / 2 + R * (1 - Math.cos((i / 4) * Math.PI / 2)));
  for (let i = 1; i < 14; i++) us.push(-L / 2 + R + ((L - 2 * R) * i) / 14);
  for (let i = 4; i >= 0; i--) us.push(L / 2 - R * (1 - Math.cos((i / 4) * Math.PI / 2)));
  const half = (u) => { const d = Math.abs(u) - (L / 2 - R); return d <= 0 ? W / 2 : W / 2 - R + Math.sqrt(Math.max(0, R * R - d * d)); };
  const pos = [], nor = [], uv = [], idx = [];
  const geo = new THREE.BufferGeometry();
  const strip = (rows, group) => {
    const start = idx.length, base = pos.length / 3;
    rows.forEach((r) => r.forEach(([p, n, q]) => { pos.push(...p); nor.push(...n); uv.push(...q); }));
    for (let i = 0; i < rows.length - 1; i++) { const a = base + i * 2; idx.push(a, a + 1, a + 2, a + 1, a + 3, a + 2); }
    geo.addGroup(start, idx.length - start, group);
  };
  const w = (z) => z / W + 0.5, l = (u) => u / L + 0.5;
  strip(us.map((u) => [-1, 1].map((k) => [[u, T / 2, k * half(u)], [0, 1, 0], [w(k * half(u)), l(u)]])), 0);
  strip(us.map((u) => [1, -1].map((k) => [[u, -T / 2, k * half(u)], [0, -1, 0], [w(-k * half(u)), l(u)]])), 1);
  for (const k of [1, -1]) strip(us.map((u) => [k, -k].map((q) => [[u, (q * T) / 2, k * half(u)], [0, 0, k], [0, 0]])), 2);
  for (const e of [1, -1]) {
    const u = (e * L) / 2, z = half(u);
    strip([-z, z].map((zz) => [e, -e].map((q) => [[u, (q * T) / 2, zz], [e, 0, 0], [0, 0]])), 2);
  }
  geo.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  geo.setAttribute('normal', new THREE.Float32BufferAttribute(nor, 3));
  geo.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
  geo.setIndex(idx);
  return geo;
}

const BEND_HEAD = `
attribute vec4 aPos;  // x, y, z, donus
attribute vec4 aBend; // egim, bukulme, kart no, burulma (isareti: hangi paket)
attribute vec4 aRot;  // kartin uzaydaki donusu (elde yapilan numaralar)
vec3 spin(vec3 v) { vec4 q = normalize(aRot); return v + 2.0 * cross(q.xyz, cross(q.xyz, v) + q.w * v); }
const float HALF_L = 0.44, HALF_W = 0.315;
float twistAt(float u) { // Ic uc tam burulur, dis uc masada kalir
  return abs(aBend.w) * clamp(0.5 - sign(aBend.w) * u / (2.0 * HALF_L), 0.0, 1.0);
}
vec3 bendTurn(vec2 p, float z) {
  float c = cos(aPos.w), s = sin(aPos.w);
  return vec3(p.x * c + z * s, p.y, -p.x * s + z * c);
}
vec3 bendPos(vec3 p) {
  float h = aBend.y * p.x * 0.5;
  float k = abs(h) < 1e-4 ? 1.0 : sin(h) / h;
  float a = aBend.x + h, n = aBend.x + 2.0 * h;
  vec2 q = p.x * k * vec2(cos(a), sin(a)) + p.y * vec2(-sin(n), cos(n));
  vec3 w = spin(bendTurn(q, p.z)) + aPos.xyz;
  if (aBend.w == 0.0) return w;
  float r = twistAt(p.x), rc = cos(r), rs = sin(r), d = HALF_W - w.z; // Uzak uzun kenar etrafinda
  return vec3(w.x, d * rs + w.y * rc, HALF_W - d * rc + w.y * rs);
}
vec3 bendNormal(vec3 n, float u) {
  float a = aBend.x + aBend.y * u, c = cos(a), s = sin(a);
  vec3 w = spin(bendTurn(vec2(n.x * c - n.y * s, n.x * s + n.y * c), n.z));
  float r = twistAt(u), rc = cos(r), rs = sin(r);
  return vec3(w.x, w.y * rc - w.z * rs, w.z * rc + w.y * rs);
}`;
// Kart yüzeyi: gerçek destelerdeki ince keten kabartma ve elde kullanılmış kâğıdın hafif lekesi.
const LINEN = `#include <normal_fragment_maps>
{
  vec2 q = vCard * 330.0;
  float fade = 1.0 - smoothstep(0.25, 0.8, max(fwidth(q.x), fwidth(q.y))); // Uzakta titreşmesin
  float h = sin(q.x) * sin(q.y) * 0.0003 * fade;
  vec3 sx = dFdx(-vViewPosition), sy = dFdy(-vViewPosition), r1 = cross(sy, normal), r2 = cross(normal, sx);
  float det = dot(sx, r1);
  normal = normalize(abs(det) * normal - sign(det) * (dFdx(h) * r1 + dFdy(h) * r2));
  float rim = max(abs(vCard.x) / 0.44, abs(vCard.y) / 0.315);
  float worn = smoothstep(0.93, 1.0, rim) * (0.6 + 0.4 * sin(vCard.x * 61.0 + vCard.y * 47.0));
  diffuseColor.rgb *= 1.0 - 0.13 * worn;
}`;
function bendable(mat, atlas, linen, rim) {
  mat.onBeforeCompile = (sh) => {
    if (linen) {
      sh.vertexShader = sh.vertexShader.replace('#include <common>', '#include <common>\nvarying vec2 vCard;').replace('#include <begin_vertex>', 'vCard = position.xz;\n#include <begin_vertex>');
      sh.fragmentShader = sh.fragmentShader.replace('#include <common>', '#include <common>\nvarying vec2 vCard;').replace('#include <normal_fragment_maps>', LINEN);
    }
    sh.vertexShader = sh.vertexShader
      .replace('#include <common>', `#include <common>${BEND_HEAD}`)
      .replace('#include <beginnormal_vertex>', 'vec3 objectNormal = bendNormal(normal, position.x);')
      .replace('#include <begin_vertex>', 'vec3 transformed = bendPos(position);');
    if (rim) { // Destenin yanında kartlar tek tek seçilsin
      sh.vertexShader = sh.vertexShader.replace('#include <common>', '#include <common>\nvarying float vRim; varying float vLayer;')
        .replace('#include <uv_vertex>', '#include <uv_vertex>\nvRim = position.y / 0.0015; vLayer = fract(sin(aBend.z * 12.9898) * 43758.5453);');
      sh.fragmentShader = sh.fragmentShader.replace('#include <common>', '#include <common>\nvarying float vRim; varying float vLayer;')
        .replace('#include <color_fragment>', `#include <color_fragment>
          float gap = smoothstep(0.45, 1.0, abs(vRim)) * (1.0 - smoothstep(0.8, 2.5, fwidth(vRim)));
          diffuseColor.rgb *= (0.68 + 0.42 * vLayer * vLayer) * (1.0 - 0.5 * gap);`);
    }
    if (atlas) {
      sh.vertexShader = sh.vertexShader.replace('#include <uv_vertex>', `#include <uv_vertex>
        vMapUv = (uv + vec2(mod(aBend.z, 13.0), floor(aBend.z / 13.0))) / vec2(13.0, 4.0);`);
    }
  };
  mat.customProgramCacheKey = () => `bend${atlas ? 1 : 0}${linen ? 1 : 0}${rim ? 1 : 0}`;
  return mat;
}

// Deri: gözenek ve ince kırışıklar, ışığın deride hafif kızarması. Hazır doku kullanılmaz.
function skin(mat) {
  mat.roughness = 0.52;
  mat.onBeforeCompile = (sh) => {
    sh.vertexShader = sh.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vRest;')
      .replace('#include <begin_vertex>', '#include <begin_vertex>\nvRest = position;');
    sh.fragmentShader = sh.fragmentShader.replace('#include <common>', `#include <common>
      varying vec3 vRest;
      float h31(vec3 p) { p = fract(p * vec3(0.1031, 0.1030, 0.0973)); p += dot(p, p.yxz + 33.33); return fract((p.x + p.y) * p.z); }
      float vn(vec3 p) {
        vec3 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f);
        return mix(mix(mix(h31(i), h31(i + vec3(1,0,0)), f.x), mix(h31(i + vec3(0,1,0)), h31(i + vec3(1,1,0)), f.x), f.y),
                   mix(mix(h31(i + vec3(0,0,1)), h31(i + vec3(1,0,1)), f.x), mix(h31(i + vec3(0,1,1)), h31(i + vec3(1,1,1)), f.x), f.y), f.z);
      }
      float skinH(vec3 p) { return vn(p * vec3(110.0, 190.0, 110.0)) * 0.6 + vn(p * vec3(260.0, 300.0, 260.0)) * 0.4; }`)
      .replace('#include <color_fragment>', `#include <color_fragment>
      { // Derinin altındaki kan: düzensiz kızarıklık, soluk bölgeler, küçük lekeler
        float a = vn(vRest * 9.0), b = vn(vRest * 26.0 + 7.0), c = vn(vRest * 85.0 + 3.0);
        diffuseColor.rgb *= mix(vec3(0.93, 0.98, 1.03), vec3(1.07, 0.90, 0.84), smoothstep(0.25, 0.8, a * 0.6 + b * 0.4));
        diffuseColor.rgb *= 1.0 - 0.16 * smoothstep(0.70, 0.86, c) * b;
      }`)
      .replace('#include <normal_fragment_maps>', `#include <normal_fragment_maps>
      {
        float h = skinH(vRest) * 0.0013;
        vec3 sx = dFdx(-vViewPosition), sy = dFdy(-vViewPosition);
        vec3 r1 = cross(sy, normal), r2 = cross(normal, sx);
        float det = dot(sx, r1);
        vec3 grad = sign(det) * (dFdx(h) * r1 + dFdy(h) * r2);
        normal = normalize(abs(det) * normal - grad);
      }`)
      .replace('#include <lights_fragment_end>', `#include <lights_fragment_end>
      {
        float lum = dot(reflectedLight.directDiffuse, vec3(0.333));
        float edge = smoothstep(0.0, 0.10, lum) * (1.0 - smoothstep(0.10, 0.42, lum)); // Gölge sınırı kızarır
        reflectedLight.directDiffuse += vec3(0.035, 0.007, 0.003) * edge;
        float face = smoothstep(0.12, 0.6, dot(normal, normalize(vViewPosition)));
        reflectedLight.directSpecular = min(reflectedLight.directSpecular * (0.6 + 0.8 * vn(vRest * 60.0)), vec3(0.03 + 0.07 * face)); // Dar açıda beyaz leke olmasın
      }`);
  };
}

export async function createStage(canvas) {
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: false, powerPreference: 'high-performance' });
  renderer.shadowMap.enabled = true;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.15;
  renderer.shadowMap.type = THREE.PCFShadowMap;
  const image = createImage(renderer);
  const aniso = Math.min(16, renderer.capabilities.getMaxAnisotropy());

  const gltf = new GLTFLoader(), tex = new THREE.TextureLoader();
  const load = async (name, rx, ry) => {
    const [map, normalMap, roughnessMap] = await Promise.all(['', '_normal', '_puruz'].map((s) => tex.loadAsync(`${DIR}${name}${s}.jpg`)));
    map.colorSpace = THREE.SRGBColorSpace;
    for (const t of [map, normalMap, roughnessMap]) { t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(rx, ry); t.anisotropy = aniso; t.flipY = name !== 'ahsap'; }
    return { map, normalMap, roughnessMap };
  };
  const [size, eller, oda, wood, wall] = await Promise.all([
    fetch(`${DIR}riffle.json`).then((r) => r.json()),
    gltf.loadAsync(`${DIR}eller.glb`), gltf.loadAsync(`${DIR}oda.glb`),
    load('ahsap', 1, 1), load('duvar', 3, 2.2),
  ]);

  const scene = new THREE.Scene();
  scene.background = new THREE.Color('#000');
  scene.fog = new THREE.FogExp2('#020302', 0.085);
  const pmrem = new THREE.PMREMGenerator(renderer); // Kart ve deride hafif yansıma
  scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
  scene.environmentIntensity = 0.07;
  pmrem.dispose();
  const camera = new THREE.PerspectiveCamera(40, 1, 0.1, 40);

  // Tek ampul masanın üstünde. Geri kalan her şey karanlıkta.
  const lamp = new THREE.SpotLight('#ffe3bd', 100, 14, 0.52, 0.75, 2);
  lamp.position.set(0.25, 4.6, 0.35);
  lamp.target.position.set(0, 0, -0.15);
  lamp.castShadow = true;
  lamp.shadow.mapSize.set(4096, 4096);
  lamp.shadow.radius = 2.5;
  lamp.shadow.camera.near = 2; lamp.shadow.camera.far = 7;
  lamp.shadow.bias = -0.0006; lamp.shadow.normalBias = 0.006;
  const damp = new THREE.PointLight('#92a39b', 24, 11, 1.7); // Arkadaki ıslak duvarda soluk ışık
  damp.position.set(-1.2, 2.3, -4.6);
  const fill = new THREE.DirectionalLight('#c9b492', 0.42); // Kartların ön kenarları okunsun
  fill.position.set(0.6, 1.1, 3);
  scene.add(fill);
  scene.add(lamp, lamp.target, damp, new THREE.HemisphereLight('#5d6f78', '#2a1a10', 0.28));

  const woodMat = new THREE.MeshStandardMaterial({ ...wood, color: '#a9aaa2', normalScale: new THREE.Vector2(1.3, 1.3) });
  oda.scene.traverse((o) => {
    if (!o.isMesh) return;
    o.castShadow = o.receiveShadow = true;
    if (o.material.name === 'Ahsap') o.material = woodMat;
  });
  scene.add(oda.scene);
  const wallMat = new THREE.MeshStandardMaterial({ ...wall, normalScale: new THREE.Vector2(1.6, 1.6) });
  for (const [x, z, ry] of [[0, -6.6, 0], [0, 7.5, Math.PI], [-9, 0, Math.PI / 2], [9, 0, -Math.PI / 2]]) {
    const m = new THREE.Mesh(new THREE.PlaneGeometry(20, 14), wallMat);
    m.position.set(x, 0, z); m.rotation.y = ry;
    scene.add(m);
  }

  const mixer = new THREE.AnimationMixer(eller.scene);
  eller.scene.traverse((o) => { if (o.isMesh) { o.castShadow = o.receiveShadow = true; o.frustumCulled = false; if (o.material.name === 'Deri') skin(o.material); } });
  scene.add(eller.scene);

  // Kartlar: tek geometri, 52 kopya. Yüzler tek dokuda.
  const cw = 252, ch = 352, atlas = document.createElement('canvas'), back = document.createElement('canvas');
  atlas.width = cw * 13; atlas.height = ch * 4; back.width = cw * 2; back.height = ch * 2;
  const g = atlas.getContext('2d'), backMap = texture(back, aniso), faceMap = texture(atlas, aniso);
  const edge = new THREE.MeshStandardMaterial({ roughness: 0.8 });
  // Destenin görünüşü: arka, yüzler ve kenar rengi yeniden çizilir.
  async function dress(deck) {
    const b = await backCanvas(deck);
    back.getContext('2d').drawImage(b, 0, 0, back.width, back.height);
    SUITS.forEach((s, r) => RANKS.forEach((k, c) => g.drawImage(faceCanvas(k + s, deck), c * cw, (3 - r) * ch, cw, ch)));
    edge.color.set(deck.paper).multiplyScalar(0.62);
    backMap.needsUpdate = faceMap.needsUpdate = true;
  }
  await dress(loadDeck());
  const geo = cardGeometry(size);
  const aPos = new THREE.InstancedBufferAttribute(new Float32Array(52 * 4), 4);
  const aBend = new THREE.InstancedBufferAttribute(new Float32Array(52 * 4), 4);
  const aRot = new THREE.InstancedBufferAttribute(new Float32Array(52 * 4), 4);
  aRot.setUsage(THREE.DynamicDrawUsage);
  geo.setAttribute('aRot', aRot);
  aPos.setUsage(THREE.DynamicDrawUsage); aBend.setUsage(THREE.DynamicDrawUsage);
  geo.setAttribute('aPos', aPos); geo.setAttribute('aBend', aBend);
  const cards = new THREE.InstancedMesh(geo, [
    bendable(new THREE.MeshStandardMaterial({ map: backMap, roughness: 0.4, color: '#d9d2c2' }), false, true),
    bendable(new THREE.MeshStandardMaterial({ map: faceMap, roughness: 0.4, color: '#d9d2c2' }), true, true),
    bendable(edge, false, false, true),
  ], 52);
  for (let i = 0; i < 52; i++) cards.setMatrixAt(i, new THREE.Matrix4());
  cards.frustumCulled = false;
  cards.castShadow = cards.receiveShadow = true;
  cards.customDepthMaterial = bendable(new THREE.MeshDepthMaterial({ depthPacking: THREE.RGBADepthPacking }));
  scene.add(cards);

  // Işık hüzmesinde toz
  const dust = new THREE.BufferGeometry(), dp = new Float32Array(150 * 3);
  for (let i = 0; i < dp.length; i += 3) { dp[i] = (Math.random() - 0.5) * 4; dp[i + 1] = Math.random() * 2.4; dp[i + 2] = (Math.random() - 0.5) * 3.4; }
  dust.setAttribute('position', new THREE.BufferAttribute(dp, 3));
  const motes = new THREE.Points(dust, new THREE.PointsMaterial({ color: '#c9ab78', size: 0.012, map: dot(), transparent: true, opacity: 0.35, depthWrite: false }));
  scene.add(motes);

  // Numaralar: hareket dosyaları ilk seçildiğinde yüklenir.
  const cache = new Map();
  let trick = null, meta = size, show = false, light = 1; // light: havadaki kartlar ampule daha yakın
  async function loadTrick(info) {
    if (!cache.has(info.id)) {
      const files = info.id === 'riffle' ? ['riffle.json', 'kartlar.bin', 'riffle.glb'] : [`${info.id}.json`, `${info.id}.bin`, `${info.id}.glb`];
      const job = Promise.all([
        fetch(DIR + files[0]).then((r) => r.json()), fetch(DIR + files[1]).then((r) => r.arrayBuffer()),
        files[2] ? gltf.loadAsync(DIR + files[2]).then((m) => m.animations) : eller.animations,
      ]).then(([m, buf, clips]) => ({ meta: m, frames: new Float32Array(buf), clips, order: deal(info.top) }));
      cache.set(info.id, job);
      job.catch(() => cache.delete(info.id));
    }
    const next = await cache.get(info.id);
    mixer.stopAllAction();
    next.clips.forEach((c) => mixer.clipAction(c).setLoop(THREE.LoopOnce).play());
    trick = next; meta = next.meta; light = info.light ?? 1; views = { ...VIEWS, ...info.views }; show = false;
    eller.scene.visible = true;
    view(info.start ?? 'karsi');
  }

  function pose(t) {
    if (show) return;
    const { frames, order } = trick, S = meta.alan, N = 52 * S;
    const f = Math.min(meta.kare - 1, Math.max(0, t * meta.fps)), a = Math.floor(f), b = Math.min(meta.kare - 1, a + 1), k = f - a;
    for (let i = 0; i < 52; i++) {
      const p = a * N + i * S, q = b * N + i * S, v = (n) => frames[p + n] + (frames[q + n] - frames[p + n]) * k;
      // Blender (x, y, z) -> three (x, z, -y)
      if (S === 7) {
        aPos.setXYZW(i, v(0), v(2) + meta.T / 2, -v(1), v(5));
        aBend.setXYZW(i, v(3), v(4), order[i], v(6));
        aRot.setXYZW(i, 0, 0, 0, 1);
      } else {
        aPos.setXYZW(i, v(0), v(2), -v(1), 0);
        aBend.setXYZW(i, 0, v(3), order[i], 0);
        aRot.setXYZW(i, v(4), v(6), -v(5), v(7));
      }
    }
    aPos.needsUpdate = aBend.needsUpdate = aRot.needsUpdate = true;
    mixer.setTime(Math.min(t, meta.sure - 1e-3));
  }

  // Deste tasarlarken: eller çekilir, masada birkaç kart ve deste durur.
  function display(on) {
    show = on;
    eller.scene.visible = !on;
    if (!on) { view('karsi'); return; }
    const faces = [0, 13, 45, 32, 22]; // Maça as, kupa as, sinek 7, karo 7, kupa 10
    for (let i = 0; i < 52; i++) {
      const up = i >= 47, k = i - 49;
      if (up) aPos.setXYZW(i, 0.55 + k * 0.34, 0.006 + (k + 2) * 0.004, 0.42 + Math.abs(k) * 0.02, Math.PI / 2 - k * 0.09);
      else if (i >= 42) aPos.setXYZW(i, -1.0 + (i - 42) * 0.26, 0.006 + (i - 42) * 0.004, -0.42, Math.PI / 2 - (i - 44) * 0.07);
      else aPos.setXYZW(i, -0.92, 0.002 + i * size.T, 0.45, Math.PI / 2 + 0.12);
      aBend.setXYZW(i, 0, 0, up ? faces[i - 47] : i, 0);
      aRot.setXYZW(i, up ? 1 : 0, 0, 0, up ? 0 : 1);
    }
    aPos.needsUpdate = aBend.needsUpdate = aRot.needsUpdate = true;
    view('deste');
  }

  // Kamera: bakış noktası etrafında sınırlı döndürme
  const goal = { pos: new THREE.Vector3(), at: new THREE.Vector3() }, look = new THREE.Vector3();
  let yaw = 0, pitch = 0, first = true, views = VIEWS;
  function view(name) {
    goal.pos.fromArray(views[name].pos); goal.at.fromArray(views[name].at); yaw = pitch = 0;
  }
  view('karsi');
  let drag = null;
  canvas.addEventListener('pointerdown', (e) => { drag = [e.clientX, e.clientY]; canvas.setPointerCapture(e.pointerId); });
  canvas.addEventListener('pointerup', () => { drag = null; });
  canvas.addEventListener('pointercancel', () => { drag = null; });
  canvas.addEventListener('pointermove', (e) => {
    if (!drag) return;
    yaw = Math.max(-1.1, Math.min(1.1, yaw - (e.clientX - drag[0]) * 0.005));
    pitch = Math.max(-0.45, Math.min(0.5, pitch + (e.clientY - drag[1]) * 0.004));
    drag = [e.clientX, e.clientY];
  });

  let scale = 1, slow = 0, fast = 0;
  // Kare süresi uzarsa çözünürlüğü azaltır, rahatlarsa geri yükseltir.
  function adapt(dt) {
    if (dt > 0.09) return; // Sekme arka plandayken gelen aralıklar sayılmaz
    slow = dt > 0.026 ? slow + 1 : 0; fast = dt < 0.0185 ? fast + 1 : 0;
    const next = slow > 40 ? Math.max(MIN_SCALE, scale - 0.1) : fast > 900 ? Math.min(1, scale + 0.1) : scale;
    if (slow > 40 || fast > 900) slow = fast = 0;
    if (next !== scale) { scale = next; resize(); }
  }
  function resize() {
    const w = innerWidth, h = innerHeight;
    renderer.setPixelRatio(Math.min(devicePixelRatio, 2) * scale);
    renderer.setSize(w, h, false);
    image.resize(canvas.width, canvas.height);
    camera.aspect = w / h;
    camera.fov = camera.aspect > 1.3 ? 40 : 2 * Math.atan(Math.tan(0.349) * (1.3 / camera.aspect)) * 57.3;
    camera.setViewOffset(w, h, 0, h * 0.07, w, h); // Alttaki düğmelere yer aç
    first = true;
  }
  addEventListener('resize', resize);
  resize();

  const want = new THREE.Vector3(), sph = new THREE.Spherical();
  return {
    get duration() { return meta.sure; },
    load: loadTrick, dress, display,
    gpu: gpuName(renderer.getContext()),
    view,
    render(t, now, dt) {
      adapt(dt);
      pose(t);
      sph.setFromVector3(want.copy(goal.pos).sub(goal.at));
      sph.theta += yaw; sph.phi = Math.min(1.45, Math.max(0.15, sph.phi - pitch));
      want.setFromSpherical(sph).add(goal.at);
      const k = first ? 1 : 1 - Math.exp(-dt * 6);
      first = false;
      camera.position.lerp(want, k); look.lerp(goal.at, k); camera.lookAt(look);
      const s = now / 1000;
      lamp.intensity = 100 * (show ? 1 : light) * (1 + 0.025 * Math.sin(s * 11) * Math.sin(s * 3.1) - (Math.sin(s * 0.9) * Math.sin(s * 2.3) > 0.93 ? 0.3 : 0));
      motes.position.set(Math.sin(s * 0.11) * 0.15, Math.sin(s * 0.17) * 0.1, Math.cos(s * 0.09) * 0.15);
      image.render(scene, camera, camera.position.distanceTo(look), now);
    },
    measure(n = 60) {
      const gl = renderer.getContext(), px = new Uint8Array(4), t = performance.now();
      for (let i = 0; i < n; i++) { pose((i / n) * meta.sure); image.render(scene, camera, 3); gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, px); }
      return { ms: (performance.now() - t) / n, calls: renderer.info.render.calls, triangles: renderer.info.render.triangles, size: [canvas.width, canvas.height] };
    },
  };
}
