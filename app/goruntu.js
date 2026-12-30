// Görüntü zinciri: sahne (HDR, 4x kenar yumuşatma) -> temas gölgesi -> odak bulanıklığı, ton eşleme, film grenı.
import * as THREE from 'three';

const QUAD = 'varying vec2 vUv; void main() { vUv = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }';
const DEPTH = `
uniform sampler2D tDepth; uniform mat4 invP;
vec3 viewAt(vec2 uv) { vec4 p = invP * vec4(vec3(uv, textureLod(tDepth, uv, 0.0).r) * 2.0 - 1.0, 1.0); return p.xyz / p.w; }`;

// Parmak ile kart, kart ile masa arasındaki dar yerlere ışık az girer.
const AO = `precision highp float; varying vec2 vUv; uniform vec2 px; uniform mat4 P;${DEPTH}
float ign(vec2 p) { return fract(52.9829189 * fract(dot(p, vec2(0.06711056, 0.00583715)))); }
void main() {
  vec3 c = viewAt(vUv);
  if (c.z < -9.0) { gl_FragColor = vec4(1.0); return; }
  vec3 l = c - viewAt(vUv - vec2(px.x, 0.0)), r = viewAt(vUv + vec2(px.x, 0.0)) - c;
  vec3 d = c - viewAt(vUv - vec2(0.0, px.y)), u = viewAt(vUv + vec2(0.0, px.y)) - c;
  vec3 n = normalize(cross(abs(l.z) < abs(r.z) ? l : r, abs(d.z) < abs(u.z) ? d : u));
  float ang = ign(gl_FragCoord.xy) * 6.2831853, occ = 0.0, near = 0.0;
  for (int i = 0; i < 20; i++) {
    float f = (float(i) + 0.5) / 20.0, a = ang + float(i) * 2.3999632;
    for (int k = 0; k < 2; k++) {
      float R = k == 0 ? 0.26 : 0.06;
      vec2 o = vec2(cos(a), sin(a)) * sqrt(f) * R * vec2(P[0][0], P[1][1]) * 0.5 / -c.z;
      vec3 v = viewAt(vUv + o) - c;
      float dd = dot(v, v), h = max(0.0, dot(v, n) - 0.004 * -c.z * 0.5) / (sqrt(dd) + 1e-4) * clamp(1.0 - dd / (R * R * 2.0), 0.0, 1.0);
      if (k == 0) occ += h; else near += h;
    }
  }
  gl_FragColor = vec4(clamp(1.0 - occ / 20.0 * 1.5, 0.0, 1.0) * clamp(1.0 - near / 20.0 * 1.2, 0.0, 1.0), -c.z / 12.0, 0.0, 1.0);
}`;
const FINAL = `precision highp float; varying vec2 vUv; uniform sampler2D tColor, tAO; uniform vec2 px, full; uniform float focus, blur, time;${DEPTH}
float ao(vec2 uv, float z) {
  float s = 0.0, w = 0.0;
  for (int x = -2; x <= 2; x++) for (int y = -2; y <= 2; y++) {
    vec2 q = texture2D(tAO, uv + vec2(x, y) * px).rg;
    float k = exp(-abs(q.g * 12.0 - z) * 40.0) + 1e-4;
    s += q.r * k; w += k;
  }
  return s / w;
}
float coc(float z) { return clamp((abs(z - focus) - 0.55) / z * blur, 0.0, 7.0); }
vec3 lit(vec2 uv) { return min(textureLod(tColor, uv, 0.0).rgb, vec3(12.0)); }
void main() {
  float z = -viewAt(vUv).z, r = coc(z);
  vec3 c = lit(vUv);
  if (r > 0.6) { // Arkadaki duvar ve masanın ucu gözün odağında değil
    float w = 1.0;
    for (int i = 0; i < 28; i++) {
      float f = sqrt((float(i) + 0.5) / 28.0), a = float(i) * 2.3999632;
      vec2 q = vUv + vec2(cos(a), sin(a)) * f * r / full * full.y / 900.0;
      float zz = -viewAt(q).z, k = zz < z - 0.12 ? clamp(coc(zz) / 3.0, 0.0, 1.0) : 1.0;
      c += lit(q) * k; w += k;
    }
    c /= w;
  }
  float o = ao(vUv, z);
  float g = dot(c, vec3(0.333));
  c *= mix(vec3(o), vec3(1.0), clamp(g * 0.35, 0.0, 0.55)) * mix(vec3(1.0), vec3(1.05, 0.98, 0.95), 1.0 - o);
  vec2 q = vUv - 0.5;
  c *= 1.0 - 0.75 * smoothstep(0.18, 0.75, dot(q, q) * 1.7);
  gl_FragColor = vec4(c, 1.0);
  #include <tonemapping_fragment>
  #include <colorspace_fragment>
  float n = fract(sin(dot(gl_FragCoord.xy + time, vec2(12.9898, 78.233))) * 43758.5453) - 0.5;
  gl_FragColor.rgb += n * 0.022;
}`;

export function createImage(renderer) {
  const cam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1), scene = new THREE.Scene();
  const quad = new THREE.Mesh(new THREE.PlaneGeometry(2, 2));
  quad.frustumCulled = false;
  scene.add(quad);
  const depth = new THREE.DepthTexture(4, 4, THREE.UnsignedIntType);
  const color = new THREE.WebGLRenderTarget(4, 4, { type: THREE.HalfFloatType, samples: 4, depthTexture: depth });
  const occ = new THREE.WebGLRenderTarget(4, 4, { type: THREE.HalfFloatType, depthBuffer: false });
  const v2 = () => ({ value: new THREE.Vector2() }), m4 = { value: new THREE.Matrix4() };
  const make = (fragmentShader, uniforms, toneMapped) => new THREE.ShaderMaterial({ vertexShader: QUAD, fragmentShader, uniforms, toneMapped, depthTest: false, depthWrite: false });
  const ao = make(AO, { tDepth: { value: depth }, invP: m4, P: { value: new THREE.Matrix4() }, px: v2() }, false);
  const final = make(FINAL, { tColor: { value: color.texture }, tAO: { value: occ.texture }, tDepth: { value: depth }, invP: m4, px: v2(), full: v2(), focus: { value: 3 }, blur: { value: 5 }, time: { value: 0 } }, true);
  const draw = (mat, target) => { quad.material = mat; renderer.setRenderTarget(target); renderer.render(scene, cam); };
  return {
    resize(w, h) {
      color.setSize(w, h); occ.setSize(w, h);
      ao.uniforms.px.value.set(1 / w, 1 / h); final.uniforms.px.value.set(1 / w, 1 / h); final.uniforms.full.value.set(w, h);
    },
    render(world, camera, focus, time = 0) {
      renderer.setRenderTarget(color);
      renderer.render(world, camera);
      m4.value.copy(camera.projectionMatrixInverse); ao.uniforms.P.value.copy(camera.projectionMatrix);
      final.uniforms.focus.value = focus; final.uniforms.time.value = time % 61;
      const auto = renderer.shadowMap.autoUpdate;
      renderer.shadowMap.autoUpdate = false;
      draw(ao, occ); draw(final, null);
      renderer.shadowMap.autoUpdate = auto;
    },
  };
}
