// 3D masa: kartları tutar ve hareket ettirir. Numaranın kurallarını bilmez.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { faceTexture, backTexture } from './kartyuzu.js';

const STEP = 0.006;                 // Üst üste kartların arası
const DECK = { x: 2.05, z: 0.85 };  // Kapalı destenin yeri
const COL_X = 1.12, ROW_Z = 0.37, TOP_Z = -1.5;
const FAST = matchMedia('(prefers-reduced-motion: reduce)').matches ? 0.02 : 1;
const ease = (t) => t * t * (3 - 2 * t);
const lerp = (a, b, t) => a + (b - a) * t;

function gpuName(gl) {
  const info = gl.getExtension('WEBGL_debug_renderer_info');
  const full = String(gl.getParameter(info ? info.UNMASKED_RENDERER_WEBGL : gl.RENDERER));
  // "ANGLE (Intel, Intel(R) UHD Graphics (0x...) Direct3D11 ...)" -> "Intel(R) UHD Graphics"
  return full.match(/^ANGLE \([^,]+, (.+?)(?: \(0x| Direct3D|,)/)?.[1] ?? full;
}

export async function createStage(canvas) {
  // low-power: Windows'ta tarayıcıdan tümleşik Intel ekran kartını ister.
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: 'low-power' });
  renderer.shadowMap.enabled = true;
  renderer.toneMapping = THREE.NeutralToneMapping;
  const aniso = Math.min(8, renderer.capabilities.getMaxAnisotropy());

  const scene = new THREE.Scene();
  scene.background = new THREE.Color('#a9b8c6');
  const pmrem = new THREE.PMREMGenerator(renderer);
  scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
  scene.environmentIntensity = 0.55;
  pmrem.dispose();
  const sun = new THREE.DirectionalLight('#fff3df', 2.1);
  sun.position.set(-3, 6, -1.5);
  sun.castShadow = true;
  sun.shadow.mapSize.set(2048, 2048);
  Object.assign(sun.shadow.camera, { left: -3.6, right: 3.6, top: 3.6, bottom: -3.6, near: 1, far: 12 });
  sun.shadow.normalBias = 0.004;
  scene.add(sun);
  const camera = new THREE.PerspectiveCamera(36, 1, 1, 30);

  const loader = new GLTFLoader();
  const [kart, masa] = await Promise.all(['models/kart.glb', 'models/masa.glb'].map((u) => loader.loadAsync(u)));
  masa.scene.scale.setScalar(0.68);
  masa.scene.traverse((o) => { if (o.isMesh) o.receiveShadow = true; });
  scene.add(masa.scene);

  const backMat = new THREE.MeshStandardMaterial({ map: backTexture(aniso), roughness: 0.5 });
  const glowGeo = new THREE.PlaneGeometry(0.72, 0.97).rotateX(-Math.PI / 2);
  const glowMat = new THREE.MeshBasicMaterial({ color: '#ffc83d', side: THREE.DoubleSide });

  const cards = new Map(); // id -> { group, meshes, glow, x, y, z, turn, bend }
  let tweens = [];
  let dirty = true;

  function apply(c) {
    c.group.position.set(c.x, c.y, c.z);
    c.group.rotation.z = c.turn; // 0 yüzü açık, PI kapalı
    for (const m of c.meshes) if (m.morphTargetInfluences) m.morphTargetInfluences[0] = c.bend;
    dirty = true;
  }

  function makeCard(id) {
    const group = new THREE.Group();
    const model = kart.scene.clone(true);
    const meshes = [];
    model.traverse((o) => {
      if (!o.isMesh) return;
      o.castShadow = o.receiveShadow = true;
      o.userData.card = id;
      if (o.material.name === 'On') o.material = new THREE.MeshStandardMaterial({ map: faceTexture(id, aniso), roughness: 0.5 });
      else if (o.material.name === 'Arka') o.material = backMat;
      meshes.push(o);
    });
    const glow = new THREE.Mesh(glowGeo, glowMat);
    glow.position.y = -0.003;
    glow.visible = false;
    group.add(model, glow);
    scene.add(group);
    return { group, meshes, glow, x: 0, y: 0, z: 0, turn: Math.PI, bend: 0 };
  }

  function animate(dur, delay, fn) {
    return new Promise((resolve) => tweens.push({ dur: Math.max(1, dur * FAST), wait: delay * FAST, start: null, fn, resolve }));
  }

  function move(id, to, { dur = 420, delay = 0, lift = 0.3, bend = 0.6 } = {}) {
    const c = cards.get(id);
    let from;
    return animate(dur, delay, (t) => {
      from ??= { x: c.x, y: c.y, z: c.z, turn: c.turn };
      const e = ease(t), hump = Math.sin(Math.PI * t);
      for (const k of ['x', 'z', 'turn']) c[k] = lerp(from[k], to[k] ?? from[k], e);
      c.y = lerp(from.y, to.y ?? from.y, e) + hump * lift;
      c.bend = hump * bend;
      apply(c);
    });
  }

  function frame(now) {
    requestAnimationFrame(frame);
    if (tweens.length) {
      const done = [];
      for (const w of tweens) {
        w.start ??= now + w.wait;
        if (now < w.start) continue;
        const t = Math.min(1, (now - w.start) / w.dur);
        w.fn(t);
        if (t === 1) done.push(w);
      }
      tweens = tweens.filter((w) => !done.includes(w));
      done.forEach((w) => w.resolve());
    }
    // Hareket yokken çizim yapılmaz; tümleşik ekran kartı boşa çalışmaz.
    if (dirty) { dirty = false; renderer.render(scene, camera); stage.frames++; }
  }

  function resize() {
    const { clientWidth: w, clientHeight: h } = canvas.parentElement;
    if (!w || !h) return;
    renderer.setPixelRatio(Math.min(devicePixelRatio, 1.5));
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    const k = Math.max(1, 1.28 / camera.aspect); // Dar ekranda uzaklaş
    camera.position.set(0, 5.6 * k, 4.1 * k);
    camera.lookAt(0, 0, 0.12);
    camera.updateProjectionMatrix();
    dirty = true;
  }
  new ResizeObserver(resize).observe(canvas.parentElement);
  resize();

  const ray = new THREE.Raycaster();
  let onPick = null;
  function hit(e) {
    const r = canvas.getBoundingClientRect();
    ray.setFromCamera(new THREE.Vector2(((e.clientX - r.left) / r.width) * 2 - 1, 1 - ((e.clientY - r.top) / r.height) * 2), camera);
    const meshes = [...cards.values()].flatMap((c) => c.meshes);
    return ray.intersectObjects(meshes, false)[0]?.object.userData.card;
  }
  canvas.addEventListener('pointermove', (e) => { canvas.style.cursor = onPick && hit(e) ? 'pointer' : ''; });
  canvas.addEventListener('click', (e) => { const id = onPick && hit(e); if (id) onPick(id); });

  const deckY = (i, n) => 0.004 + (n - 1 - i) * STEP;

  const stage = {
    frames: 0,
    gpu: gpuName(renderer.getContext()),

    // Yarım kalan hareketleri bırakır ve kartları kapalı deste yapar.
    reset(packet) {
      tweens = [];
      onPick = null;
      for (const [id, c] of cards) {
        if (packet.includes(id)) continue;
        scene.remove(c.group);
        for (const m of c.meshes) if (m.material.map && m.material !== backMat) { m.material.map.dispose(); m.material.dispose(); }
        cards.delete(id);
      }
      packet.forEach((id, i) => {
        if (!cards.has(id)) cards.set(id, makeCard(id));
        const c = cards.get(id);
        Object.assign(c, { x: DECK.x, y: deckY(i, packet.length), z: DECK.z, turn: Math.PI, bend: 0 });
        c.glow.visible = false;
        apply(c);
      });
    },

    deal(columns) {
      const jobs = [];
      columns.forEach((col, ci) => col.forEach((id, ri) => jobs.push(
        move(id, { x: (ci - 1) * COL_X, y: 0.004 + ri * STEP, z: TOP_Z + ri * ROW_Z, turn: 0 }, { delay: (ri * 3 + ci) * 115, lift: 0.45 }),
      )));
      return Promise.all(jobs);
    },

    // Sütunları açık halde üst üste koyar (ilk alınan en altta), sonra desteyi çevirir.
    async gather(columns, order) {
      const packet = order.flatMap((i) => columns[i]);
      const n = packet.length;
      for (let k = 0; k < 3; k++) {
        const col = columns[order[k]];
        const x = (order[k] - 1) * COL_X;
        await Promise.all(col.map((id) => move(id, { x, z: 0.2 }, { dur: 260, lift: 0, bend: 0 })));
        await Promise.all(col.map((id, i) => move(id, { x: DECK.x, z: DECK.z, y: 0.004 + (k * 7 + i) * STEP }, { dur: 420, lift: 0.35, bend: 0.2 })));
      }
      const mid = ((n - 1) * STEP) / 2;
      await animate(520, 80, (t) => {
        const a = ease(t) * Math.PI;
        packet.forEach((id, p) => {
          const c = cards.get(id), h = p * STEP - mid;
          c.turn = a;
          c.x = DECK.x - h * Math.sin(a);
          c.y = 0.004 + mid + h * Math.cos(a) + Math.sin(a) * 0.45;
          apply(c);
        });
      });
    },

    // Üstteki `count` kartı kapalı olarak yan yana sayar.
    count(packet, count) {
      return Promise.all(packet.slice(0, count).map((id, i) => move(id, { x: -2.1 + i * 0.3, y: 0.004 + i * STEP, z: -0.75, turn: Math.PI }, { delay: i * 190, lift: 0.25 })));
    },
    reveal(id) {
      return move(id, { x: 0, y: 0.004, z: 0.6, turn: 0 }, { dur: 900, lift: 0.9, bend: 0.8 });
    },
    // Bütün desteyi kapalı olarak soldan sağa yayar; soldaki kart destenin üstüdür.
    spread(packet) {
      return Promise.all(packet.map((id, i) => move(id, { x: -2.2 + i * 0.22, y: 0.004 + i * STEP, z: -0.3, turn: Math.PI }, { delay: i * 45, lift: 0.15, bend: 0.3 })));
    },
    turnOver(id) {
      const c = cards.get(id);
      return move(id, { x: c.x, y: 0.004, z: 0.85, turn: 0 }, { dur: 700, lift: 0.6 });
    },
    glow(ids) {
      for (const [id, c] of cards) c.glow.visible = ids.includes(id);
      dirty = true;
    },
    // Bir karenin ekran kartında kaç ms sürdüğünü ölçer (readPixels bitmesini bekletir).
    measure(n = 60) {
      const gl = renderer.getContext(), px = new Uint8Array(4);
      const t = performance.now();
      for (let i = 0; i < n; i++) { renderer.render(scene, camera); gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, px); }
      return { ms: (performance.now() - t) / n, calls: renderer.info.render.calls, width: canvas.width, height: canvas.height };
    },
    pick(fn) { onPick = fn; if (!fn) canvas.style.cursor = ''; },
    // Testler için kartın ekrandaki yeri.
    screen(id) {
      const v = cards.get(id).group.position.clone().project(camera), r = canvas.getBoundingClientRect();
      return { x: r.left + ((v.x + 1) / 2) * r.width, y: r.top + ((1 - v.y) / 2) * r.height };
    },
  };
  requestAnimationFrame(frame);
  return stage;
}
