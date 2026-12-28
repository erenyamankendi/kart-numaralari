// Karanlık bodrum: masa, eller, kartlar. show(t) her anı doğrudan kurar, bu yüzden zaman iki yöne de akar.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { faceCanvas, backCanvas } from './kartyuzu.js';

const DIR = 'bodrum/';
const ROWS = 500; // İç çözünürlük: kaba görünüm ve Intel için düşük yük
const SUITS = ['S', 'H', 'D', 'C'], RANKS = ['A', '2', '3', '4', '5', '6', '7', '8', '9', '10', 'J', 'Q', 'K'];

export const VIEWS = {
  karsi: { name: 'Karşıdan', pos: [0, 1.62, 3.05], at: [0, 0.26, -0.2] },
  kendi: { name: 'Kendi gözünden', pos: [0, 2.6, -2.3], at: [0, 0.02, -0.12] },
  yakin: { name: 'Yakından', pos: [0.5, 0.85, 1.55], at: [0, 0.16, 0] },
};

function gpuName(gl) {
  const info = gl.getExtension('WEBGL_debug_renderer_info');
  return String(gl.getParameter(info ? info.UNMASKED_RENDERER_WEBGL : gl.RENDERER));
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
  strip(us.map((u) => [1, -1].map((k) => [[u, -T / 2, k * half(u)], [0, -1, 0], [w(k * half(u)), l(u)]])), 1);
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
attribute vec3 aBend; // egim, bukulme, kart no
vec3 bendTurn(vec2 p, float z) {
  float c = cos(aPos.w), s = sin(aPos.w);
  return vec3(p.x * c + z * s, p.y, -p.x * s + z * c);
}
vec3 bendPos(vec3 p) {
  float h = aBend.y * p.x * 0.5;
  float k = abs(h) < 1e-4 ? 1.0 : sin(h) / h;
  float a = aBend.x + h, n = aBend.x + 2.0 * h;
  vec2 q = p.x * k * vec2(cos(a), sin(a)) + p.y * vec2(-sin(n), cos(n));
  return bendTurn(q, p.z) + aPos.xyz;
}
vec3 bendNormal(vec3 n, float u) {
  float a = aBend.x + aBend.y * u, c = cos(a), s = sin(a);
  return bendTurn(vec2(n.x * c - n.y * s, n.x * s + n.y * c), n.z);
}`;
function bendable(mat, atlas) {
  mat.onBeforeCompile = (sh) => {
    sh.vertexShader = sh.vertexShader
      .replace('#include <common>', `#include <common>${BEND_HEAD}`)
      .replace('#include <beginnormal_vertex>', 'vec3 objectNormal = bendNormal(normal, position.x);')
      .replace('#include <begin_vertex>', 'vec3 transformed = bendPos(position);');
    if (atlas) {
      sh.vertexShader = sh.vertexShader.replace('#include <uv_vertex>', `#include <uv_vertex>
        vMapUv = (uv + vec2(mod(aBend.z, 13.0), floor(aBend.z / 13.0))) / vec2(13.0, 4.0);`);
    }
  };
  mat.customProgramCacheKey = () => `bend${atlas ? 1 : 0}`;
  return mat;
}

export async function createStage(canvas) {
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: false, powerPreference: 'low-power' });
  renderer.shadowMap.enabled = true;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.15;
  const aniso = Math.min(4, renderer.capabilities.getMaxAnisotropy());

  const gltf = new GLTFLoader(), tex = new THREE.TextureLoader();
  const load = async (name, rx, ry) => {
    const [map, normalMap, roughnessMap] = await Promise.all(['', '_normal', '_puruz'].map((s) => tex.loadAsync(`${DIR}${name}${s}.jpg`)));
    map.colorSpace = THREE.SRGBColorSpace;
    for (const t of [map, normalMap, roughnessMap]) { t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(rx, ry); t.anisotropy = aniso; t.flipY = name !== 'ahsap'; }
    return { map, normalMap, roughnessMap };
  };
  const [meta, buf, eller, oda, wood, wall] = await Promise.all([
    fetch(`${DIR}riffle.json`).then((r) => r.json()),
    fetch(`${DIR}kartlar.bin`).then((r) => r.arrayBuffer()),
    gltf.loadAsync(`${DIR}eller.glb`), gltf.loadAsync(`${DIR}oda.glb`),
    load('ahsap', 1, 1), load('duvar', 3, 2.2),
  ]);
  const frames = new Float32Array(buf);

  const scene = new THREE.Scene();
  scene.background = new THREE.Color('#000');
  scene.fog = new THREE.FogExp2('#020302', 0.085);
  const camera = new THREE.PerspectiveCamera(40, 1, 0.1, 40);

  // Tek ampul masanın üstünde. Geri kalan her şey karanlıkta.
  const lamp = new THREE.SpotLight('#ffe3bd', 100, 14, 0.52, 0.75, 2);
  lamp.position.set(0.25, 4.6, 0.35);
  lamp.target.position.set(0, 0, -0.15);
  lamp.castShadow = true;
  lamp.shadow.mapSize.set(1024, 1024);
  lamp.shadow.camera.near = 2; lamp.shadow.camera.far = 7;
  lamp.shadow.bias = -0.0006; lamp.shadow.normalBias = 0.006;
  const damp = new THREE.PointLight('#7fa394', 26, 11, 1.7); // Arkadaki ıslak duvarda soluk ışık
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
  eller.animations.forEach((c) => mixer.clipAction(c).setLoop(THREE.LoopOnce).play());
  mixer.addEventListener('finished', () => {});
  eller.scene.traverse((o) => { if (o.isMesh) { o.castShadow = o.receiveShadow = true; o.frustumCulled = false; } });
  scene.add(eller.scene);

  // Kartlar: tek geometri, 52 kopya. Yüzler tek dokuda.
  const cw = 156, ch = 218, atlas = document.createElement('canvas');
  atlas.width = cw * 13; atlas.height = ch * 4;
  const g = atlas.getContext('2d');
  SUITS.forEach((s, r) => RANKS.forEach((k, c) => g.drawImage(faceCanvas(k + s), c * cw, (3 - r) * ch, cw, ch)));
  const geo = cardGeometry(meta);
  const aPos = new THREE.InstancedBufferAttribute(new Float32Array(52 * 4), 4);
  const aBend = new THREE.InstancedBufferAttribute(new Float32Array(52 * 3), 3);
  aPos.setUsage(THREE.DynamicDrawUsage); aBend.setUsage(THREE.DynamicDrawUsage);
  geo.setAttribute('aPos', aPos); geo.setAttribute('aBend', aBend);
  const cards = new THREE.InstancedMesh(geo, [
    bendable(new THREE.MeshStandardMaterial({ map: texture(backCanvas(), aniso), roughness: 0.55, color: '#d9d2c2' })),
    bendable(new THREE.MeshStandardMaterial({ map: texture(atlas, aniso), roughness: 0.55, color: '#d9d2c2' }), true),
    bendable(new THREE.MeshStandardMaterial({ color: '#b9ae98', roughness: 0.8 })),
  ], 52);
  for (let i = 0; i < 52; i++) cards.setMatrixAt(i, new THREE.Matrix4());
  cards.frustumCulled = false;
  cards.castShadow = cards.receiveShadow = true;
  cards.customDepthMaterial = bendable(new THREE.MeshDepthMaterial({ depthPacking: THREE.RGBADepthPacking }));
  scene.add(cards);
  const order = Array.from({ length: 52 }, (_, i) => (i * 23 + 5) % 52); // Deste karışık başlar

  // Işık hüzmesinde toz
  const dust = new THREE.BufferGeometry(), dp = new Float32Array(150 * 3);
  for (let i = 0; i < dp.length; i += 3) { dp[i] = (Math.random() - 0.5) * 4; dp[i + 1] = Math.random() * 2.4; dp[i + 2] = (Math.random() - 0.5) * 3.4; }
  dust.setAttribute('position', new THREE.BufferAttribute(dp, 3));
  const motes = new THREE.Points(dust, new THREE.PointsMaterial({ color: '#c9ab78', size: 0.011, transparent: true, opacity: 0.4 }));
  scene.add(motes);

  const S = 6, N = 52 * S;
  function pose(t) {
    const f = Math.min(meta.kare - 1, Math.max(0, t * meta.fps)), a = Math.floor(f), b = Math.min(meta.kare - 1, a + 1), k = f - a;
    for (let i = 0; i < 52; i++) {
      const p = a * N + i * S, q = b * N + i * S, v = (n) => frames[p + n] + (frames[q + n] - frames[p + n]) * k;
      aPos.setXYZW(i, v(0), v(2) + meta.T / 2, -v(1), v(5)); // Blender (x, y, z) -> three (x, z, -y)
      aBend.setXYZ(i, v(3), v(4), order[i]);
    }
    aPos.needsUpdate = aBend.needsUpdate = true;
    mixer.setTime(Math.min(t, meta.sure - 1e-3));
  }

  // Kamera: bakış noktası etrafında sınırlı döndürme
  const goal = { pos: new THREE.Vector3(), at: new THREE.Vector3() }, look = new THREE.Vector3();
  let yaw = 0, pitch = 0, first = true;
  function view(name) {
    goal.pos.fromArray(VIEWS[name].pos); goal.at.fromArray(VIEWS[name].at); yaw = pitch = 0;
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

  function resize() {
    const w = innerWidth, h = innerHeight;
    renderer.setPixelRatio(Math.min(1, ROWS / h));
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.fov = camera.aspect > 1.3 ? 40 : 2 * Math.atan(Math.tan(0.349) * (1.3 / camera.aspect)) * 57.3;
    camera.setViewOffset(w, h, 0, h * 0.07, w, h); // Alttaki düğmelere yer aç
    first = true;
  }
  addEventListener('resize', resize);
  resize();

  const want = new THREE.Vector3(), sph = new THREE.Spherical();
  return {
    duration: meta.sure,
    gpu: gpuName(renderer.getContext()),
    view,
    render(t, now, dt) {
      pose(t);
      sph.setFromVector3(want.copy(goal.pos).sub(goal.at));
      sph.theta += yaw; sph.phi = Math.min(1.45, Math.max(0.15, sph.phi - pitch));
      want.setFromSpherical(sph).add(goal.at);
      const k = first ? 1 : 1 - Math.exp(-dt * 6);
      first = false;
      camera.position.lerp(want, k); look.lerp(goal.at, k); camera.lookAt(look);
      const s = now / 1000;
      lamp.intensity = 100 * (1 + 0.025 * Math.sin(s * 11) * Math.sin(s * 3.1) - (Math.sin(s * 0.9) * Math.sin(s * 2.3) > 0.93 ? 0.3 : 0));
      motes.position.set(Math.sin(s * 0.11) * 0.15, Math.sin(s * 0.17) * 0.1, Math.cos(s * 0.09) * 0.15);
      renderer.render(scene, camera);
    },
    measure(n = 60) {
      const gl = renderer.getContext(), px = new Uint8Array(4), t = performance.now();
      for (let i = 0; i < n; i++) { pose((i / n) * meta.sure); renderer.render(scene, camera); gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, px); }
      return { ms: (performance.now() - t) / n, calls: renderer.info.render.calls, triangles: renderer.info.render.triangles, size: [canvas.width, canvas.height] };
    },
  };
}
