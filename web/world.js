// Bozo's walkable 3D world (three.js, vendored in web/vendor).
// You walk around his Mars base in first person and watch him go about
// whatever he is really doing (from /api/state). Inside the warehouse the
// racks hold his drawings (from /api/racks, drawn by draw.js).
// Original design: a rusty Mars outpost, not modelled on any other game.
import * as THREE from "./vendor/three.module.min.js";
import { GLTFLoader } from "./vendor/GLTFLoader.js";
import { buildGreenhouse, GH, ghInside } from "./greenhouse3d.js";
import { buildMore, MORE_SPOTS, clearOf } from "./world_more.js";

const box = document.getElementById("world");
// Graphics quality: phones and small screens get the light version (fewer pixels, smaller
// shadow map, no fine bumps on small parts). ?gfx=low or ?gfx=high forces one; ?gfx=flat turns
// the realistic surfaces off altogether (the plain colours from before).
const GFX = (() => {
  const q = (new URLSearchParams(location.search).get("gfx") || "").toLowerCase();
  if (q === "low" || q === "high" || q === "flat") return q;
  const phone = (window.matchMedia && matchMedia("(pointer: coarse)").matches) || Math.min(window.screen.width, window.screen.height) < 700;
  return phone ? "low" : "high";
})();
const LOW = GFX !== "high";
const renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: "high-performance" });
renderer.setPixelRatio(Math.min(LOW ? 1.5 : 2, window.devicePixelRatio || 1));
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
// camera-like tone mapping: bright sunlit sand and dim corners in one picture
renderer.toneMapping = THREE.AgXToneMapping;   // natural colours, soft highlights
renderer.toneMappingExposure = 1.15;
box.appendChild(renderer.domElement);

const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(70, 1, 0.1, 400);
const DAY_SKY = new THREE.Color("#e2a98a"), NIGHT_SKY = new THREE.Color("#16132b");
scene.background = DAY_SKY.clone();
scene.fog = new THREE.Fog(DAY_SKY.clone(), 40, 160);

const hemi = new THREE.HemisphereLight("#ffe2c8", "#7a3a22", 0.9);
const HEMI_DAY = new THREE.Color("#ffe2c8"), HEMI_NIGHT = new THREE.Color("#7f8fc4");
scene.add(hemi);
const sun = new THREE.DirectionalLight("#fff1dc", 1.4);
const SUN_DIR = new THREE.Vector3(40, 60, 20).normalize();
sun.position.set(40, 60, 20);
sun.castShadow = true;
// the shadow box follows you (see frame()), so it can be small and sharp
const SH = LOW ? 32 : 45;
sun.shadow.mapSize.set(LOW ? 1024 : 2048, LOW ? 1024 : 2048);
Object.assign(sun.shadow.camera, { left: -SH, right: SH, top: SH, bottom: -SH, near: 1, far: 220 });
sun.shadow.bias = -0.0004; sun.shadow.normalBias = 0.04; sun.shadow.radius = 3;
scene.add(sun); scene.add(sun.target);

// ---------------------------------------------------------------- realistic surfaces
// Seamless textures baked in Blender by tools/realism.py (colour, roughness, bumps), all made
// from code, none traced from photos. If one fails to load the plain colour stays.
const texLoader = new THREE.TextureLoader();
const TEXSET = {};
const maxAniso = renderer.capabilities.getMaxAnisotropy();
function tex(name, kind) {
  const key = name + "_" + kind;
  if (!TEXSET[key]) {
    const t = texLoader.load("textures/" + key + ".webp", undefined, undefined, () => {});
    t.wrapS = t.wrapT = THREE.RepeatWrapping;
    t.anisotropy = Math.min(LOW ? 4 : 8, maxAniso);
    if (kind === "color") t.colorSpace = THREE.SRGBColorSpace;
    TEXSET[key] = t;
  }
  return TEXSET[key];
}
// A material wearing one of the baked surfaces. Textures are in metres (see worldUV), so a
// tile is the same size on every wall.
function surface(name, extra) {
  const e = Object.assign({ color: "#ffffff", roughness: 1, metalness: 0 }, extra || {});
  const flat = e.flat; delete e.flat;
  const m = new THREE.MeshStandardMaterial(e);
  if (GFX === "flat") { m.color.set(flat || "#888"); m.metalness = 0; m.roughness = 0.9; m.vertexColors = false; return m; }
  m.map = tex(name, "color"); m.roughnessMap = tex(name, "rough"); m.normalMap = tex(name, "normal");
  return m;
}
// Everything else (the props, racks, kiosk, greenhouse, Bozo himself) keeps its own colour and
// gets a fine layer of grime, scuffs and dents on top. dress() looks for new meshes now and then,
// so models that load later get it too. Glowing, see-through and printed parts are left alone.
function dress(root) {
  if (GFX === "flat") return;
  root.traverse((o) => {
    if (!o.isMesh || o.userData.dressed) return;
    o.userData.dressed = true;
    const m = o.material;
    if (!m || Array.isArray(m) || !m.isMeshStandardMaterial || m.map || m.transparent || m.opacity < 1) return;
    if (m.emissive && (m.emissive.r + m.emissive.g + m.emissive.b) > 0.01) return;
    const g = o.geometry;
    if (!g.userData.dressedUV) {
      const sc = new THREE.Vector3(); o.getWorldScale(sc);
      worldUV(g, 1.5, 1.5, sc); g.userData.dressedUV = true;
    }
    if (m.userData.grime) return;
    m.userData.grime = true;
    m.map = tex("grime", "color"); m.roughnessMap = tex("grime", "rough");
    if (!LOW) { m.normalMap = tex("grime", "normal"); m.normalScale.set(0.7, 0.7); }
    m.needsUpdate = true;
  });
}
// Texture coordinates in metres from the shape itself (box projection): each face takes the two
// axes it lies along, divided by the tile size. Works for boxes, cylinders and the Blender models.
function worldUV(geo, su, sv, scaleVec) {
  const p = geo.attributes.position, n = geo.attributes.normal;
  if (!p || !n) return geo;
  const k = scaleVec || { x: 1, y: 1, z: 1 };
  const uv = new Float32Array(p.count * 2);
  for (let i = 0; i < p.count; i++) {
    const x = p.getX(i) * k.x, y = p.getY(i) * k.y, z = p.getZ(i) * k.z;
    const ax = Math.abs(n.getX(i)), ay = Math.abs(n.getY(i)), az = Math.abs(n.getZ(i));
    let u, v;
    if (ay >= ax && ay >= az) { u = x; v = z; }        // floors and tops
    else if (ax >= az) { u = z; v = y; }               // faces looking along x
    else { u = x; v = y; }                             // faces looking along z
    uv[i * 2] = u / su; uv[i * 2 + 1] = v / (sv || su);
  }
  geo.setAttribute("uv", new THREE.BufferAttribute(uv, 2));
  return geo;
}

const mat = (c, extra) => new THREE.MeshStandardMaterial(Object.assign({ color: c, roughness: 0.9 }, extra || {}));
function mesh(geo, m, x, y, z, parent) {
  const o = new THREE.Mesh(geo, m);
  o.position.set(x, y, z); o.castShadow = true; o.receiveShadow = true;
  (parent || scene).add(o);
  return o;
}

// ---------------------------------------------------------------- ground and sky
const groundGeo = new THREE.PlaneGeometry(400, 400, 120, 120);
groundGeo.rotateX(-Math.PI / 2);
const pos = groundGeo.attributes.position;
function duneHeight(x, z) {
  const d = Math.hypot(x, z);
  const flat = Math.min(1, Math.max(0, (d - 30) / 25));      // flat base area
  return flat * (Math.sin(x * 0.06) * 1.6 + Math.cos(z * 0.05 + x * 0.02) * 2.2 + Math.sin((x + z) * 0.11) * 0.6);
}
for (let i = 0; i < pos.count; i++) pos.setY(i, duneHeight(pos.getX(i), pos.getZ(i)));
groundGeo.computeVertexNormals();
// big soft colour patches across the plain, so the 8 m sand tile never looks repeated
{
  const col = new Float32Array(pos.count * 3);
  for (let i = 0; i < pos.count; i++) {
    const x = pos.getX(i), z = pos.getZ(i);
    const n = 0.5 + 0.25 * Math.sin(x * 0.045 + Math.cos(z * 0.031) * 2) + 0.25 * Math.sin(z * 0.052 - x * 0.017);
    const k = 0.86 + n * 0.22;
    col[i * 3] = k; col[i * 3 + 1] = k * (0.97 + n * 0.04); col[i * 3 + 2] = k * (0.95 + n * 0.06);
  }
  groundGeo.setAttribute("color", new THREE.BufferAttribute(col, 3));
  worldUV(groundGeo, 8);
}
const groundMat = GFX === "flat" ? mat("#b4592f") : surface("regolith", { vertexColors: true, color: "#cdb2a0", normalScale: new THREE.Vector2(1.2, 1.2) });
const ground = mesh(groundGeo, groundMat, 0, 0, 0);
ground.castShadow = false; ground.userData.dressed = true;

// rocks
const rockMat = GFX === "flat" ? mat("#7d3c22") : surface("rock", { color: "#d8b8a8", normalScale: new THREE.Vector2(1.5, 1.5) });
// a lumpy rock: an icosphere pushed in and out by a few waves, then textured in metres
function rockGeo(s, seed) {
  const g = new THREE.IcosahedronGeometry(s, 2), p = g.attributes.position, v = new THREE.Vector3();
  for (let i = 0; i < p.count; i++) {
    v.fromBufferAttribute(p, i);
    const n = v.clone().normalize();
    const k = 1 + 0.18 * Math.sin(n.x * 4.1 + seed) * Math.cos(n.y * 3.3 - seed) + 0.1 * Math.sin(n.z * 7.7 + seed * 2) - (n.y < -0.3 ? 0.25 : 0);
    v.multiplyScalar(k); v.y *= 0.72; p.setXYZ(i, v.x, v.y, v.z);
  }
  g.computeVertexNormals();
  return worldUV(g, 2);
}
for (let i = 0; i < 70; i++) {
  const a = i * 2.39, r = 14 + ((i * 37) % 80);
  const x = Math.cos(a) * r, z = Math.sin(a) * r;
  if (Math.abs(x) < 24 && z < 0 && z > -54) continue;
  if (Math.hypot(x - 10, z - 8) < 9) continue;     // keep the ground clear around the Tim Bolts kiosk
  if (!clearOf(x, z)) continue;                    // ... and the workshop, market, landing pad and far places
  if ((x > GH.x - 12 && x < GH.x + 16 && z > GH.z - 11 && z < GH.z + 6.5) || Math.hypot(x - 33, z + 1) < 5 || Math.hypot(x - 40, z - 24) < 6) continue;   // greenhouse, booth, station
  const s = 0.3 + ((i * 13) % 10) / 8;
  const rock = mesh(GFX === "flat" ? new THREE.DodecahedronGeometry(s, 0) : rockGeo(s, i), rockMat, x, duneHeight(x, z) + s * (GFX === "flat" ? 0.4 : 0.25), z);
  rock.rotation.set(GFX === "flat" ? i : 0, i * 2, 0); rock.userData.dressed = true;
}

// stars + Earth (visible at night)
const starGeo = new THREE.BufferGeometry();
const sp = [];
for (let i = 0; i < 900; i++) {
  const th = Math.random() * Math.PI * 2, ph = Math.random() * Math.PI * 0.45;
  sp.push(Math.cos(th) * Math.sin(ph) * 300, Math.cos(ph) * 300, Math.sin(th) * Math.sin(ph) * 300);
}
starGeo.setAttribute("position", new THREE.Float32BufferAttribute(sp, 3));
const stars = new THREE.Points(starGeo, new THREE.PointsMaterial({ color: "#ffffff", size: 1.2, fog: false }));
scene.add(stars);
const earth = new THREE.Mesh(new THREE.SphereGeometry(1.6, 16, 16), new THREE.MeshBasicMaterial({ color: "#6fa8ff", fog: false }));
earth.position.set(-120, 90, -200);
scene.add(earth);
const sunDisc = new THREE.Mesh(new THREE.SphereGeometry(5, 16, 16), new THREE.MeshBasicMaterial({ color: "#fff0d8", fog: false }));
sunDisc.position.set(120, 110, -220);
scene.add(sunDisc);

// a real sky: a dome that fades from the dusty horizon to a deeper zenith, with a glow around the
// sun. Its colours follow the old flat sky (day, night, dust storms, fog, blue sunsets).
const skyU = {
  top: { value: new THREE.Color("#a5634a") }, horizon: { value: new THREE.Color("#e2a98a") },
  bottom: { value: new THREE.Color("#b07055") }, sunDir: { value: sunDisc.position.clone().normalize() },
  sunCol: { value: new THREE.Color("#fff0d8") }, sunAmt: { value: 1 },
};
const SKY_VERT = "varying vec3 vDir; void main() { vDir = normalize(position); vec4 p = modelViewMatrix * vec4(position, 1.0); gl_Position = projectionMatrix * p; }";
const SKY_FRAG = `uniform vec3 top, horizon, bottom, sunDir, sunCol; uniform float sunAmt; varying vec3 vDir;
  void main() {
    vec3 d = normalize(vDir); float h = d.y;
    vec3 c = h > 0.0 ? mix(horizon, top, smoothstep(0.0, 0.55, h)) : mix(horizon, bottom, smoothstep(0.0, -0.15, h));
    float s = max(dot(d, normalize(sunDir)), 0.0);
    c += sunCol * sunAmt * (pow(s, 900.0) * 2.0 + pow(s, 60.0) * 0.18 + pow(s, 8.0) * 0.05);
    gl_FragColor = vec4(c, 1.0);
    #include <tonemapping_fragment>
    #include <colorspace_fragment>
  }`;
const skyDome = new THREE.Mesh(new THREE.SphereGeometry(380, 32, 16),
  new THREE.ShaderMaterial({ uniforms: skyU, vertexShader: SKY_VERT, fragmentShader: SKY_FRAG, side: THREE.BackSide, depthWrite: false, fog: false }));
skyDome.renderOrder = -1; skyDome.frustumCulled = false;
if (GFX !== "flat") scene.add(skyDome);

// Mars clouds (2026-12-06): thin, wispy water-ice clouds very high up, like the ones Curiosity and
// Perseverance photograph. Drawn on a dome inside the sky, projected onto a high flat layer so the
// streaks shrink toward the horizon. Pale and bluish-white, brightest near the sun; at dawn and dusk
// they catch the low sun with a faint mother-of-pearl shimmer (Mars "twilight clouds"). On clear days
// only a few faint wisps; on cloud days the streaks spread; dust storms hide them.
const cloudU = {
  sunDir: skyU.sunDir, cover: { value: 0 }, light: { value: 1 }, glow: { value: 0 }, drift: { value: 0 },
  tint: { value: new THREE.Color("#eaf0fa") }, haze: { value: new THREE.Color("#e2a98a") },
};
const CLOUD_FRAG = `uniform vec3 sunDir, tint, haze; uniform float cover, light, glow, drift; varying vec3 vDir;
  float h21(vec2 p) { p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }
  float vn(vec2 p) { vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f);
    return mix(mix(h21(i), h21(i + vec2(1, 0)), f.x), mix(h21(i + vec2(0, 1)), h21(i + vec2(1, 1)), f.x), f.y); }
  float fbm(vec2 p) { float s = 0.0, a = 0.5; for (int i = 0; i < OCT; i++) { s += a * vn(p); p = p * 2.03 + vec2(1.7, 9.2); a *= 0.5; } return s; }
  void main() {
    vec3 d = normalize(vDir);
    if (d.y < 0.015) discard;
    vec2 p = d.xz / (d.y + 0.08) * 1.6;                  // a high flat layer seen in perspective
    p = mat2(0.82, -0.57, 0.57, 0.82) * p + vec2(drift, drift * 0.35);
    vec2 w = vec2(fbm(p * 0.3), fbm(p * 0.3 + 7.3));       // soft bending, so streaks curl like wind-blown ice
    vec2 q = p + (w - 0.5) * 2.4;
    float body = fbm(q * 0.32 + 3.1);                      // where the wisps gather
    // long thin fibres along the wind: ridged noise, stretched, two layers
    float f1 = 1.0 - abs(2.0 * fbm(vec2(q.x * 0.18, q.y * 3.2)) - 1.0);
    float f2 = 1.0 - abs(2.0 * fbm(vec2(q.x * 0.35, q.y * 7.0) + 4.0) - 1.0);
    float streak = pow(f1, 4.0) * 0.7 + pow(f2, 6.0) * 0.45;
    float waves = 0.5 + 0.5 * sin(q.x * 2.4 + body * 7.0); // faint ripples (gravity waves), seen on Mars too
    float tufts = smoothstep(0.3, 0.75, fbm(q * vec2(0.6, 1.4) + 11.0));   // breaks the fibres into separate wisps
    float m = smoothstep(0.64 - cover * 0.24, 0.86, body) * (0.1 + streak) * (0.3 + 0.7 * tufts) * mix(1.0, 0.45 + 0.55 * waves, 0.35);
    m *= smoothstep(0.015, 0.22, d.y);                     // thin out into the dusty horizon
    float s = max(dot(d, normalize(sunDir)), 0.0);
    vec3 c = tint * light * (0.85 + 0.6 * pow(s, 6.0));   // ice scatters forward: brighter around the sun
    c = mix(c, haze, 0.35 * (1.0 - smoothstep(0.0, 0.35, d.y)));
    // the low sun through thin ice: soft pastel bands, strongest where the cloud is thinnest
    float hue = fract(streak * 1.5 + body * 2.0 + s * 0.8);
    vec3 pearl = 0.6 + 0.4 * cos(6.2832 * (hue + vec3(0.0, 0.33, 0.67)));
    c = mix(c, c * pearl * 1.15, glow * (0.15 + 0.85 * pow(s, 3.0)) * (1.0 - m * 0.6));
    gl_FragColor = vec4(c, clamp(m * (0.6 + cover * 0.6), 0.0, 0.85));
    #include <tonemapping_fragment>
    #include <colorspace_fragment>
  }`;
const cloudDome = new THREE.Mesh(new THREE.SphereGeometry(360, 32, 16), new THREE.ShaderMaterial({
  uniforms: cloudU, vertexShader: SKY_VERT, fragmentShader: CLOUD_FRAG, defines: { OCT: LOW ? 4 : 5 },
  side: THREE.BackSide, transparent: true, depthWrite: false, fog: false }));
cloudDome.renderOrder = -0.5; cloudDome.frustumCulled = false;
scene.add(cloudDome);
const CLOUD_DAY = new THREE.Color("#eaf0fa"), CLOUD_TWILIGHT = new THREE.Color("#c9d8f2"), CLOUD_NIGHT = new THREE.Color("#6a6f86");
let cloudsSet = false;
function updateClouds(dt, now, night, dusk, bg) {
  const sky = now.sky || "clear";
  let cover = sky === "clouds" ? 0.85 : sky === "hazy" ? 0.4 : sky === "windy" ? 0.3 : 0.12;
  if (now.fog) cover = Math.max(cover, 0.5);
  cover *= 1 - Math.min(1, storm * 1.4);                 // dust storms hide the ice clouds
  const twilight = !night && (now.phase === "dawn" || now.phase === "sunset" || dusk);
  const k = cloudsSet ? Math.min(1, dt * 0.5) : 1;      // the first real weather shows at once, then changes drift slowly
  if (wx) cloudsSet = true;
  cloudU.cover.value += (cover - cloudU.cover.value) * k;
  cloudU.light.value += ((night ? 0.14 : twilight ? 0.95 : 1) - cloudU.light.value) * k;
  cloudU.glow.value += ((twilight ? 1 : 0) - cloudU.glow.value) * k;
  cloudU.tint.value.lerp(night ? CLOUD_NIGHT : twilight ? CLOUD_TWILIGHT : CLOUD_DAY, k);
  cloudU.haze.value.copy(bg);
  cloudU.drift.value += dt * (sky === "windy" ? 0.06 : 0.015);
  cloudDome.position.copy(camera.position);
  cloudDome.visible = cloudU.cover.value > 0.02;
}

// The same sky, blurred, lights everything a little and shows in shiny metal (image-based
// lighting). Rebuilt only when the sky colour changes or you step in or out of the warehouse.
const pmrem = new THREE.PMREMGenerator(renderer);
const envScene = new THREE.Scene();
const envU = Object.assign({}, skyU, { top: { value: new THREE.Color() }, horizon: { value: new THREE.Color() }, bottom: { value: new THREE.Color() }, sunAmt: { value: 0 } });
const envMat = new THREE.ShaderMaterial({ uniforms: envU, vertexShader: SKY_VERT, fragmentShader: SKY_FRAG.replace("#include <tonemapping_fragment>", ""), side: THREE.BackSide, depthWrite: false });
envMat.toneMapped = false;
envScene.add(new THREE.Mesh(new THREE.SphereGeometry(10, 24, 12), envMat));
const envGround = new THREE.Mesh(new THREE.CircleGeometry(9.5, 24), new THREE.MeshBasicMaterial({ color: "#5a2a18", side: THREE.DoubleSide }));
envGround.rotation.x = -Math.PI / 2; envGround.position.y = -0.6; envScene.add(envGround);
let envRT = null, envKey = "";
function updateEnv(inside, force) {
  if (GFX === "flat") return;
  const k = inside ? 0.28 : 1.0;   // under the roof most of the sky is hidden
  const key = skyU.horizon.value.getHexString() + skyU.top.value.getHexString() + (inside ? "i" : "o");
  if (!force && key === envKey) return;
  envKey = key;
  envU.top.value.copy(skyU.top.value).multiplyScalar(k);
  envU.horizon.value.copy(skyU.horizon.value).multiplyScalar(k);
  envU.bottom.value.copy(skyU.bottom.value).multiplyScalar(k * 0.6);
  envU.sunAmt.value = 0;
  envGround.material.color.copy(skyU.bottom.value).multiplyScalar(k * 0.35);
  const rt = pmrem.fromScene(envScene, 0.02, 0.1, 50);
  scene.environment = rt.texture;
  if (envRT) envRT.dispose();
  envRT = rt;
}
const _skyTmp = new THREE.Color();
function updateSky(bg, night, sunUp) {
  skyU.horizon.value.copy(bg);
  // the zenith is darker and a little redder by day, deep blue-black at night
  _skyTmp.copy(bg).multiplyScalar(night ? 0.35 : 0.55); _skyTmp.r *= night ? 0.8 : 1.05; _skyTmp.b *= night ? 1.4 : 0.9;
  skyU.top.value.copy(_skyTmp);
  skyU.bottom.value.copy(bg).multiplyScalar(0.75);
  skyU.sunAmt.value += ((sunUp ? 1 : 0) - skyU.sunAmt.value) * 0.05;
  skyDome.position.copy(camera.position);
}

// ---------------------------------------------------------------- the warehouse (his mind)
// A big steel shed: 40 wide (x), 11 tall, 36 deep (z from -50 to -14), roll-up door in front.
const W = { x0: -20, x1: 20, z0: -50, z1: -14, h: 11, doorHalf: 4.5, doorH: 7 };
const wallMat = surface("wall", { color: "#e4e8ea", metalness: 0.3, flat: "#8a8f93" }), ribMat = mat("#6d7377");
const roofMat = surface("roof", { color: "#d8dcdd", metalness: 0.3, flat: "#4c5054" }), floorMat = surface("concrete", { color: "#d6d6d2", flat: "#7b7d7c" });
const steelMat = mat("#c27c2c"), beamMat = mat("#3d4146");
const walls = [];   // for collisions: [xmin, xmax, zmin, zmax]
function wall(x0, x1, z0, z1, h = W.h, y = 0) {
  const w = x1 - x0, d = z1 - z0;
  const wg = new THREE.BoxGeometry(w, h, d); wg.translate(0, y + h / 2, 0);   // so the wall texture starts at the floor
  mesh(worldUV(wg, 4, W.h), wallMat, (x0 + x1) / 2, 0, (z0 + z1) / 2).userData.dressed = true;
  if (y === 0) walls.push([x0, x1, z0, z1]);
}
wall(W.x0, W.x1, W.z0, W.z0 + 0.4);
wall(W.x0, W.x0 + 0.4, W.z0, W.z1);
wall(W.x1 - 0.4, W.x1, W.z0, W.z1);
wall(W.x0, -W.doorHalf, W.z1 - 0.4, W.z1);
wall(W.doorHalf, W.x1, W.z1 - 0.4, W.z1);
wall(-W.doorHalf, W.doorHalf, W.z1 - 0.4, W.z1, W.h - W.doorH, W.doorH);
// corrugated ribs on the inside of the side and back walls
for (let z = W.z0 + 1; z < W.z1; z += 1.2) {
  mesh(new THREE.BoxGeometry(0.12, W.h, 0.25), ribMat, W.x0 + 0.45, W.h / 2, z);
  mesh(new THREE.BoxGeometry(0.12, W.h, 0.25), ribMat, W.x1 - 0.45, W.h / 2, z);
}
for (let x = W.x0 + 1; x < W.x1; x += 1.2) mesh(new THREE.BoxGeometry(0.25, W.h, 0.12), ribMat, x, W.h / 2, W.z0 + 0.45);
// rolled-up door drum and yellow-black door frame
mesh(new THREE.CylinderGeometry(0.45, 0.45, W.doorHalf * 2 + 0.6, 12), beamMat, 0, W.doorH + 0.2, W.z1 - 0.8).rotation.z = Math.PI / 2;
[-1, 1].forEach((s) => mesh(new THREE.BoxGeometry(0.3, W.doorH, 0.5), mat("#d9b02b"), s * (W.doorHalf + 0.15), W.doorH / 2, W.z1 - 0.2));
// roof, steel columns and ceiling beams
mesh(worldUV(new THREE.BoxGeometry(W.x1 - W.x0 + 1, 0.4, W.z1 - W.z0 + 1), 4), roofMat, 0, W.h + 0.2, (W.z0 + W.z1) / 2).userData.dressed = true;
for (let z = W.z0 + 3; z < W.z1; z += 6) {
  mesh(new THREE.BoxGeometry(W.x1 - W.x0, 0.6, 0.3), beamMat, 0, W.h - 0.4, z);
  [W.x0 + 0.8, W.x1 - 0.8].forEach((x) => mesh(new THREE.BoxGeometry(0.4, W.h, 0.4), beamMat, x, W.h / 2, z));
}
// skylights
for (let z = W.z0 + 6; z < W.z1 - 2; z += 6)
  mesh(new THREE.PlaneGeometry(3, 2.2), new THREE.MeshBasicMaterial({ color: "#e8c9a8" }), 0, W.h - 0.01, z).rotation.x = Math.PI / 2;
// concrete floor with painted aisle lines
const floor = mesh(worldUV(new THREE.BoxGeometry(W.x1 - W.x0, 0.1, W.z1 - W.z0), 4), floorMat, 0, 0.05, (W.z0 + W.z1) / 2);
floor.castShadow = false; floor.userData.dressed = true;
const lineMat = new THREE.MeshBasicMaterial({ color: "#d9b02b" });
[-12.6, -9.6, -4.4, 4.4, 9.6, 12.6].forEach((x) =>
  mesh(new THREE.BoxGeometry(0.15, 0.02, 30), lineMat, x, 0.11, -33).castShadow = false);
// hanging lamps
[-13, 0, 13].forEach((x) => [-44, -34, -24].forEach((z) => {
  mesh(new THREE.CylinderGeometry(0.02, 0.02, 2.5), beamMat, x, W.h - 1.25, z);
  mesh(new THREE.ConeGeometry(0.7, 0.5, 12, 1, true), mat("#2f3b33"), x, W.h - 2.6, z);
  mesh(new THREE.SphereGeometry(0.2, 8, 6), new THREE.MeshBasicMaterial({ color: "#ffe2b0" }), x, W.h - 2.8, z);
  const l = new THREE.PointLight("#ffd9a0", 26, 20, 1.5); l.position.set(x, W.h - 3, z); scene.add(l);
}));
// rusty sign over the door
const sign = document.createElement("canvas"); sign.width = 512; sign.height = 96;
{ const c = sign.getContext("2d"); c.fillStyle = "#3b3330"; c.fillRect(0, 0, 512, 96); c.fillStyle = "#f2c94c";
  c.font = "bold 46px sans-serif"; c.textAlign = "center"; c.fillText("WAREHOUSE  7", 256, 64); }
mesh(new THREE.PlaneGeometry(7, 1.3), new THREE.MeshStandardMaterial({ map: new THREE.CanvasTexture(sign) }), 0, 9.3, W.z1 + 0.02);

// console lights on the front wall (navigation knowledge)
const lights = [];
for (let i = 0; i < 12; i++) {
  const l = mesh(new THREE.BoxGeometry(0.3, 0.3, 0.1), new THREE.MeshStandardMaterial({ color: "#222", emissive: "#000" }),
    -16 + i * 0.6, 6, W.z1 + 0.05);
  lights.push(l);
}

// pallet racks: blue uprights, orange beams. Rows run front to back (z), aisles 5+ m wide.
// Each row: [x, faces] where faces lists which sides (+1 = facing +x, -1 = facing -x) hold pictures.
const rackSlots = [];
const upMat = mat("#2e5aa8");
const BAY = 3, BAYS = 7, RZ0 = -44;     // bays along z from -44 to -23
[[-17.8, [1]], [-7, [-1, 1]], [7, [-1, 1]], [17.8, [-1]]].forEach(([rx, faces]) => {
  const len = BAY * BAYS, zc = RZ0 + len / 2;
  for (let b = 0; b <= BAYS; b++) [-0.6, 0.6].forEach((dx) =>
    mesh(new THREE.BoxGeometry(0.12, 6, 0.12), upMat, rx + dx, 3, RZ0 + b * BAY));
  for (let lvl = 0; lvl < 3; lvl++) {
    const y = 0.4 + lvl * 1.9;
    [-0.6, 0.6].forEach((dx) => mesh(new THREE.BoxGeometry(0.12, 0.18, len), steelMat, rx + dx, y, zc));
    mesh(new THREE.BoxGeometry(1.2, 0.05, len), mat("#8a6b45"), rx, y + 0.1, zc);
  }
  walls.push([rx - 0.8, rx + 0.8, RZ0 - 0.2, RZ0 + len + 0.2]);
  for (let b = 0; b < BAYS; b++) for (let lvl = 0; lvl < 3; lvl++) faces.forEach((f) => {
    rackSlots.push({ x: rx + f * 0.68, y: 1.35 + lvl * 1.9, z: RZ0 + b * BAY + 1.5, face: f, near: b });
  });
  // a few pallets and crates at the foot of the rack
  for (let b = 0; b < BAYS; b += 2)
    mesh(new THREE.BoxGeometry(1, 0.6, 1.2), mat(b % 4 ? "#7a5a3a" : "#5d6b4a"), rx, 0.42 + 0.3 + 0.05, RZ0 + b * BAY + 1.5);
});
// loose crates near the walls
[[-16, -18, 1.2], [-15, -19.5, 0.9], [16, -46, 1.4], [15.8, -17.5, 1]].forEach(([x, z, s]) => {
  mesh(new THREE.BoxGeometry(s, s, s), mat("#7a5a3a"), x, s / 2, z); walls.push([x - s / 2, x + s / 2, z - s / 2, z + s / 2]);
});

// work spots inside
const easel = new THREE.Group(); easel.position.set(-12, 0, -17.5); scene.add(easel);
mesh(new THREE.BoxGeometry(1.6, 1.2, 0.08), mat("#f4ead6"), 0, 1.8, 0, easel).rotation.x = -0.15;
[-0.6, 0.6].forEach((x) => mesh(new THREE.BoxGeometry(0.08, 2.4, 0.08), mat("#7a4f2e"), x, 1.2, 0.1, easel));
const terminal = mesh(new THREE.BoxGeometry(1.8, 1.4, 0.8), mat("#3b4652"), 13, 0.7, -48.8);
// his old terminal: visitors' lessons arrive here as messages
const screenCanvas = document.createElement("canvas"); screenCanvas.width = 320; screenCanvas.height = 180;
const screenTex = new THREE.CanvasTexture(screenCanvas);
const screen = mesh(new THREE.PlaneGeometry(1.4, 0.8), new THREE.MeshStandardMaterial({ color: "#ffffff", map: screenTex, emissive: "#2bd67b", emissiveMap: screenTex, emissiveIntensity: 0.6 }), 13, 1.9, -48.55);
function drawScreen(w, blink) {
  const c = screenCanvas.getContext("2d");
  c.fillStyle = "#06140d"; c.fillRect(0, 0, 320, 180);
  c.fillStyle = "#3dff8f"; c.font = "bold 22px monospace";
  if (!w || !w.count) { c.fillText("INBOX EMPTY", 16, 40); c.font = "16px monospace"; c.fillText("waiting for lessons_", 16, 76); }
  else {
    c.fillText((blink ? "\u25A0 " : "  ") + w.count + " NEW LESSON" + (w.count > 1 ? "S" : ""), 12, 34);
    c.font = "16px monospace";
    (w.topics || []).slice(0, 4).forEach((t, i) => c.fillText((i === 0 && w.working ? "> " : "  ") + String(t).slice(0, 24), 12, 66 + i * 24));
    if (w.line) { c.fillStyle = "#f2c94c"; c.fillText(w.line + " waiting in line", 12, 168); }
  }
  screenTex.needsUpdate = true;
}
drawScreen(null, false);
mesh(new THREE.BoxGeometry(1.8, 1.0, 0.3), mat("#3b4652"), 13, 1.9, -48.75);
// his own computer: a little desk by the back wall where he browses Wikipedia for fun
const desk = new THREE.Group(); desk.position.set(-4, 0, -48.6); scene.add(desk);
mesh(new THREE.BoxGeometry(2.6, 0.12, 1.2), mat("#6d5a48"), 0, 1.0, 0, desk);
[[-1.2, -0.5], [1.2, -0.5], [-1.2, 0.5], [1.2, 0.5]].forEach(([x, z]) => mesh(new THREE.BoxGeometry(0.1, 1.0, 0.1), mat("#4b4038"), x, 0.5, z, desk));
mesh(new THREE.BoxGeometry(1.3, 1.0, 0.8), mat("#d8cfbf"), 0, 1.56, -0.1, desk);        // an old beige monitor
mesh(new THREE.BoxGeometry(1.1, 0.06, 0.35), mat("#cfc6b6"), 0, 1.09, 0.35, desk);      // keyboard
mesh(new THREE.CylinderGeometry(0.05, 0.05, 0.6, 6), mat("#555"), 1.0, 1.36, -0.2, desk); // lamp
const deskLamp = mesh(new THREE.ConeGeometry(0.2, 0.22, 10), mat("#c05a32", { emissive: "#f2c94c", emissiveIntensity: 0 }), 1.0, 1.7, -0.15, desk);
walls.push([-5.4, -2.6, -49.3, -47.9]);
const pcCanvas = document.createElement("canvas"); pcCanvas.width = 384; pcCanvas.height = 288;
const pcTex = new THREE.CanvasTexture(pcCanvas);
const pcScreen = mesh(new THREE.PlaneGeometry(1.1, 0.82), new THREE.MeshStandardMaterial({ color: "#ffffff", map: pcTex,
  emissive: "#ffffff", emissiveMap: pcTex, emissiveIntensity: 0.5 }), 0, 1.58, 0.31, desk);
function wrapText(c, text, x, y, w, lh, maxLines) {
  const words = String(text || "").split(/\s+/); let line = "", n = 0;
  for (const wd of words) {
    const test = line ? line + " " + wd : wd;
    if (c.measureText(test).width > w && line) { c.fillText(line, x, y + n * lh); line = wd; if (++n >= maxLines) return; }
    else line = test;
  }
  if (line) c.fillText(line, x, y + n * lh);
}
function drawPc(pc) {
  const c = pcCanvas.getContext("2d");
  const on = pc && pc.on;
  if (!on) {   // asleep: a dim screen saver
    c.fillStyle = "#101418"; c.fillRect(0, 0, 384, 288);
    c.fillStyle = "#3a4650"; c.font = "bold 26px serif"; c.textAlign = "center"; c.fillText("W", 192, 140);
    c.font = "14px monospace"; c.fillText("zzz", 192, 170); c.textAlign = "left";
    pcTex.needsUpdate = true; return;
  }
  c.fillStyle = "#ffffff"; c.fillRect(0, 0, 384, 288);
  c.fillStyle = "#dcdcdc"; c.fillRect(0, 0, 384, 30);                  // browser bar
  ["#e0455a", "#f2c94c", "#3fdc6a"].forEach((col, i) => { c.fillStyle = col; c.beginPath(); c.arc(12 + i * 14, 15, 4, 0, 7); c.fill(); });
  c.fillStyle = "#fff"; c.fillRect(56, 6, 320, 18);
  c.fillStyle = "#444"; c.font = "12px monospace";
  const p = pc.page;
  c.fillText((p ? "en.wikipedia.org/wiki/" + p.title.replace(/ /g, "_") : "en.wikipedia.org  searching...").slice(0, 44), 60, 19);
  if (!p) { c.fillStyle = "#222"; c.font = "18px serif"; c.fillText("Search: " + String(pc.query || "").slice(0, 26), 16, 80);
    pcTex.needsUpdate = true; return; }
  c.fillStyle = "#111"; c.font = "bold 24px serif"; c.fillText(p.title.slice(0, 26), 14, 62);
  c.fillStyle = "#a2a9b1"; c.fillRect(14, 70, 356, 1);
  c.fillStyle = "#54595d"; c.font = "italic 13px sans-serif"; c.fillText(String(p.description || "").slice(0, 50), 14, 88);
  c.fillStyle = "#202122"; c.font = "15px serif"; wrapText(c, p.text, 14, 112, 356, 19, 6);
  c.fillStyle = "#3366cc"; c.font = "14px sans-serif";
  (p.links || []).slice(0, 4).forEach((l, i) => { const x = 14 + (i % 2) * 180, y = 248 + Math.floor(i / 2) * 20;
    c.fillText(l.slice(0, 20), x, y); c.fillRect(x, y + 2, Math.min(170, c.measureText(l.slice(0, 20)).width), 1); });
  pcTex.needsUpdate = true;
}
drawPc(null);

// his research rack: a little home-made rack by the back wall, next to his desk, where he pins
// drawings of pages he read on his own computer (from /api/research_rack, robot/sketches.py).
// Scrap planks on salvaged pipe, painted teal so it's clearly his, not one of the warehouse's racks.
const RR = { x: 3.1, z: -49.25, w: 5.0, cols: 4, levels: 3, top: 4.3 };
const researchSlots = [];
const rrWood = mat("#3f8f86"), rrPipe = mat("#8b8f94", { metalness: 0.4, roughness: 0.5 });
const researchRack = new THREE.Group(); researchRack.position.set(RR.x, 0, RR.z); scene.add(researchRack);
const rrBlocks = [];     // the simple version; hidden once web/models/research_rack.glb loads
const rrMesh = (...a) => { const o = mesh(...a); rrBlocks.push(o); return o; };
[-RR.w / 2, 0, RR.w / 2].forEach((x) => rrMesh(new THREE.CylinderGeometry(0.06, 0.06, RR.top, 8), rrPipe, x, RR.top / 2, 0, researchRack));
rrMesh(new THREE.CylinderGeometry(0.05, 0.05, RR.w, 8), rrPipe, 0, RR.top - 0.05, 0, researchRack).rotation.z = Math.PI / 2;
for (let lvl = 0; lvl < RR.levels; lvl++) {
  const y = 0.55 + lvl * 1.3;
  rrMesh(new THREE.BoxGeometry(RR.w + 0.3, 0.07, 0.55), rrWood, 0, y, 0.02, researchRack).rotation.z = (lvl - 1) * 0.008;   // a bit crooked
  [-RR.w / 4, RR.w / 4].forEach((cx) => rrMesh(new THREE.BoxGeometry(RR.w / 2 - 0.16, 1.2, 0.04), mat("#b98a5a"), cx, y + 0.66, -0.24, researchRack));   // cork
  for (let c = 0; c < RR.cols; c++)
    researchSlots.push({ x: RR.x - RR.w / 2 + (c + 0.5) * RR.w / RR.cols, y: y + 0.58, z: RR.z - 0.12 });
}
rrMesh(new THREE.BoxGeometry(2.6, 0.55, 0.05), mat("#e9dcc0"), 0, RR.top + 0.5, 0.04, researchRack).rotation.z = 0.03;
// the sign's words, drawn here on top of the board (block or model)
const rrSign = document.createElement("canvas"); rrSign.width = 512; rrSign.height = 96;
{ const c = rrSign.getContext("2d"); c.fillStyle = "#e9dcc0"; c.fillRect(0, 0, 512, 96);
  c.fillStyle = "#2f6f68"; c.font = "bold 44px 'Comic Sans MS', 'Chalkboard', sans-serif"; c.textAlign = "center";
  c.save(); c.translate(256, 58); c.rotate(-0.03); c.fillText("MY RESEARCH", 0, 0); c.restore();
  c.font = "18px sans-serif"; c.fillStyle = "#6d5a48"; c.fillText("things I found myself", 256, 86); }
const rrSignMesh = mesh(new THREE.PlaneGeometry(2.5, 0.47), new THREE.MeshStandardMaterial({ map: new THREE.CanvasTexture(rrSign) }), 0, RR.top + 0.5, 0.07, researchRack);
rrSignMesh.rotation.z = 0.03;
if ((new URLSearchParams(location.search).get("model") || "") !== "off") {
  new GLTFLoader().load("models/research_rack.glb", (gltf) => {
    gltf.scene.traverse((o) => { if (o.isMesh) { o.castShadow = true; o.receiveShadow = true; } });
    researchRack.add(gltf.scene);
    rrBlocks.forEach((o) => { o.visible = false; });
  }, undefined, () => { /* keep the block rack */ });
}
walls.push([RR.x - RR.w / 2 - 0.2, RR.x + RR.w / 2 + 0.2, RR.z - 0.4, RR.z + 0.35]);
const dock = mesh(new THREE.CylinderGeometry(1.3, 1.4, 0.2, 20), mat("#3c3c44", { emissive: "#1a3550", emissiveIntensity: 0.5 }), -13, 0.1, -47.5);

// ---------------------------------------------------------------- outside: panel, antenna, bench
const panel = new THREE.Group(); panel.position.set(16, 0, -6); scene.add(panel);
mesh(new THREE.BoxGeometry(0.2, 1.6, 0.2), mat("#777"), 0, 0.8, 0, panel);
const panelTop = mesh(new THREE.BoxGeometry(5, 0.12, 3), mat("#22345a", { roughness: 0.3, metalness: 0.4 }), 0, 1.7, 0, panel);
panelTop.rotation.x = -0.5;
const patches = [];
for (let i = 0; i < 6; i++) { const p = mesh(new THREE.BoxGeometry(0.6, 0.14, 0.6), mat("#b8995a"), -1.8 + i * 0.7, 1.72, 0.2 - (i % 2) * 0.6, panel); p.rotation.x = -0.5; p.visible = false; patches.push(p); }

const antenna = new THREE.Group(); antenna.position.set(-17, 0, -8); scene.add(antenna);
const antSegs = [];
for (let i = 0; i < 16; i++) {
  const g = new THREE.Group(); g.position.y = i * 1.4; antenna.add(g);
  mesh(new THREE.CylinderGeometry(0.12, 0.15, 1.4, 6), mat("#c7beb2"), 0, 0.7, 0, g);
  mesh(new THREE.BoxGeometry(1.4 - i * 0.05, 0.08, 0.08), mat("#c7beb2"), 0, 1.3, 0, g);
  g.visible = false; antSegs.push(g);
}
const beacon = new THREE.Mesh(new THREE.SphereGeometry(0.25, 10, 10), new THREE.MeshBasicMaterial({ color: "#ff4a5a" }));
antenna.add(beacon);
const dish = mesh(new THREE.SphereGeometry(1.2, 16, 8, 0, Math.PI * 2, 0, Math.PI / 2.6), mat("#d6cfc4", { side: THREE.DoubleSide }), 0, 0, 0, antenna);
dish.rotation.x = Math.PI * 0.7;

const bench = new THREE.Group(); bench.position.set(24, 0, -10); scene.add(bench);
mesh(new THREE.BoxGeometry(3, 0.15, 1.4), mat("#6d5a48"), 0, 1.1, 0, bench);
[-1.3, 1.3].forEach((x) => mesh(new THREE.BoxGeometry(0.15, 1.1, 1.2), mat("#4b4038"), x, 0.55, 0, bench));
mesh(new THREE.TorusGeometry(0.3, 0.1, 6, 12), mat("#888"), -0.6, 1.3, 0, bench);
mesh(new THREE.BoxGeometry(0.5, 0.3, 0.4), mat("#a33"), 0.7, 1.33, 0, bench);
walls.push([22.5, 25.5, -10.7, -9.3]);
const spareParts = [];   // spare parts he found in the sand, lined up on the bench
for (let i = 0; i < 6; i++) {
  const g = i % 3 === 0 ? new THREE.TorusGeometry(0.12, 0.04, 6, 10) : i % 3 === 1 ? new THREE.CylinderGeometry(0.06, 0.06, 0.3, 6) : new THREE.BoxGeometry(0.2, 0.12, 0.2);
  const p = mesh(g, mat(["#9aa0a6", "#b87333", "#6f7a80"][i % 3]), -1.2 + i * 0.45, 1.28, 0.45, bench);
  p.visible = false; spareParts.push(p);
}
walls.push([13.5, 18.5, -7.5, -4.5]);
// his shelf: things visitors left that he found and kept (up to 20)
const shelf = new THREE.Group(); shelf.position.set(24, 0, -12.6); scene.add(shelf);
[0.5, 1.2, 1.9].forEach((y) => mesh(new THREE.BoxGeometry(3, 0.08, 0.7), mat("#6d5a48"), 0, y, 0, shelf));
[-1.45, 1.45].forEach((x) => mesh(new THREE.BoxGeometry(0.1, 2.1, 0.7), mat("#4b4038"), x, 1.05, 0, shelf));
walls.push([22.4, 25.6, -13, -12.2]);
const HOARD_LOOK = { bolt: ["#b9c0c6", 0], marble: ["#5fb3e6", 1], bottlecap: ["#d0453a", 2], button: ["#e3b341", 2],
  spring: ["#9aa0a6", 3], toycar: ["#d44f8f", 0], shell: ["#f1dcc4", 1], key: ["#c9a13b", 3], crayon: ["#3f8fd2", 3],
  bulb: ["#f6f0c8", 1], flag: ["#e85b4a", 3], pebble: ["#8a8079", 1],
  musicbox: ["#8c5a3c", 0], postcard: ["#6fa8ff", 2], kite: ["#e3b341", 3], harmonica: ["#c9ccd0", 0] };
const hoardItems = [];
function hoardShape(kind) {
  const [color, shape] = HOARD_LOOK[kind] || ["#aaa", 0];
  const g = [new THREE.BoxGeometry(0.22, 0.16, 0.16), new THREE.SphereGeometry(0.12, 10, 8),
    new THREE.CylinderGeometry(0.12, 0.12, 0.05, 12), new THREE.CylinderGeometry(0.04, 0.04, 0.3, 6)][shape];
  return new THREE.Mesh(g, mat(color));
}
function showHoard(kinds) {
  kinds = (kinds || []).slice(-(things.shelf && things.shelf.visible ? 30 : 21));
  const key = kinds.join(",") + (things.shelf && things.shelf.visible ? "+" : "");
  if (shelf.userData.key === key) return;
  shelf.userData.key = key;
  hoardItems.forEach((m) => m.parent && m.parent.remove(m)); hoardItems.length = 0;
  kinds.forEach((k, i) => {
    const m = hoardShape(k);
    const spill = i >= 21 && things.shelf && things.shelf.visible, j = spill ? i - 21 : i;
    const row = Math.floor(j / 7), col = j % 7;
    m.position.set(-1.2 + col * 0.4, 0.62 + row * 0.7, 0);
    (spill ? things.shelf : shelf).add(m); hoardItems.push(m);
  });
}

// ---------------------------------------------------------------- his things (granted wants)
// Each want the owner granted becomes an object where it makes sense (robot/belongings.py).
// Simple shapes, built here; nothing is shown until he actually owns it.
const things = {};          // key -> group (books: one group holding the stack)
const thingWalls = {};      // key -> [xmin, xmax, zmin, zmax], only solid once he owns it
const thingMeshes = [];     // for the look-at label
const BOOK_COLORS = ["#8c2f39", "#2f5d8c", "#3f7a4a", "#b8862f", "#6b4a8c"];
const tarpMat = mat("#c9a46a");
function thingGroup(key, x, z, label) {
  const g = new THREE.Group(); g.position.set(x, 0, z); g.visible = false; g.userData = { key, label };
  scene.add(g); things[key] = g; return g;
}
function tag(g) { g.traverse((o) => { if (o.isMesh) { o.userData.thing = g; thingMeshes.push(o); } }); }
// panel cover: rolled up by the panel, pulled over it in a dust storm
const coverRoll = thingGroup("panel_cover", 19, -5.2);
mesh(new THREE.CylinderGeometry(0.25, 0.25, 2.8, 10), tarpMat, 0, 0.27, 0, coverRoll).rotation.x = Math.PI / 2;
[-0.9, 0.9].forEach((z) => mesh(new THREE.TorusGeometry(0.27, 0.04, 6, 12), mat("#5a4a32"), 0, 0.27, z, coverRoll));
const coverSheet = mesh(new THREE.BoxGeometry(5.2, 0.05, 3.2), tarpMat, 0, 1.82, 0, panel);
coverSheet.rotation.x = -0.5; coverSheet.visible = false;
tag(coverRoll);
// a bigger battery: a chunky pack by his charging dock, with a cable
const bigBat = thingGroup("battery", -10.6, -48.4);
mesh(new THREE.BoxGeometry(1.3, 1.1, 0.9), mat("#2f3a40", { metalness: 0.3 }), 0, 0.55, 0, bigBat);
mesh(new THREE.BoxGeometry(1.32, 0.15, 0.92), mat("#d9b02b"), 0, 0.85, 0, bigBat);
[-0.35, 0.35].forEach((x, i) => mesh(new THREE.CylinderGeometry(0.08, 0.08, 0.15, 8), mat(i ? "#e0455a" : "#222"), x, 1.17, 0, bigBat));
const batGauge = mesh(new THREE.PlaneGeometry(0.8, 0.18), new THREE.MeshBasicMaterial({ color: "#7fe08a" }), 0, 0.45, 0.46, bigBat);
mesh(new THREE.CylinderGeometry(0.04, 0.04, 2.2, 6), mat("#111"), -1.3, 0.05, 0.6, bigBat).rotation.z = Math.PI / 2;
thingWalls.battery = [-11.3, -9.9, -48.9, -47.9];
tag(bigBat);
// a box of spare parts, on the sand by his bench
const partsBox = thingGroup("parts_box", 21.9, -9.6);
mesh(new THREE.BoxGeometry(0.9, 0.5, 0.6), mat("#4f6b3a"), 0, 0.25, 0, partsBox);
mesh(new THREE.BoxGeometry(0.92, 0.06, 0.62), mat("#3c5230"), 0, 0.53, -0.18, partsBox).rotation.x = -0.9;
[["#9aa0a6", -0.2], ["#b87333", 0.05], ["#6f7a80", 0.25]].forEach(([c, x]) =>
  mesh(new THREE.TorusGeometry(0.08, 0.03, 6, 10), mat(c), x, 0.52, 0.05, partsBox));
thingWalls.parts_box = [21.4, 22.4, -9.95, -9.25];
tag(partsBox);
// a can of oil, on his bench
const oilCan = thingGroup("oil", 25.25, -10.35);
mesh(new THREE.CylinderGeometry(0.16, 0.18, 0.4, 12), mat("#c0392b", { metalness: 0.4, roughness: 0.5 }), 0, 1.38, 0, oilCan);
mesh(new THREE.CylinderGeometry(0.02, 0.04, 0.4, 6), mat("#9aa0a6"), 0.15, 1.65, 0, oilCan).rotation.z = -0.8;
tag(oilCan);
// a stronger radio, on his bench (its little light blinks while he tinkers)
const radio = thingGroup("radio", 22.85, -10.35);
mesh(new THREE.BoxGeometry(0.6, 0.35, 0.3), mat("#5b4636"), 0, 1.35, 0, radio);
mesh(new THREE.CircleGeometry(0.11, 12), mat("#2a2a2a"), -0.13, 1.35, 0.16, radio);
mesh(new THREE.CylinderGeometry(0.01, 0.01, 0.7, 4), mat("#ccc"), 0.22, 1.85, 0, radio).rotation.z = -0.3;
const radioLight = mesh(new THREE.SphereGeometry(0.035, 6, 6), new THREE.MeshBasicMaterial({ color: "#3fdc6a" }), 0.16, 1.42, 0.16, radio);
tag(radio);
// someone to talk to: a little puppet friend, sitting on a crate at his sky spot
const puppet = thingGroup("company", -6.6, 15.2);
mesh(new THREE.BoxGeometry(0.7, 0.5, 0.7), mat("#7a5a3a"), 0, 0.25, 0, puppet);
mesh(new THREE.ConeGeometry(0.25, 0.55, 10), mat("#2f5d8c"), 0, 0.78, 0, puppet);
mesh(new THREE.SphereGeometry(0.17, 12, 10), mat("#f1dcc4"), 0, 1.15, 0, puppet);
mesh(new THREE.SphereGeometry(0.05, 8, 6), mat("#e0455a"), 0, 1.13, 0.17, puppet);
mesh(new THREE.ConeGeometry(0.14, 0.35, 10), mat("#f2c94c"), 0, 1.42, 0, puppet).rotation.z = 0.25;
mesh(new THREE.SphereGeometry(0.05, 6, 6), mat("#e0455a"), -0.08, 1.6, 0, puppet);
thingWalls.company = [-7, -6.2, 14.8, 15.6];
tag(puppet);
// a telescope on a tripod at his sky spot, pointing at where Earth rises
const scope = thingGroup("telescope", -9.6, 13);
const apex = new THREE.Vector3(0, 1.45, 0), UP = new THREE.Vector3(0, 1, 0);
[0, 2.1, 4.2].forEach((a) => {   // three legs from the sand up to one point
  const foot = new THREE.Vector3(Math.cos(a) * 0.45, 0, Math.sin(a) * 0.45), d = apex.clone().sub(foot);
  const leg = mesh(new THREE.CylinderGeometry(0.03, 0.03, d.length(), 5), mat("#3d4146"), 0, 0, 0, scope);
  leg.position.copy(foot).addScaledVector(d, 0.5); leg.quaternion.setFromUnitVectors(UP, d.normalize());
});
const tube = new THREE.Group(); tube.position.copy(apex); scope.add(tube);
mesh(new THREE.CylinderGeometry(0.1, 0.13, 1.3, 12), mat("#e8e2d4", { metalness: 0.2 }), 0, 0.3, 0, tube);
mesh(new THREE.CylinderGeometry(0.135, 0.135, 0.12, 12), mat("#c05a32"), 0, 0.92, 0, tube);
tube.quaternion.setFromUnitVectors(UP, new THREE.Vector3(-0.45, 0.6, -0.65).normalize());   // toward where Earth shows at night
thingWalls.telescope = [-10, -9.2, 12.6, 13.4];
tag(scope);
// a dictionary, open on a reading stand at his thinking spot
const dict = thingGroup("dictionary", 1.5, -40.6);
mesh(new THREE.CylinderGeometry(0.05, 0.08, 1.1, 6), mat("#4b4038"), 0, 0.55, 0, dict);
const stand = mesh(new THREE.BoxGeometry(0.7, 0.05, 0.5), mat("#6d5a48"), 0, 1.12, 0, dict); stand.rotation.x = 0.5;
[-0.17, 0.17].forEach((x, i) => { const p = mesh(new THREE.BoxGeometry(0.32, 0.08, 0.46), mat("#f4ead6"), x, 1.18, 0.02, dict); p.rotation.set(0.5, 0, i ? -0.08 : 0.08); });
mesh(new THREE.BoxGeometry(0.68, 0.05, 0.48), mat("#2f3b6a"), 0, 1.14, 0.0, dict).rotation.x = 0.5;
thingWalls.dictionary = [1.2, 1.8, -40.9, -40.3];
tag(dict);
// a second workbench, by his old terminal (lessons spread out on it)
const bench2 = thingGroup("second_bench", 9.3, -48.3);
mesh(new THREE.BoxGeometry(2.6, 0.12, 1.1), mat("#7a6a55"), 0, 1.0, 0, bench2);
[[-1.2, -0.45], [1.2, -0.45], [-1.2, 0.45], [1.2, 0.45]].forEach(([x, z]) => mesh(new THREE.BoxGeometry(0.1, 1.0, 0.1), mat("#3d4146"), x, 0.5, z, bench2));
[-0.8, -0.2, 0.5].forEach((x, i) => mesh(new THREE.BoxGeometry(0.4, 0.01, 0.5), mat("#f4ead6"), x, 1.07 + i * 0.005, (i - 1) * 0.12, bench2).rotation.y = (i - 1) * 0.3);
mesh(new THREE.BoxGeometry(0.5, 0.25, 0.3), mat("#c27c2c"), 1.0, 1.18, -0.3, bench2);
thingWalls.second_bench = [7.9, 10.7, -48.9, -47.7];
tag(bench2);
// books he wished for, stacked on his computer desk (one per book)
const bookStack = new THREE.Group(); bookStack.position.set(-0.95, 1.06, 0.25); bookStack.visible = false;
bookStack.userData = { key: "book" }; desk.add(bookStack); things.book = bookStack;
// a bigger shelf, next to his old one (the hoard spills onto it)
const shelf2 = thingGroup("shelf", 20.6, -12.6);
[0.5, 1.2, 1.9, 2.6].forEach((y) => mesh(new THREE.BoxGeometry(3, 0.08, 0.7), mat("#7a6450"), 0, y, 0, shelf2));
[-1.45, 1.45].forEach((x) => mesh(new THREE.BoxGeometry(0.1, 2.8, 0.7), mat("#4b4038"), x, 1.4, 0, shelf2));
thingWalls.shelf = [19, 22.2, -13, -12.2];
tag(shelf2);
// a lamp for the warehouse at night: a tall work lamp leaning over his sorting spot
const lampG = thingGroup("lamp", 2.2, -31.2);
mesh(new THREE.CylinderGeometry(0.35, 0.4, 0.1, 12), mat("#3d4146"), 0, 0.05, 0, lampG);
mesh(new THREE.CylinderGeometry(0.04, 0.04, 3.2, 6), mat("#d9b02b"), 0, 1.6, 0, lampG);
mesh(new THREE.CylinderGeometry(0.03, 0.03, 1.6, 6), mat("#d9b02b"), -0.7, 3.1, 0, lampG).rotation.z = Math.PI / 2.4;
const lampShade = mesh(new THREE.ConeGeometry(0.35, 0.4, 12, 1, true), mat("#2f3b33", { emissive: "#ffcf7a", emissiveIntensity: 0, side: THREE.DoubleSide }), -1.4, 2.85, 0, lampG);
const lampBulb = mesh(new THREE.SphereGeometry(0.12, 8, 6), new THREE.MeshBasicMaterial({ color: "#7a6a4a" }), -1.4, 2.7, 0, lampG);
const lampLight = new THREE.PointLight("#ffcf7a", 0, 12, 1.5); lampLight.position.set(-1.4, 2.5, 0); lampG.add(lampLight);
thingWalls.lamp = [1.8, 2.6, -31.6, -30.8];
tag(lampG);

// where he stands to look at (or use) each thing
const THING_SPOTS = { panel_cover: [18.6, -3.8], battery: [-10.6, -46.9], parts_box: [21.9, -8.5], oil: [25.2, -8.8],
  radio: [22.9, -8.8], company: [-6.6, 13.9], telescope: [-8.9, 13.9], dictionary: [1.5, -39.4], second_bench: [9.3, -47],
  book: [-4.9, -47.1], shelf: [20.6, -11.4], lamp: [0.6, -31.4] };
let owned = {};             // key -> belonging (books: a list)
function showThings(list) {
  list = list || [];
  const key = list.map((b) => b.key + ":" + (b.topic || "")).join(",");
  if (showThings.key === key) return;
  showThings.key = key;
  owned = {};
  list.forEach((b) => { if (b.key === "book") (owned.book = owned.book || []).push(b); else owned[b.key] = b; });
  Object.keys(things).forEach((k) => (things[k].visible = !!owned[k]));
  // the book stack: one book per book he was given (newest on top)
  while (bookStack.children.length) {
    const m = bookStack.children.pop();
    const i = thingMeshes.indexOf(m); if (i >= 0) thingMeshes.splice(i, 1);
  }
  (owned.book || []).slice(-6).forEach((b, i) => {
    const m = mesh(new THREE.BoxGeometry(0.42 - (i % 2) * 0.04, 0.1, 0.3), mat(BOOK_COLORS[i % BOOK_COLORS.length]), 0, 0.05 + i * 0.105, 0, bookStack);
    m.rotation.y = ((i * 37) % 7 - 3) * 0.06;
    m.userData.thing = bookStack; m.userData.book = b; thingMeshes.push(m);
  });
}
function thingText(obj) {
  const g = obj.userData.thing, k = g.userData.key;
  const b = obj.userData.book || owned[k];
  if (!b || Array.isArray(b)) return "";
  return b.text + "  · a gift on sol " + (b.sol || "?") + (b.note ? " (" + b.note + ")" : "") + "  · " + b.does;
}

// ---------------------------------------------------------------- Tim Bolts, the old coffee kiosk (robot/cafe.py)
// An original parody kiosk (its own teal-and-cream look, a lightning-bolt sign), not any real chain.
// Research earns him Bolt coins; he rolls over here to spend them on warm oil and Bolt Bits.
const KIOSK = { x: 10, z: 8 };   // right beside the path where you arrive, serving window facing it
const kiosk = new THREE.Group(); kiosk.position.set(KIOSK.x, 0, KIOSK.z); kiosk.rotation.y = -Math.PI / 2; kiosk.scale.setScalar(1.25); scene.add(kiosk);
const kioskMeshes = [];
const creamMat = mat("#efe3c8"), tealMat = mat("#1f7a78"), kioskTrim = mat("#2b2f33");
const km = (geo, m, x, y, z) => { const o = mesh(geo, m, x, y, z, kiosk); kioskMeshes.push(o); return o; };
// the simple blocks below stand in until the Blender model (web/models/kiosk.glb) loads, then hide
const kioskBlocks = [];
const kb = (geo, m, x, y, z) => { const o = km(geo, m, x, y, z); kioskBlocks.push(o); return o; };
kb(new THREE.BoxGeometry(5, 3.2, 4), creamMat, 0, 1.6, 0);                              // the booth
kb(new THREE.BoxGeometry(5.6, 0.3, 4.6), tealMat, 0, 3.35, 0);                          // roof
kb(new THREE.BoxGeometry(5.04, 0.5, 4.04), tealMat, 0, 0.25, 0);                        // teal skirt
for (let i = 0; i < 6; i++) {                                                            // striped awning
  const a = kb(new THREE.BoxGeometry(5.4 / 6, 0.06, 1.1), i % 2 ? creamMat : tealMat, -2.25 + i * 0.9, 2.85, 2.45);
  a.rotation.x = 0.38;
}
const kioskWindowMat = new THREE.MeshStandardMaterial({ color: "#3a2a1c", emissive: "#ffb85c", emissiveIntensity: 0.1 });
kb(new THREE.PlaneGeometry(3, 1.2), kioskWindowMat, 0, 1.85, 2.01);                     // serving window
kb(new THREE.BoxGeometry(3.4, 0.12, 0.7), kioskTrim, 0, 1.2, 2.3);                       // counter
// the serving arm inside the window
const serveArm = new THREE.Group(); serveArm.position.set(-0.9, 2.3, 1.7); kiosk.add(serveArm);
mesh(new THREE.BoxGeometry(0.12, 0.8, 0.12), mat("#9aa0a6", { metalness: 0.4 }), 0, -0.4, 0, serveArm);
mesh(new THREE.BoxGeometry(0.25, 0.1, 0.25), mat("#6d7377"), 0, -0.82, 0, serveArm);
// a big cup on the roof
kb(new THREE.CylinderGeometry(0.55, 0.4, 0.95, 16), creamMat, 1.75, 3.98, 1.2);
kb(new THREE.CylinderGeometry(0.56, 0.56, 0.18, 16), tealMat, 1.75, 4.1, 1.2);
kb(new THREE.TorusGeometry(0.25, 0.07, 6, 12), creamMat, 2.3, 4.0, 1.2).rotation.y = Math.PI / 2;
// the sign: name and a lightning bolt, front and back
const kioskSign = document.createElement("canvas"); kioskSign.width = 512; kioskSign.height = 128;
{ const c = kioskSign.getContext("2d");
  c.fillStyle = "#1f7a78"; c.fillRect(0, 0, 512, 128); c.fillStyle = "#efe3c8"; c.fillRect(6, 6, 500, 116);
  c.fillStyle = "#1f7a78"; c.fillRect(12, 12, 488, 104);
  c.fillStyle = "#f2c94c"; c.beginPath();                                                  // the bolt
  [[60, 18], [30, 70], [54, 70], [40, 112], [88, 52], [62, 52], [80, 18]].forEach(([x, y], i) => (i ? c.lineTo(x, y) : c.moveTo(x, y)));
  c.closePath(); c.fill();
  c.fillStyle = "#efe3c8"; c.font = "bold 54px sans-serif"; c.textAlign = "center"; c.fillText("TIM BOLTS", 292, 74);
  c.font = "22px sans-serif"; c.fillText("warm oil · Bolt Bits · since long ago", 292, 104); }
const kioskSignMat = new THREE.MeshStandardMaterial({ map: new THREE.CanvasTexture(kioskSign), emissive: "#ffffff", emissiveIntensity: 0.05 });
km(new THREE.PlaneGeometry(3.6, 0.9), kioskSignMat, -0.5, 4.0, 1.225);
km(new THREE.PlaneGeometry(3.6, 0.9), kioskSignMat, -0.5, 4.0, 1.175).rotation.y = Math.PI;
kb(new THREE.BoxGeometry(0.1, 0.7, 0.1), kioskTrim, -0.5, 3.5, 1.2);
// menu board beside the window
const kioskMenu = document.createElement("canvas"); kioskMenu.width = 256; kioskMenu.height = 192;
{ const c = kioskMenu.getContext("2d"); c.fillStyle = "#23282b"; c.fillRect(0, 0, 256, 192);
  c.fillStyle = "#f2c94c"; c.font = "bold 26px sans-serif"; c.fillText("MENU", 18, 38);
  c.fillStyle = "#efe3c8"; c.font = "20px sans-serif";
  c.fillText("double-double oil   3", 18, 84); c.fillText("Bolt Bits                2", 18, 120);
  c.font = "15px sans-serif"; c.fillStyle = "#9fd8d4"; c.fillText("Bolt coins only. earn them reading!", 18, 166); }
km(new THREE.PlaneGeometry(1.1, 0.82), new THREE.MeshStandardMaterial({ map: new THREE.CanvasTexture(kioskMenu) }), 2.0, 1.9, 2.03);
// open / closed light
const openMat = new THREE.MeshBasicMaterial({ color: "#3fdc6a" });
km(new THREE.SphereGeometry(0.12, 10, 8), openMat, -2.0, 2.6, 2.05);
// his cup on the counter, with a little steam, while he's there
const kioskCup = new THREE.Group(); kioskCup.position.set(0.3, 1.26, 2.4); kioskCup.visible = false; kiosk.add(kioskCup);
mesh(new THREE.CylinderGeometry(0.13, 0.1, 0.26, 12), creamMat, 0, 0.13, 0, kioskCup);
mesh(new THREE.CylinderGeometry(0.135, 0.135, 0.04, 12), tealMat, 0, 0.27, 0, kioskCup);
const kioskBits = mesh(new THREE.BoxGeometry(0.3, 0.16, 0.2), mat("#d9b02b"), -0.35, 0.08, 0, kioskCup);
const steam = [0, 1, 2].map((i) => mesh(new THREE.SphereGeometry(0.06, 6, 6),
  new THREE.MeshBasicMaterial({ color: "#ffffff", transparent: true, opacity: 0.5 }), 0, 0.4 + i * 0.15, 0, kioskCup));
const kioskLight = new THREE.PointLight("#ffc27a", 0, 10, 1.5); kioskLight.position.set(0, 2.2, 3); kiosk.add(kioskLight);
walls.push([KIOSK.x - 3.4, KIOSK.x + 2.5, KIOSK.z - 3.4, KIOSK.z + 4.0]);   // the bin stands out on one side
function kioskText() {
  const cf = (st && st.cafe) || {};
  const order = st && st.action === "cafe" && cf.order && cf.order.length ? "  · Bozo is having " + cf.order.join(" and ") : "";
  return "Tim Bolts, an old coffee kiosk left on Mars  · " + (cf.open ? "open now" : "closed") + " (" + (cf.hours || "7:00 to 21:00") +
    ")  · Bozo's card: " + (cf.coins || 0) + " Bolt coins, earned by reading and research" + order;
}

// ---------------------------------------------------------------- Bozo
const bozo = new THREE.Group(); scene.add(bozo);
const body = new THREE.Group(); bozo.add(body);
const tan = mat("#c9b79c"), dark = mat("#3a3a3a"), rust = mat("#9a5a32");
[-0.6, 0.6].forEach((x) => mesh(new THREE.BoxGeometry(0.34, 0.48, 1.86), dark, x, 0.25, 0, body));   // treads
mesh(new THREE.BoxGeometry(1.2, 1.1, 1.0), tan, 0, 1.0, 0, body);                     // torso
mesh(new THREE.BoxGeometry(1.24, 0.12, 1.04), rust, 0, 1.5, 0, body);
let chest = mesh(new THREE.PlaneGeometry(0.6, 0.22), new THREE.MeshBasicMaterial({ color: "#7fe08a" }), 0, 1.15, 0.51, body);
const head = new THREE.Group(); head.position.y = 1.95; body.add(head);
mesh(new THREE.BoxGeometry(0.86, 0.46, 0.62), mat("#d8c7ab"), 0, 0.02, 0, head);
const eyeMat = new THREE.MeshBasicMaterial({ color: "#2b9fd6" });
const eyes = [[-0.19, 0.08], [0.19, 0.11]].map(([x, r]) => mesh(new THREE.SphereGeometry(r, 10, 10), eyeMat, x, 0.02, 0.33, head));
mesh(new THREE.CylinderGeometry(0.03, 0.03, 0.5, 6), dark, 0.15, 0.6, 0, head);
let bulb = mesh(new THREE.SphereGeometry(0.09, 8, 8), new THREE.MeshBasicMaterial({ color: "#e0455a" }), 0.15, 0.88, 0, head);
const arms = [-1, 1].map((s) => { const a = new THREE.Group(); a.position.set(s * 0.68, 1.4, 0); body.add(a);
  mesh(new THREE.BoxGeometry(0.16, 0.8, 0.16), mat("#8d7d66"), 0, -0.4, 0, a); return a; });
// a printed lesson he carries from the terminal to the racks
const paper = mesh(new THREE.BoxGeometry(0.34, 0.02, 0.44), new THREE.MeshBasicMaterial({ color: "#f4ead6" }), 0, -0.85, 0.12, arms[1]);
paper.visible = false;
const bolts = [];
for (let i = 0; i < 5; i++) { const b = mesh(new THREE.SphereGeometry(0.05, 6, 6), mat("#999"), -0.4 + i * 0.2, 0.7, 0.51, body); b.visible = false; bolts.push(b); }

// His modelled body (web/models/<name>.glb, built by tools/bozo_model.py in Blender, or any
// other .glb). The blocks above stay as the fallback: they are only hidden once a model loads.
// ?model=off keeps the blocks, ?model=<name> loads web/models/<name>.glb instead of bozo.glb.
// A model with nodes named Head, Arm_R, Arm_L, Eye_R, Eye_L, Bulb and Chest gets the full
// animation; any other model (one whole mesh) is sized to fit and moves as one piece.
const MODEL = (new URLSearchParams(location.search).get("model") || "bozo").toLowerCase();
if (MODEL !== "off" && /^[a-z0-9_-]{1,40}$/.test(MODEL)) {
  new GLTFLoader().load("models/" + MODEL + ".glb", (gltf) => useModel(gltf.scene),
    undefined, (err) => console.warn("Bozo model not loaded, keeping the block robot:", err && err.message));
}
function useModel(root) {
  const keep = new Set([...bolts, paper]);
  const blocks = [];
  body.traverse((o) => { if (o.isMesh && !keep.has(o)) blocks.push(o); });
  root.traverse((o) => { if (o.isMesh) { o.castShadow = true; o.receiveShadow = true; } });
  const part = (n) => root.getObjectByName(n);
  const pivot = (node, group) => { group.add(node); node.position.set(0, 0, 0); node.rotation.set(0, 0, 0); };
  if (part("Head")) {
    pivot(part("Head"), head);
    [["Arm_R", arms[0]], ["Arm_L", arms[1]]].forEach(([n, g]) => part(n) && pivot(part(n), g));
    // the glowing bits keep the old materials, so mood, battery and glitches still show
    const newEyes = ["Eye_R", "Eye_L"].map(part).filter(Boolean);
    if (newEyes.length) { newEyes.forEach((e) => (e.material = eyeMat)); eyes.length = 0; eyes.push(...newEyes); }
    if (part("Bulb")) { part("Bulb").material = bulb.material; bulb = part("Bulb"); }
    if (part("Chest")) { part("Chest").material = chest.material; chest = part("Chest"); }
  } else {
    // a whole-body model: stand it on the ground, about as tall as he is, facing forward
    const box3 = new THREE.Box3().setFromObject(root), size = box3.getSize(new THREE.Vector3());
    const k = 2.6 / (size.y || 1);
    root.scale.setScalar(k);
    root.position.set(-(box3.min.x + size.x / 2) * k, -box3.min.y * k, -(box3.min.z + size.z / 2) * k);
    bolts.forEach((b) => body.remove(b)); bolts.length = 0;
  }
  body.add(root);
  blocks.forEach((o) => (o.visible = false));
}

// Tim Bolts' modelled kiosk (web/models/kiosk.glb, built by tools/kiosk_model.py in Blender).
// It is laid out in the same kiosk units as the blocks, which stay as the fallback (and with
// ?model=off). The sign, menu, open light, serving arm and his cup stay drawn here, so they
// keep working; the model's "Window" takes the glowing hatch material.
if (MODEL !== "off") {
  new GLTFLoader().load("models/kiosk.glb", (gltf) => {
    const root = gltf.scene;
    root.traverse((o) => { if (o.isMesh) { o.castShadow = true; o.receiveShadow = true; kioskMeshes.push(o); } });
    const win = root.getObjectByName("Window");
    if (win) win.material = kioskWindowMat;
    kiosk.add(root);
    kioskBlocks.forEach((o) => { o.visible = false; kioskMeshes.splice(kioskMeshes.indexOf(o), 1); });
  }, undefined, (err) => console.warn("Tim Bolts model not loaded, keeping the block kiosk:", err && err.message));
}

// where he goes for each action
const SPOTS = {
  recharge: [14, -3.5], sleep: [-13, -47.5], sort_racks: [0, -32], draw: [-12, -18.6], research: [13, -47.6], browse: [-4, -47.1],
  ponder: [0, -40], wander: [24, 16], watch_sky: [-8, 14], tinker: [24, -8.5], cafe: [KIOSK.x - 4.4, KIOSK.z],
  garden: [GH.x + 4.5, GH.z], visit: [36.6, 23.2], repair_shop: [30.2, -1],
  ...MORE_SPOTS,     // shelter, workshop, market, explore (web/world_more.js)
};
bozo.position.set(0, 0, -10);
let target = new THREE.Vector3(0, 0, -10);
let wanderSeed = 0;

// ---------------------------------------------------------------- you (first person)
const you = { x: 0, z: 16, yaw: 0, pitch: -0.05 };
const keys = {};
const bob = { phase: 0, amp: 0 };   // camera head bob while walking/running
window.bozoWorld = { you, bozo, get pip() { return pip; } };   // handy for testing in the browser console
addEventListener("keydown", (e) => { if (document.activeElement && /INPUT|TEXTAREA/.test(document.activeElement.tagName)) return;
  if (!document.getElementById("tour").hidden) return;
  keys[e.key.toLowerCase()] = true; if (["arrowup", "arrowdown", "arrowleft", "arrowright", " "].includes(e.key.toLowerCase()) && box.matches(":hover")) e.preventDefault(); });
addEventListener("keyup", (e) => { keys[e.key.toLowerCase()] = false; });

// drag to look (mouse or one finger on the right side), joystick on touch
let look = null;
renderer.domElement.addEventListener("pointerdown", (e) => {
  if (e.pointerType === "touch" && e.offsetX < box.clientWidth * 0.4 && e.offsetY > box.clientHeight * 0.55) return;
  look = { id: e.pointerId, x: e.clientX, y: e.clientY, x0: e.clientX, y0: e.clientY, t0: performance.now() };
  renderer.domElement.setPointerCapture(e.pointerId);
});
renderer.domElement.addEventListener("pointermove", (e) => {
  if (!look || look.id !== e.pointerId) return;
  you.yaw -= (e.clientX - look.x) * 0.005;
  you.pitch = Math.max(-1.1, Math.min(1.1, you.pitch - (e.clientY - look.y) * 0.005));
  look.x = e.clientX; look.y = e.clientY;
});
renderer.domElement.addEventListener("pointerup", (e) => {
  // a click or tap (not a drag) on a drawing starts a warehouse tour
  if (look && look.id === e.pointerId && Math.hypot(e.clientX - look.x0, e.clientY - look.y0) < 8 &&
      performance.now() - look.t0 < 500) {
    const r = renderer.domElement.getBoundingClientRect();
    tourAt({ x: ((e.clientX - r.left) / r.width) * 2 - 1, y: -((e.clientY - r.top) / r.height) * 2 + 1 });
  }
  look = null;
});

const stick = document.getElementById("stick"), knob = stick.firstElementChild;
let joy = { x: 0, y: 0, id: null, cx: 0, cy: 0 };
stick.addEventListener("pointerdown", (e) => { const r = stick.getBoundingClientRect();
  joy = { id: e.pointerId, cx: r.left + r.width / 2, cy: r.top + r.height / 2, x: 0, y: 0 }; stick.setPointerCapture(e.pointerId); e.preventDefault(); });
stick.addEventListener("pointermove", (e) => { if (joy.id !== e.pointerId) return;
  let dx = (e.clientX - joy.cx) / 40, dy = (e.clientY - joy.cy) / 40; const m = Math.hypot(dx, dy); if (m > 1) { dx /= m; dy /= m; }
  joy.x = dx; joy.y = dy; knob.style.transform = "translate(" + dx * 30 + "px," + dy * 30 + "px)"; });
const joyEnd = () => { joy = { x: 0, y: 0, id: null }; knob.style.transform = ""; };
stick.addEventListener("pointerup", joyEnd); stick.addEventListener("pointercancel", joyEnd);
document.getElementById("find-bozo").addEventListener("click", () => {
  const dx = bozo.position.x - you.x, dz = bozo.position.z - you.z, d = Math.hypot(dx, dz) || 1;
  you.x = bozo.position.x - (dx / d) * 7; you.z = bozo.position.z - (dz / d) * 7;
  if (ghInside(bozo.position.x, bozo.position.z)) {     // in the greenhouse: stand in the aisle near him
    you.z = GH.z; you.x = bozo.position.x + 2.6;
    if (blocked(you.x, you.z)) you.x = bozo.position.x - 2.6;
  }
  if (blocked(you.x, you.z)) { you.x = bozo.position.x; you.z = bozo.position.z + 7; }
  you.yaw = Math.atan2(-(bozo.position.x - you.x), -(bozo.position.z - you.z)); you.pitch = -0.1;
});

function blocked(x, z) {
  const r = 0.45;
  const hit = (w) => x > w[0] - r && x < w[1] + r && z > w[2] - r && z < w[3] + r;
  return walls.some(hit) || Object.keys(thingWalls).some((k) => things[k].visible && hit(thingWalls[k])) ||
    Math.hypot(x - bozo.position.x, z - bozo.position.z) < 1.3 || Math.hypot(x, z) > 120;
}

// ---------------------------------------------------------------- talking with you (chat -> "bozo-talk", app.js)
// While he "types" he looks at you and blinks his bulb; when a line arrives it shows in his speech bubble and he
// moves with it (wave, nod, think, shrug, a happy bounce, arms up, a yawn...). Typing in the chat box makes him
// turn to you and listen. Only looks: nothing here changes his state.
const talk = { until: 0, t0: 0, emote: "", text: "", typing: false, listenUntil: 0 };
addEventListener("bozo-talk", (e) => {
  const d = e.detail || {}, now = clock.elapsedTime;
  if (d.typing) { talk.typing = true; talk.until = now + 4; talk.text = "· · ·"; talk.emote = "typing"; talk.t0 = now; }
  else {
    talk.typing = false; talk.text = String(d.text || "").slice(0, 160); talk.emote = d.emote || "";
    talk.t0 = now; talk.until = now + Math.max(5, Math.min(10, 2 + talk.text.length * 0.06));
    talk.asks = !!d.asks;
  }
  bubble.textContent = talk.text;
  bubble.classList.add("speak");
  bubble.classList.toggle("dots", talk.typing);
});
addEventListener("bozo-listen", () => { talk.listenUntil = clock.elapsedTime + 4; });
function talkFrame(t, dt, a, moving) {
  const talking = t < talk.until, listening = t < talk.listenUntil;
  if (!talking && bubble.classList.contains("speak")) {
    bubble.classList.remove("speak", "dots");
    bubble.textContent = st ? st.thought : "";
  }
  if (!talking && !listening) { eyes.forEach((e) => { if (e.userData.s0) e.scale.copy(e.userData.s0); }); return false; }
  // turn to face you (he can talk while he works, but he looks up)
  const want = Math.atan2(you.x - bozo.position.x, you.z - bozo.position.z);
  let dr = want - bozo.rotation.y; dr = Math.atan2(Math.sin(dr), Math.cos(dr));
  if (!moving) bozo.rotation.y += dr * Math.min(1, dt * 5);
  const k = t - talk.t0, sway = Math.sin(t * 3);
  head.rotation.x = -0.08; head.rotation.y = 0;
  head.rotation.z = listening && !talking ? 0.18 : 0;          // listening: a little head tilt
  if (talking) {
    // his eyes pulse as he "speaks" a line
    eyes.forEach((e) => {
      if (!e.userData.s0) e.userData.s0 = e.scale.clone();
      const p = talk.typing ? 1 : k < talk.text.length * 0.045 ? 1 + 0.18 * Math.abs(Math.sin(t * 16)) : 1;
      e.scale.copy(e.userData.s0).multiplyScalar(p);
    });
    const em = talk.typing ? "typing" : talk.emote;
    if (em === "typing") { head.rotation.z = 0.15 + Math.sin(t * 2) * 0.05; bulb.material.color.set(Math.sin(t * 10) > 0 ? "#f2c94c" : "#e0455a"); }
    else if (em === "wave") arms[0].rotation.z = -2.4 + Math.sin(t * 8) * 0.45;
    else if (em === "happy") { body.position.y = Math.abs(Math.sin(t * 9)) * 0.09 * Math.max(0, 1 - k / 2.5); arms[0].rotation.z = -0.5; arms[1].rotation.z = 0.5; }
    else if (em === "excited") { arms[0].rotation.z = -2.6 + Math.sin(t * 9) * 0.25; arms[1].rotation.z = 2.6 - Math.sin(t * 9) * 0.25;
      body.position.y = Math.abs(Math.sin(t * 7)) * 0.07 * Math.max(0, 1 - k / 2); bulb.material.color.set("#f2c94c"); }
    else if (em === "nod") head.rotation.x = k < 1.4 ? Math.sin(k * 9) * 0.2 : -0.05;
    else if (em === "think") { head.rotation.z = 0.22; head.rotation.x = -0.15; arms[1].rotation.x = -1.7; arms[1].rotation.z = 0.35; }
    else if (em === "sad") { head.rotation.x = 0.32; arms[0].rotation.z = -0.08; arms[1].rotation.z = 0.08; }
    else if (em === "shrug") { const u = k < 1.2 ? Math.sin(k * Math.PI / 1.2) : 0; arms[0].rotation.z = -0.7 * u; arms[1].rotation.z = 0.7 * u; head.rotation.z = 0.15 * u; }
    else if (em === "yawn") { const u = k < 2 ? Math.sin(k * Math.PI / 2) : 0; arms[0].rotation.z = -2.8 * u; arms[1].rotation.z = 2.8 * u; head.rotation.x = -0.35 * u; }
    else if (em === "wistful") head.rotation.x = -0.45;
    else if (em === "busy") arms[1].rotation.x = -1.2 + Math.sin(t * 6) * 0.3;
    if (talk.asks && k > talk.text.length * 0.03) head.rotation.z = 0.24 + sway * 0.03;   // a question: tilt and wait
  }
  return true;
}

// ---------------------------------------------------------------- live state
let st = null;
const bubble = document.getElementById("bubble3d");
addEventListener("bozo-state", (e) => {
  st = e.detail;
  const wk = st.work || {};
  if (wk.working && wk.id !== workId) { workId = wk.id; workT0 = clock.elapsedTime; }
  if (!wk.working) workId = 0;
  drawScreen(wk, true);
  const pcKey = JSON.stringify([st.computer && st.computer.on, st.computer && st.computer.page && st.computer.page.title, st.computer && st.computer.query]);
  if (pcKey !== drawPc.key) { drawPc.key = pcKey; drawPc(st.computer); }
  const spot = (SPOTS[st.action] || [0, -10]).slice();
  if (st.action === "wander") { wanderSeed++; spot[0] = 20 + Math.sin(wanderSeed) * 8; spot[1] = 14 + Math.cos(wanderSeed) * 8; }
  if (st.action === "explore") { more.show(st); const f = more.spotFor("explore"); spot[0] = f[0]; spot[1] = f[1]; }
  target.set(spot[0], 0, spot[1]);
  const w = st.world || {};
  antSegs.forEach((g, i) => (g.visible = i < Math.min(16, w.antenna_segments || 1)));
  beacon.position.y = Math.min(16, w.antenna_segments || 1) * 1.4 + 0.2;
  dish.position.y = beacon.position.y - 1.2;
  patches.forEach((p, i) => (p.visible = i < (w.panel_patches || 0)));
  bolts.forEach((b, i) => (b.visible = i < (w.repairs || 0)));
  lights.forEach((l, i) => { const on = i < (w.console_lights || 0); l.material.emissive.set(on ? ["#3fdc6a", "#f2c94c", "#6fa8ff"][i % 3] : "#000"); });
  eyeMat.color.set(st.action === "sleep" ? "#33424d" : st.mood === "muddled" ? "#e0a030" : "#2b9fd6");
  bulb.material.color.set(st.mood === "proud" ? "#f2c94c" : "#e0455a");
  const b = (st.needs.battery || 0) / 100;
  chest.scale.x = Math.max(0.05, b); chest.material.color.set(b < 0.2 ? "#e0455a" : "#7fe08a");
  if (!bubble.classList.contains("speak")) bubble.textContent = st.thought;
  const bd = st.body || {};
  spareParts.forEach((p, i) => (p.visible = i < (bd.parts || 0)));
  showThings(st.belongings);
  showHoard(st.hoard);
  if (owned.telescope && st.action === "watch_sky") target.set(THING_SPOTS.telescope[0], 0, THING_SPOTS.telescope[1]);
  admireKey = st.admiring && things[st.admiring] && st.action !== "sleep" && !(st.work && st.work.working) ? st.admiring : "";
  if (admireKey) target.set(THING_SPOTS[admireKey][0], 0, THING_SPOTS[admireKey][1]);
  wornLean = { "in good shape": 0, "a bit squeaky": 0.02, "rattly": 0.05, "falling apart": 0.09 }[bd.condition] || 0;
  glitch = bd.glitch || "";
  const mr = st.mars || {};
  storm = mr.storm ? mr.storm_strength || 0.5 : 0;
  pipSt = st.pet || null;
  onKey = (st.whats_on && st.whats_on.now && st.whats_on.now.key) || "";
});
let admireKey = "", wornLean = 0, glitch = "", storm = 0, workId = 0, workT0 = 0, lastBlink = 0;
const DUST = new THREE.Color("#8a5a3a");

// ---------------------------------------------------------------- racks with drawings
const loader = [];
async function loadRacks() {
  try {
    const rows = await (await fetch("/api/racks?limit=48")).json();
    loader.forEach((m) => scene.remove(m)); loader.length = 0;
    // fill the shelves nearest the door first
    const order = rackSlots.slice().sort((a, b) => (b.near - a.near) || (b.y < a.y ? 1 : -1) * 0 || a.x - b.x);
    rows.slice(0, order.length).forEach((m, i) => {
      const s = order[i];
      const c = document.createElement("canvas"); c.width = 240; c.height = 200;
      if (m.drawing) window.BozoDraw.drawSpec(c, m.drawing);
      const tex = new THREE.CanvasTexture(c); tex.colorSpace = THREE.SRGBColorSpace;
      const fade = m.state === "dusty" ? 0.15 : m.state === "fading" ? 0.5 : 1;
      const pic = new THREE.Mesh(new THREE.PlaneGeometry(1.4, 1.17),
        new THREE.MeshBasicMaterial({ map: tex, transparent: fade < 1, opacity: fade }));
      pic.position.set(s.x, s.y, s.z); pic.rotation.y = s.face * Math.PI / 2;
      pic.userData = m; scene.add(pic); loader.push(pic);
    });
  } catch (e) { /* try again later */ }
}
loadRacks(); setInterval(loadRacks, 60000);

const researchPics = [], blanks = [];
let researchKey = null, lastSketch = "";
async function loadResearchRack() {
  try {
    const rows = await (await fetch("/api/research_rack?limit=" + researchSlots.length)).json();
    const key = rows.map((m) => m.id).join(",");
    if (key === researchKey) return;
    researchKey = key;
    researchPics.concat(blanks).forEach((m) => { scene.remove(m); m.material.map.dispose(); m.material.dispose(); }); researchPics.length = 0; blanks.length = 0;
    const blank = (i) => {      // an empty spot: a blank sheet pinned up, waiting for his next drawing
      const s = researchSlots[researchSlots.length - RR.cols * (Math.floor(i / RR.cols) + 1) + (i % RR.cols)];
      const c = document.createElement("canvas"); c.width = 120; c.height = 100;
      const g = c.getContext("2d"); g.fillStyle = "#f4ead6"; g.fillRect(0, 0, 120, 100);
      g.fillStyle = "#e0455a"; g.beginPath(); g.arc(60, 8, 4, 0, 7); g.fill();
      g.fillStyle = "#c9bca2"; g.font = "bold 40px sans-serif"; g.textAlign = "center"; g.fillText("?", 60, 66);
      const pic = new THREE.Mesh(new THREE.PlaneGeometry(0.8, 0.67), new THREE.MeshBasicMaterial({ map: new THREE.CanvasTexture(c) }));
      pic.position.set(s.x, s.y + 0.05, s.z); pic.rotation.z = ((i * 37) % 7 - 3) * 0.015;
      scene.add(pic); blanks.push(pic);
    };
    for (let i = rows.length; i < researchSlots.length; i++) blank(i);
    rows.slice(0, researchSlots.length).forEach((m, i) => {    // newest top left, like a pinboard
      const s = researchSlots[researchSlots.length - RR.cols * (Math.floor(i / RR.cols) + 1) + (i % RR.cols)];
      const c = document.createElement("canvas"); c.width = 240; c.height = 200;
      if (m.drawing) window.BozoDraw.drawSpec(c, m.drawing);
      const tex = new THREE.CanvasTexture(c); tex.colorSpace = THREE.SRGBColorSpace;
      const pic = new THREE.Mesh(new THREE.PlaneGeometry(1.05, 0.875), new THREE.MeshBasicMaterial({ map: tex }));
      pic.position.set(s.x, s.y, s.z + 0.01 * (i % 2)); pic.rotation.z = ((m.id * 37) % 7 - 3) * 0.012;   // pinned a bit crooked
      pic.userData = m; scene.add(pic); researchPics.push(pic);
    });
  } catch (e) { /* try again later */ }
}
loadResearchRack(); setInterval(loadResearchRack, 120000);
window.addEventListener("bozo-state", (e) => {     // he started or finished a drawing: look again
  const now = (e.detail && e.detail.sketching) || "";
  if (now !== lastSketch) { lastSketch = now; loadResearchRack(); }
});

// look at a picture to read what it is; click it (or press Enter) for the tour
const ray = new THREE.Raycaster(), label = document.getElementById("rack-label");
let lookedAt = null;
function showLabel() {
  ray.setFromCamera({ x: 0, y: 0 }, camera);
  const own = ray.intersectObjects(thingMeshes).filter((h) => h.object.userData.thing.visible)[0];
  const hit = ray.intersectObjects(loader.concat(researchPics))[0];
  const shop = ray.intersectObjects(kioskMeshes)[0];
  const life = ray.intersectObjects(lifeLooks).filter((h) => { let o = h.object; while (o) { if (!o.visible) return false; o = o.parent; } return true; })[0];
  if (life && life.distance < 10 && (!hit || life.distance < hit.distance) && (!own || life.distance < own.distance) && (!shop || life.distance < shop.distance)) {
    lookedAt = null;
    label.textContent = life.object.userData.look();
    label.hidden = !label.textContent;
  } else if (shop && shop.distance < 9 && (!hit || shop.distance < hit.distance) && (!own || shop.distance < own.distance)) {
    lookedAt = null;
    label.textContent = kioskText();
    label.hidden = false;
  } else if (own && own.distance < 6 && (!hit || own.distance < hit.distance)) {
    lookedAt = null;
    label.textContent = thingText(own.object);
    label.hidden = !label.textContent;
  } else if (hit && hit.distance < 6) {
    const m = hit.object.userData;
    lookedAt = hit.object;
    label.textContent = m.kind === "research" ? m.text + "  [" + m.badge + "]  drawn from his own reading  · click for the story"
      : m.text + "  [" + m.badge + "]  taught by " + m.by + "  · click for the story";
    label.hidden = false;
  } else { label.hidden = true; lookedAt = null; }
}
function openTour(obj) {
  if (!window.BozoTour) return;
  const group = researchPics.includes(obj) ? researchPics : loader;
  const list = group.map((o) => o.userData);
  window.BozoTour.open(list, group.indexOf(obj));
  Object.keys(keys).forEach((k) => (keys[k] = false));   // don't keep walking behind the card
}
function tourAt(ndc) {
  ray.setFromCamera(ndc, camera);
  const hit = ray.intersectObjects(loader.concat(researchPics))[0];
  if (hit && hit.distance < 12) openTour(hit.object);
}
addEventListener("keydown", (e) => {
  if (e.key === "Enter" && lookedAt && !(document.activeElement && /INPUT|TEXTAREA|BUTTON|CANVAS/.test(document.activeElement.tagName)) &&
      document.getElementById("tour").hidden) openTour(lookedAt);
});


// ---------------------------------------------------------------- Pip, his little scrap drone (robot/pet.py)
const pip = new THREE.Group(); scene.add(pip);
const pipBodyMat = mat("#9aa0a6", { metalness: 0.35, roughness: 0.55 });
mesh(new THREE.SphereGeometry(0.22, 14, 10), pipBodyMat, 0, 0, 0, pip);
mesh(new THREE.CylinderGeometry(0.16, 0.2, 0.08, 12), mat("#6d7377"), 0, -0.17, 0, pip);
const pipEyeMat = new THREE.MeshBasicMaterial({ color: "#7fe0ff" });
mesh(new THREE.SphereGeometry(0.07, 8, 8), pipEyeMat, 0, 0.03, 0.2, pip);
[-1, 1].forEach((sx) => mesh(new THREE.BoxGeometry(0.28, 0.03, 0.04), mat("#6d7377"), sx * 0.3, 0.09, 0, pip));
const pipRotors = [-1, 1].map((sx) => mesh(new THREE.BoxGeometry(0.4, 0.012, 0.05), mat("#2f3133"), sx * 0.44, 0.13, 0, pip));
pip.position.set(1.6, 2.6, -8);
const pipTarget = new THREE.Vector3(1.6, 2.6, -8);
const PIP_GREY = new THREE.Color("#9aa0a6"), PIP_DUSTY = new THREE.Color("#8a5a3a");
let pipSt = null;
function pipGoal(t) {
  const d = pipSt ? pipSt.doing : "follow";
  const bx = bozo.position.x, bz = bozo.position.z, by = bozo.position.y;
  if (d === "nap") return [SPOTS.sleep[0] + 1.1, 0.35, SPOTS.sleep[1] + 0.4];
  if (d === "sun") return [16, 1.95, -6];
  if (d === "scout") return [21 + Math.sin(t * 0.11) * 9, duneHeight(21, 15) + 1.6 + Math.sin(t * 1.3) * 0.3, 15 + Math.cos(t * 0.09) * 8];
  if (d === "play") return [bx + Math.cos(t * 2.2) * 1.7, by + 2.5 + Math.sin(t * 3.1) * 0.5, bz + Math.sin(t * 2.2) * 1.7];
  if (d === "close") return [bx + Math.cos(bozo.rotation.y) * 0.75, by + 2.45 + Math.sin(t * 2) * 0.06, bz - Math.sin(bozo.rotation.y) * 0.75];
  const a = bozo.rotation.y + 2.4;    // follow: hovering behind his shoulder
  return [bx + Math.sin(a) * 1.4, by + 2.7 + Math.sin(t * 1.7) * 0.15, bz + Math.cos(a) * 1.4];
}
function pipFrame(t, dt) {
  pipTarget.set(...pipGoal(t));
  // through the door, not the wall
  const inP = pip.position.z < W.z1 && pip.position.z > W.z0, inT = pipTarget.z < W.z1 && pipTarget.z > W.z0;
  const goal = inP !== inT && Math.abs(pip.position.x) > 3.5 ? new THREE.Vector3(0, 3, W.z1 + (inP ? -1.5 : 1.5)) : pipTarget;
  tmp.copy(goal).sub(pip.position);
  const dist = tmp.length();
  if (dist > 0.02) pip.position.addScaledVector(tmp.normalize(), Math.min(dist, (dist > 6 ? 5 : 2.6) * dt));
  const d = pipSt ? pipSt.doing : "follow";
  const flying = d !== "nap" && d !== "sun";
  pipRotors.forEach((r, i) => { r.rotation.y += flying ? dt * 40 * (i ? 1 : -1) : 0; });
  pip.rotation.y = Math.atan2(bozo.position.x - pip.position.x, bozo.position.z - pip.position.z);
  pip.rotation.z = flying ? Math.sin(t * 3) * 0.08 : 0;
  const n = (pipSt && pipSt.needs) || { charge: 80, dust: 0 };
  pipBodyMat.color.copy(PIP_GREY).lerp(PIP_DUSTY, Math.min(1, n.dust / 100));
  pipEyeMat.color.set(d === "nap" ? "#2a3a44" : n.charge < 25 ? (Math.sin(t * 6) > 0 ? "#e0455a" : "#401010") : "#7fe0ff");
}

// ---------------------------------------------------------------- what's on (robot/whatson.py): things to see
let onKey = "";
const meteors = [];
const meteorMat = new THREE.LineBasicMaterial({ color: "#fff6dc", transparent: true, fog: false });
function meteorFrame(t, dt) {
  if (onKey === "meteors" && Math.random() < dt * 1.4 && meteors.length < 6) {
    const g = new THREE.BufferGeometry().setFromPoints([new THREE.Vector3(0, 0, 0), new THREE.Vector3(-6, -2.5, 0)]);
    const l = new THREE.Line(g, meteorMat.clone());
    const ang = Math.random() * Math.PI * 2;
    l.position.set(you.x + Math.cos(ang) * 90, 55 + Math.random() * 30, you.z + Math.sin(ang) * 90);
    l.rotation.y = Math.random() * Math.PI * 2;
    l.userData = { life: 0 };
    scene.add(l); meteors.push(l);
  }
  for (let i = meteors.length - 1; i >= 0; i--) {
    const m = meteors[i];
    m.userData.life += dt;
    m.translateX(-dt * 60); m.position.y -= dt * 25;
    m.material.opacity = Math.max(0, 1 - m.userData.life / 0.9);
    if (m.userData.life > 0.9) { scene.remove(m); m.geometry.dispose(); meteors.splice(i, 1); }
  }
}
const devils = [0, 1, 2].map((i) => {
  const g = new THREE.Group();
  const cone = new THREE.Mesh(new THREE.ConeGeometry(1.2, 6, 14, 1, true),
    new THREE.MeshBasicMaterial({ color: "#c88a5a", transparent: true, opacity: 0.22, side: THREE.DoubleSide, depthWrite: false }));
  cone.rotation.x = Math.PI; cone.position.y = 3; g.add(cone);
  g.visible = false; scene.add(g); g.userData = { phase: i * 2.1 };
  return g;
});
const phobos = new THREE.Mesh(new THREE.SphereGeometry(1.1, 10, 8), new THREE.MeshBasicMaterial({ color: "#b5aca2", fog: false }));
phobos.visible = false; scene.add(phobos);
function onFrame(t, dt) {
  meteorFrame(t, dt);
  devils.forEach((g) => {
    g.visible = onKey === "devils";
    if (!g.visible) return;
    const ph = g.userData.phase + t * 0.05;
    const x = 22 + Math.sin(ph * 1.3) * 14, z = 18 + Math.cos(ph) * 12;
    g.position.set(x, duneHeight(x, z), z);
    g.rotation.y += dt * 6;
  });
  phobos.visible = onKey === "phobos";
  if (phobos.visible) {
    const k = (t % 120) / 120;            // west to east, much faster than the real one
    phobos.position.set(-140 + 280 * k, 40 + Math.sin(k * Math.PI) * 55, -60);
  }
}

// ---------------------------------------------------------------- more alive (added 2026-12-04): weather, greenhouse,
// the Fix-It Booth, his neighbour Nimbus and her weather station, frostbots, and his little habits.
const lifeLooks = [];        // meshes you can look at for a label: userData.look() gives the text
const lookable = (g, fn) => g.traverse((o) => { if (o.isMesh) { o.userData.look = fn; lifeLooks.push(o); } });
let wx = null, gardenSt = null, nbSt = null, quirkSt = null, partsSt = [], fixSt = null;

// weather: falling ice crystals, ice clouds, frost on the ground
const SNOW_N = 500, snowGeo = new THREE.BufferGeometry(), snowPos = new Float32Array(SNOW_N * 3);
for (let i = 0; i < SNOW_N; i++) { snowPos[i * 3] = (Math.random() - 0.5) * 60; snowPos[i * 3 + 1] = Math.random() * 25; snowPos[i * 3 + 2] = (Math.random() - 0.5) * 60; }
snowGeo.setAttribute("position", new THREE.BufferAttribute(snowPos, 3));
const snow = new THREE.Points(snowGeo, new THREE.PointsMaterial({ color: "#f4f8ff", size: 0.2, transparent: true, opacity: 0.85 }));
snow.visible = false; scene.add(snow);
// (the ice clouds themselves are the cloud dome near the sky, above)
const GROUND_RED = new THREE.Color("#b4592f"), FROST = new THREE.Color("#d9c9c2");
const SUNSET_SKY = new THREE.Color("#7f9cc6"), FOG_WHITE = new THREE.Color("#d8cfc8");

// his greenhouse: a working little life-support facility (web/greenhouse3d.js, from robot/greenhouse.py's state)
const ghFrame = mat("#8b8f94", { metalness: 0.4, roughness: 0.5 });
const gh = buildGreenhouse({ scene, mesh, mat, walls, lookable, lifeLooks, MODEL, LOW });
function showGarden() { gh.show(gardenSt); }

// twenty more things (added 2026-12-06): the workshop and what he builds, market day, mail, his beetle-bot,
// the far places he explores (web/world_more.js)
const more = buildMore({ scene, mesh, mat, walls, lookable, duneHeight });

// Sprocket's Fix-It Booth: an old automatic repair booth past his solar panel
const FIX = { x: 33, z: -1 };
const booth = new THREE.Group(); booth.position.set(FIX.x, duneHeight(FIX.x, FIX.z), FIX.z); scene.add(booth);
mesh(new THREE.BoxGeometry(2.6, 3.0, 2.6), mat("#5b6b7a"), 0, 1.5, 0, booth);
mesh(new THREE.BoxGeometry(2.8, 0.2, 2.8), mat("#3d4146"), 0, 3.1, 0, booth);
mesh(new THREE.BoxGeometry(0.06, 2.2, 1.6), mat("#22262a"), -1.31, 1.2, 0, booth);       // open door (facing his base)
const wrench = new THREE.Group(); wrench.position.set(0, 3.7, 0); booth.add(wrench);
mesh(new THREE.BoxGeometry(0.25, 1.2, 0.12), mat("#c7cbd0", { metalness: 0.6, roughness: 0.3 }), 0, 0, 0, wrench);
mesh(new THREE.TorusGeometry(0.28, 0.1, 6, 12, Math.PI * 1.5), mat("#c7cbd0", { metalness: 0.6, roughness: 0.3 }), 0, 0.7, 0, wrench);
const fixLight = mesh(new THREE.SphereGeometry(0.12, 8, 8), new THREE.MeshBasicMaterial({ color: "#3fdc6a" }), -1.35, 2.6, 0.9, booth);
const fixArm = new THREE.Group(); fixArm.position.set(-1.0, 2.2, 0); booth.add(fixArm);
mesh(new THREE.BoxGeometry(0.12, 0.12, 0.9), mat("#c27c2c"), 0, 0, -0.45, fixArm);
const fixSign = document.createElement("canvas"); fixSign.width = 512; fixSign.height = 96;
{ const c = fixSign.getContext("2d"); c.fillStyle = "#22262a"; c.fillRect(0, 0, 512, 96); c.fillStyle = "#f2c94c";
  c.font = "bold 40px sans-serif"; c.textAlign = "center"; c.fillText("SPROCKET'S FIX-IT", 256, 62); }
const fixSignMesh = mesh(new THREE.PlaneGeometry(2.5, 0.47), new THREE.MeshBasicMaterial({ map: new THREE.CanvasTexture(fixSign) }), -1.33, 2.75, 0, booth);
fixSignMesh.rotation.y = -Math.PI / 2;
walls.push([FIX.x - 1.4, FIX.x + 1.4, FIX.z - 1.4, FIX.z + 1.4]);
lookable(booth, () => "Sprocket's Fix-It Booth, an old automatic repair booth  · " + (fixSt ? (fixSt.open ? "open" : "closed") +
  ", " + fixSt.hours + "  · a service costs " + fixSt.price + " Bolt coins and fixes his worst part" : ""));

// his neighbour Nimbus and her weather station over the ridge
const STATION = { x: 40, z: 24 };
const station = new THREE.Group(); station.position.set(STATION.x, duneHeight(STATION.x, STATION.z), STATION.z); scene.add(station);
mesh(new THREE.BoxGeometry(3, 2.2, 2.4), mat("#d6cfc4"), 0, 1.1, 0, station);
mesh(new THREE.BoxGeometry(3.3, 0.15, 2.7), mat("#7a3b2a"), 0, 2.3, 0, station);
mesh(new THREE.CylinderGeometry(0.07, 0.07, 6, 6), ghFrame, 2.2, 3, 0, station);
const vane = new THREE.Group(); vane.position.set(2.2, 6.1, 0); station.add(vane);
[0, 1, 2].forEach((k) => { const arm = new THREE.Group(); arm.rotation.y = k * 2.094; vane.add(arm);
  mesh(new THREE.BoxGeometry(0.7, 0.04, 0.04), ghFrame, 0.35, 0, 0, arm);
  mesh(new THREE.SphereGeometry(0.12, 8, 6, 0, Math.PI), mat("#e0e0e0", { side: THREE.DoubleSide }), 0.7, 0, 0, arm); });
mesh(new THREE.BoxGeometry(0.6, 0.6, 0.6), mat("#f4f4f0"), -2.1, 0.9, 1.4, station);      // the white instrument box
mesh(new THREE.CylinderGeometry(0.05, 0.05, 0.9, 6), ghFrame, -2.1, 0.3, 1.4, station);
walls.push([STATION.x - 1.6, STATION.x + 1.6, STATION.z - 1.3, STATION.z + 1.3]);
lookable(station, () => "Nimbus's weather station, over the ridge" + (wx ? "  · her forecast for tomorrow: " + wx.tomorrow : ""));
const nimbus = new THREE.Group(); scene.add(nimbus); nimbus.visible = false;
const nbMat = mat("#d8dde2", { metalness: 0.3, roughness: 0.5 }), nbDark = mat("#3a4a5a");
mesh(new THREE.CylinderGeometry(0.32, 0.4, 0.3, 12), nbDark, 0, 0.15, 0, nimbus);                  // wheel base
mesh(new THREE.CylinderGeometry(0.26, 0.3, 1.9, 12), nbMat, 0, 1.25, 0, nimbus);                    // tall thin body
const nbHead = new THREE.Group(); nbHead.position.y = 2.4; nimbus.add(nbHead);
mesh(new THREE.BoxGeometry(0.55, 0.38, 0.45), nbMat, 0, 0, 0, nbHead);
mesh(new THREE.BoxGeometry(0.46, 0.12, 0.05), new THREE.MeshBasicMaterial({ color: "#7fd8ff" }), 0, 0.03, 0.24, nbHead);   // visor
const nbCups = new THREE.Group(); nbCups.position.y = 0.45; nbHead.add(nbCups);
mesh(new THREE.CylinderGeometry(0.02, 0.02, 0.3, 6), ghFrame, 0, -0.15, 0, nbCups);
[0, 1, 2].forEach((k) => { const arm = new THREE.Group(); arm.rotation.y = k * 2.094; nbCups.add(arm);
  mesh(new THREE.BoxGeometry(0.3, 0.02, 0.02), ghFrame, 0.15, 0, 0, arm);
  mesh(new THREE.SphereGeometry(0.06, 6, 5, 0, Math.PI), mat("#f2f2f2", { side: THREE.DoubleSide }), 0.3, 0, 0, arm); });
const nbArms = [-1, 1].map((sx) => { const a = new THREE.Group(); a.position.set(sx * 0.32, 1.9, 0); nimbus.add(a);
  mesh(new THREE.BoxGeometry(0.08, 0.8, 0.08), nbMat, 0, -0.4, 0, a); return a; });
nimbus.position.set(STATION.x - 2, 0, STATION.z - 2);
const nbTarget = new THREE.Vector3();
lookable(nimbus, () => nbSt ? nbSt.name + ", his neighbour from the weather station  · " + nbSt.friendship + "  · she's " + nbSt.mood + " today" : "");

// a frostbot by the door, on frosty mornings
const frostbot = new THREE.Group(); frostbot.position.set(5.8, 0, -10.5); scene.add(frostbot); frostbot.visible = false;
const frostMat = mat("#eef2f5", { roughness: 0.95 });
mesh(new THREE.SphereGeometry(0.45, 12, 10), frostMat, 0, 0.42, 0, frostbot);
mesh(new THREE.SphereGeometry(0.3, 12, 10), frostMat, 0, 1.05, 0, frostbot);
mesh(new THREE.ConeGeometry(0.05, 0.2, 6), rockMat, 0, 1.05, 0.33, frostbot).rotation.x = Math.PI / 2;
mesh(new THREE.BoxGeometry(0.28, 0.1, 0.06), mat("#c0392b"), 0, 0.78, 0.38, frostbot);               // a bolt for a bow tie
lookable(frostbot, () => "a frostbot he built this morning out of frost and dust. it will be gone by noon.");

// his little habits: humming shows as notes
const noteCanvas = document.createElement("canvas"); noteCanvas.width = 64; noteCanvas.height = 64;
{ const c = noteCanvas.getContext("2d"); c.fillStyle = "#fff6dc"; c.font = "bold 48px serif"; c.textAlign = "center"; c.fillText("♪", 32, 48); }
const noteTex = new THREE.CanvasTexture(noteCanvas);
const notes = [0, 1, 2].map(() => { const sp = new THREE.Sprite(new THREE.SpriteMaterial({ map: noteTex, transparent: true, depthWrite: false }));
  sp.scale.setScalar(0.35); sp.visible = false; scene.add(sp); return sp; });

addEventListener("bozo-state", (e) => {
  const d = e.detail || {};
  wx = d.weather || null; gardenSt = d.garden || null; nbSt = d.neighbour || null; quirkSt = d.quirk || null;
  partsSt = (d.body && d.body.by_part) || []; fixSt = d.fixit || null;
  showGarden();
  more.show(d);
  frostbot.visible = !!(wx && wx.frostbot);
});

function partLevel(k) { const p = partsSt.find((x) => x.key === k); return p ? p.level : 0; }
function lifeFrame(t, dt, a, moving) {
  const now = (wx && wx.now) || {};
  // weather
  snow.visible = !!now.flurry;
  if (snow.visible) {
    snow.position.set(you.x, 0, you.z);
    for (let i = 0; i < SNOW_N; i++) {
      let y = snowPos[i * 3 + 1] - dt * (1.2 + (i % 5) * 0.15);
      if (y < 0) y += 25;
      snowPos[i * 3 + 1] = y; snowPos[i * 3] += Math.sin(t + i) * dt * 0.2;
    }
    snowGeo.attributes.position.needsUpdate = true;
  }
  ground.material.color.lerp(now.frost ? FROST : GROUND_RED, Math.min(1, dt * 0.5));
  // the greenhouse: its machines, doors, lights and his can
  gh.frame(t, dt, { a, moving, you, bozo: bozo.position });
  // the booth: light, arm working on him
  fixLight.material.color.set(fixSt && fixSt.open ? "#3fdc6a" : "#e0455a");
  fixArm.rotation.y = a === "repair_shop" && !moving ? Math.sin(t * 3) * 0.6 : 0;
  wrench.rotation.y = t * 0.4;
  vane.rotation.y += dt * (now.sky === "windy" ? 9 : 3);
  // Nimbus
  nimbus.visible = !!nbSt;
  if (nbSt) {
    if (nbSt.over) nbTarget.set(bozo.position.x + 2.2, 0, bozo.position.z + 1.6);
    else if (nbSt.host) nbTarget.set(STATION.x - 2.6, 0, STATION.z - 0.5);
    else if (/ridge/.test(nbSt.doing)) nbTarget.set(STATION.x - 8 + Math.sin(t * 0.05) * 6, 0, STATION.z + 6);
    else nbTarget.set(STATION.x - 0.5, 0, STATION.z - 2.2);
    tmp.copy(nbTarget).sub(nimbus.position); tmp.y = 0;
    const dd = tmp.length(), walking = dd > 0.3;
    if (walking) {
      // through the door, not the warehouse wall
      const inN = nimbus.position.z < W.z1 && nimbus.position.z > W.z0 && Math.abs(nimbus.position.x) < W.x1;
      const inT = nbTarget.z < W.z1 && nbTarget.z > W.z0 && Math.abs(nbTarget.x) < W.x1;
      if (inN !== inT && Math.abs(nimbus.position.x) > 3.5) tmp.set(0 - nimbus.position.x, 0, W.z1 + (inN ? -1.5 : 1.5) - nimbus.position.z);
      tmp.normalize(); nimbus.position.addScaledVector(tmp, Math.min(dd, (dd > 20 ? 6 : 2.4) * dt));
      nimbus.rotation.y = Math.atan2(tmp.x, tmp.z);
    } else {
      const tx = bozo.position.x - nimbus.position.x, tz = bozo.position.z - nimbus.position.z;
      let dr = Math.atan2(tx, tz) - nimbus.rotation.y; dr = Math.atan2(Math.sin(dr), Math.cos(dr));
      if (nbSt.over || nbSt.host) nimbus.rotation.y += dr * Math.min(1, dt * 2);
    }
    const inside = nimbus.position.z < W.z1 && nimbus.position.z > W.z0 && Math.abs(nimbus.position.x) < W.x1;
    nimbus.position.y = inside ? 0.1 : duneHeight(nimbus.position.x, nimbus.position.z);
    nbCups.rotation.y += dt * 8;
    nbArms[1].rotation.x = (nbSt.over || nbSt.host) && !walking ? -0.8 + Math.sin(t * 2.5) * 0.25 : walking ? Math.sin(t * 6) * 0.3 : 0;
    nbArms[0].rotation.x = walking ? -Math.sin(t * 6) * 0.3 : 0;
    nbHead.rotation.z = nbSt.sore ? 0.12 : 0;
  }
  // worn parts show: a tilted neck, a dim eye, juddering treads
  head.rotation.z = partLevel("neck") * 0.05;
  if (partLevel("eye") >= 2) eyes.forEach((e, i) => { if (i === 0) e.visible = e.visible && Math.sin(t * 0.7) > -0.8; });
  if (moving && partLevel("treads") >= 2) body.position.y += Math.abs(Math.sin(t * 23)) * 0.03;
  // little habits
  const q = (quirkSt && quirkSt.pose) || "";
  if (!moving && q) {
    if (q === "bowtie") arms[0].rotation.x = -1.7 + Math.sin(t * 9) * 0.12;
    else if (q === "antenna") arms[1].rotation.x = -2.7 + Math.sin(t * 10) * 0.15;
    else if (q === "rivets") { head.rotation.x = 0.45; arms[0].rotation.x = -0.9; }
    else if (q === "lens") arms[1].rotation.x = -2.3 + Math.sin(t * 12) * 0.2;
    else if (q === "plants") head.rotation.x = 0.35 + Math.sin(t * 1.5) * 0.1;
    else if (q === "wave") arms[0].rotation.z = -2.4 + Math.sin(t * 5) * 0.4;
  }
  notes.forEach((n, i) => {
    n.visible = q === "hum" && a !== "sleep";
    if (!n.visible) return;
    const k = (t * 0.5 + i / 3) % 1;
    n.position.set(bozo.position.x + Math.sin(t * 1.3 + i * 2) * 0.4, bozo.position.y + 2.7 + k * 1.3, bozo.position.z);
    n.material.opacity = 1 - k;
  });
}

// ---------------------------------------------------------------- minimap: you, Bozo and Pip from above
const mini = document.getElementById("minimap"), mctx = mini.getContext("2d");
const MAP = { cx: 2, cz: -16, span: 84 };
function mxy(x, z) {
  const k = mini.width / MAP.span;
  return [Math.max(4, Math.min(mini.width - 4, (x - MAP.cx) * k + mini.width / 2)),
          Math.max(4, Math.min(mini.height - 4, (z - MAP.cz) * k + mini.height / 2))];
}
function drawMini() {
  const w = mini.width, h = mini.height, k = w / MAP.span;
  mctx.clearRect(0, 0, w, h);
  mctx.fillStyle = "rgba(180, 89, 47, 0.55)"; mctx.fillRect(0, 0, w, h);
  const [x0, z0] = mxy(W.x0, W.z0), [x1, z1] = mxy(W.x1, W.z1);
  mctx.fillStyle = "rgba(138, 143, 147, 0.9)"; mctx.fillRect(x0, z0, x1 - x0, z1 - z0);
  mctx.fillStyle = "rgba(180, 89, 47, 0.9)"; const [dx0] = mxy(-W.doorHalf, 0), [dx1] = mxy(W.doorHalf, 0);
  mctx.fillRect(dx0, z1 - 2, dx1 - dx0, 3);
  const spot = (x, z, color, r) => { const [a, b] = mxy(x, z); mctx.fillStyle = color; mctx.beginPath(); mctx.arc(a, b, r, 0, 7); mctx.fill(); };
  spot(16, -6, "#22345a", 4); spot(SPOTS.tinker[0], SPOTS.tinker[1], "#6d5a48", 3); spot(SPOTS.watch_sky[0], SPOTS.watch_sky[1], "#f2c94c", 3);
  spot(-17, -8, "#ff4a5a", 2.5);
  { const [a, b] = mxy(KIOSK.x, KIOSK.z); mctx.fillStyle = "#1f7a78"; mctx.fillRect(a - 4, b - 5, 9, 10);
    mctx.fillStyle = "#f2c94c"; mctx.fillRect(a - 1, b - 3, 3, 6); }
  { const [a, b] = mxy(GH.x - 9, GH.z - 4.5), [c, d] = mxy(GH.x + 12, GH.z + 4.5); mctx.fillStyle = "rgba(95, 174, 85, 0.85)"; mctx.fillRect(a, b, c - a, d - b); }
  { const [a, b] = mxy(FIX.x, FIX.z); mctx.fillStyle = "#5b6b7a"; mctx.fillRect(a - 3, b - 3, 7, 7); }
  { const [a, b] = mxy(STATION.x, STATION.z); mctx.fillStyle = "#d6cfc4"; mctx.fillRect(a - 4, b - 3, 8, 6); }
  more.mini(mxy, mctx);
  if (nimbus.visible) spot(nimbus.position.x, nimbus.position.z, "#7fd8ff", 3);
  spot(pip.position.x, pip.position.z, "#7fe0ff", 2.5);
  const [bx, bz] = mxy(bozo.position.x, bozo.position.z);
  mctx.fillStyle = "#fff"; mctx.beginPath(); mctx.arc(bx, bz, 5, 0, 7); mctx.fill();
  mctx.fillStyle = "#c05a32"; mctx.beginPath(); mctx.arc(bx, bz, 3.6, 0, 7); mctx.fill();
  const [yx, yz] = mxy(you.x, you.z), fx = -Math.sin(you.yaw), fz = -Math.cos(you.yaw);
  mctx.fillStyle = "#ffffff"; mctx.strokeStyle = "rgba(0,0,0,0.5)"; mctx.lineWidth = 1;
  mctx.beginPath(); mctx.moveTo(yx + fx * 7, yz + fz * 7);
  mctx.lineTo(yx - fz * 4 - fx * 4, yz + fx * 4 - fz * 4); mctx.lineTo(yx + fz * 4 - fx * 4, yz - fx * 4 - fz * 4);
  mctx.closePath(); mctx.fill(); mctx.stroke();
  void k;
}
mini.addEventListener("click", () => document.getElementById("find-bozo").click());
mini.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); document.getElementById("find-bozo").click(); } });
let miniTick = 0;
// ---------------------------------------------------------------- loop
function resize() {
  const w = box.clientWidth, h = box.clientHeight;
  renderer.setSize(w, h, false); camera.aspect = w / h; camera.updateProjectionMatrix();
}
addEventListener("resize", resize); resize();
new ResizeObserver(resize).observe(box);

// ---------------------------------------------------------------- adjustable view size
// The viewer picks how tall the 3D view is (buttons or drag the bottom edge);
// the choice is remembered in this browser only.
const SIZE_KEY = "bozo_view_height";
function setHeight(px, save) {
  const max = Math.round(window.innerHeight * 0.95), min = 220;
  px = Math.max(min, Math.min(max, Math.round(px)));
  box.style.height = px + "px"; box.style.aspectRatio = "auto";
  if (save) { try { localStorage.setItem(SIZE_KEY, String(px)); } catch (e) { /* private mode */ } }
}
try { const saved = Number(localStorage.getItem(SIZE_KEY)); if (saved) setHeight(saved, false); } catch (e) { /* ignore */ }
document.getElementById("view-bigger").addEventListener("click", () => setHeight(box.clientHeight * 1.2, true));
document.getElementById("view-smaller").addEventListener("click", () => setHeight(box.clientHeight / 1.2, true));
document.getElementById("view-full").addEventListener("click", () => {
  if (document.fullscreenElement) document.exitFullscreen();
  else if (box.requestFullscreen) box.requestFullscreen().catch(() => setHeight(window.innerHeight * 0.95, true));
  else setHeight(window.innerHeight * 0.95, true);
});
document.addEventListener("fullscreenchange", () => {
  document.getElementById("view-full").textContent = document.fullscreenElement ? "exit full screen" : "full screen";
});
const grip = document.getElementById("view-grip");
let drag = null;
grip.addEventListener("pointerdown", (e) => { drag = { y: e.clientY, h: box.clientHeight }; grip.setPointerCapture(e.pointerId); e.preventDefault(); e.stopPropagation(); });
grip.addEventListener("pointermove", (e) => { if (drag) setHeight(drag.h + e.clientY - drag.y, false); });
grip.addEventListener("pointerup", () => { if (drag) setHeight(box.clientHeight, true); drag = null; });

const clock = new THREE.Clock();
let envTick = 0, envInside = null;
const tmp = new THREE.Vector3();
function frame() {
  const dt = Math.min(0.05, clock.getDelta()), t = clock.elapsedTime;
  // you
  let f = 0, s = 0;
  if (keys.w || keys.arrowup) f += 1; if (keys.s || keys.arrowdown) f -= 1;
  if (keys.a) s -= 1; if (keys.d) s += 1;
  if (keys.arrowleft || keys.q) you.yaw += dt * 1.8; if (keys.arrowright || keys.e) you.yaw -= dt * 1.8;
  f -= joy.y; s += joy.x;
  const speed = (keys.shift ? 9 : 5) * dt;
  const nx = you.x + (-Math.sin(you.yaw) * f + Math.cos(you.yaw) * s) * speed;
  const nz = you.z + (-Math.cos(you.yaw) * f - Math.sin(you.yaw) * s) * speed;
  const ox = you.x, oz = you.z;
  if (!blocked(nx, you.z)) you.x = nx;
  if (!blocked(you.x, nz)) you.z = nz;
  // head bob: only while actually moving; faster and bigger when running
  const moved = Math.hypot(you.x - ox, you.z - oz);
  const running = !!keys.shift;
  const reduce = window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (moved > 0.0005 && !reduce) {
    bob.phase += moved * (running ? 2.6 : 2.2);
    bob.amp += ((running ? 0.085 : 0.04) - bob.amp) * Math.min(1, dt * 8);
  } else {
    bob.amp += (0 - bob.amp) * Math.min(1, dt * 6);   // settle smoothly when you stop
  }
  const inside = you.x > W.x0 && you.x < W.x1 && you.z > W.z0 && you.z < W.z1;
  const gy = inside ? 0.1 : duneHeight(you.x, you.z);
  const bobY = Math.abs(Math.sin(bob.phase)) * bob.amp * 1.6 - bob.amp * 0.8;
  const bobX = Math.cos(bob.phase) * bob.amp * 0.5;
  camera.position.set(you.x + Math.cos(you.yaw) * bobX, gy + 1.65 + bobY, you.z - Math.sin(you.yaw) * bobX);
  camera.rotation.set(you.pitch, you.yaw, Math.cos(bob.phase) * bob.amp * 0.12, "YXZ");

  // working on a lesson: first read it at the terminal, then carry it to the racks
  const working = !!(st && st.work && st.work.working);
  if (working) {
    const atTerminal = t - workT0 < 18;
    target.set(...(atTerminal ? [SPOTS.research[0], 0, SPOTS.research[1]] : [SPOTS.sort_racks[0], 0, SPOTS.sort_racks[1]]));
    paper.visible = !atTerminal;
  } else paper.visible = false;
  if (st && st.work && st.work.count && Math.floor(t * 2) !== lastBlink) { lastBlink = Math.floor(t * 2); drawScreen(st.work, lastBlink % 2 === 0); }

  // in the greenhouse he goes where his current job is (a machine, the beds, the console, outside)
  if (st && st.action === "garden" && !working) target.copy(gh.spot().pos);
  // Bozo rolls toward his spot, slowly (he is old)
  tmp.copy(target).sub(bozo.position); tmp.y = 0;
  const dist = tmp.length();
  const moving = dist > 0.3 && glitch !== "freeze" && !(t < talk.until);   // he stops to talk to you
  if (moving) {
    // go through the door, not the wall
    let goal = gh.route(bozo.position, target);      // round the greenhouse and through its airlock
    const insideB = bozo.position.z < W.z1 && bozo.position.z > W.z0;
    const targetInside = goal.z < W.z1 && goal.z > W.z0;
    if (insideB !== targetInside && Math.abs(bozo.position.x) > 3.5) goal = new THREE.Vector3(0, 0, W.z1 + (insideB ? -1.5 : 1.5));
    tmp.copy(goal).sub(bozo.position); tmp.y = 0;
    const step = Math.min(tmp.length(), 2.2 * dt);
    tmp.normalize();
    bozo.position.addScaledVector(tmp, step);
    const want = Math.atan2(tmp.x, tmp.z);
    let dr = want - bozo.rotation.y; dr = Math.atan2(Math.sin(dr), Math.cos(dr));
    bozo.rotation.y += dr * Math.min(1, dt * 4);
  }
  const bInside = bozo.position.z < W.z1 && bozo.position.z > W.z0 && Math.abs(bozo.position.x) < W.x1;
  bozo.position.y = bInside ? 0.1 : duneHeight(bozo.position.x, bozo.position.z);
  const a = st ? st.action : "";
  body.position.y = moving ? Math.abs(Math.sin(t * 8)) * 0.05 : 0;
  body.rotation.z = wornLean + (glitch === "stutter" ? Math.sin(t * 40) * 0.04 : 0);
  head.rotation.x = a === "sleep" ? 0.35 : a === "watch_sky" && !moving ? -0.5 : a === "research" || a === "sort_racks" || a === "browse" ? 0.15 : 0;
  head.rotation.y = glitch === "spin" ? t * 6 : a === "ponder" && !moving ? Math.sin(t * 0.7) * 0.4 : 0;
  eyes.forEach((e) => (e.visible = glitch === "eyes" || glitch === "static" ? Math.sin(t * 25) > 0 : true));
  arms[1].rotation.x = !moving && (a === "draw" || a === "tinker") ? -1.1 + Math.sin(t * 6) * 0.3 :
    !moving && a === "sort_racks" ? -1.4 + Math.sin(t * 2) * 0.2 : 0;
  arms[0].rotation.z = st && st.mood === "lonely" && !moving ? -2.4 + Math.sin(t * 5) * 0.3 : 0;
  // face the work when he is there
  if (!moving) {
    const faceTo = { draw: Math.PI, research: Math.PI, browse: Math.PI, tinker: Math.PI, sort_racks: Math.PI, recharge: Math.PI * 0.75, watch_sky: Math.PI * 1.2, cafe: Math.PI / 2,
      garden: gh.spot().face, repair_shop: Math.PI / 2, visit: Math.PI * 0.25 }[a];
    if (faceTo != null) { let dr = faceTo - bozo.rotation.y; dr = Math.atan2(Math.sin(dr), Math.cos(dr)); bozo.rotation.y += dr * Math.min(1, dt * 2); }
  }
  if (!moving && admireKey) {   // a new gift: he turns to look at it
    things[admireKey].getWorldPosition(tmp);
    let dr = Math.atan2(tmp.x - bozo.position.x, tmp.z - bozo.position.z) - bozo.rotation.y; dr = Math.atan2(Math.sin(dr), Math.cos(dr));
    bozo.rotation.y += dr * Math.min(1, dt * 2);
    head.rotation.x = -0.1; arms[0].rotation.z = -0.6 + Math.sin(t * 3) * 0.15;
  }
  arms[0].rotation.x = 0; arms[1].rotation.z = 0;             // (habits and talk poses may set these)
  if (a === "garden" && !moving) gh.pose(t, arms, head);      // fixing, reading gauges, brushing, hauling ice...
  const talkingNow = t < talk.until;
  if (things.lamp.visible) {    // his lamp: on at night while he works on the racks
    const on = !!(st && st.night && (a === "sort_racks" || working));
    lampLight.intensity += ((on ? 22 : 0) - lampLight.intensity) * Math.min(1, dt * 3);
    lampShade.material.emissiveIntensity = on ? 0.9 : 0; lampBulb.material.color.set(on ? "#fff2c8" : "#7a6a4a");
  }
  radioLight.visible = things.radio.visible && a === "tinker" && Math.sin(t * 4) > -0.3;
  const covered = things.panel_cover.visible && storm > 0;
  coverSheet.visible = covered; coverRoll.visible = things.panel_cover.visible && !covered;
  if (things.battery.visible && st) { const b2 = (st.needs.battery || 0) / 100; batGauge.scale.x = Math.max(0.05, b2); batGauge.position.x = -0.4 * (1 - b2); }
  screen.material.emissiveIntensity = a === "research" || (working && t - workT0 < 18) ? 0.6 + Math.sin(t * 10) * 0.3 : 0.45;
  pcScreen.material.emissiveIntensity = a === "browse" ? 0.35 : 0.15;
  deskLamp.material.emissiveIntensity = a === "browse" && st && st.night ? 1.2 : 0;
  if (a === "browse" && !moving) arms[1].rotation.x = -0.9 + Math.sin(t * 14) * 0.08;   // typing and clicking
  // Tim Bolts: lit while open, his cup steams on the counter while he's there
  const cf = (st && st.cafe) || {}, atCafe = a === "cafe" && !moving;
  openMat.color.set(cf.open ? "#3fdc6a" : "#e0455a");
  kioskWindowMat.emissiveIntensity = cf.open ? (st && st.night ? 0.7 : 0.25) : 0.03;
  kioskLight.intensity += ((cf.open && st && st.night ? 14 : 0) - kioskLight.intensity) * Math.min(1, dt * 3);
  kioskCup.visible = atCafe; kioskBits.visible = atCafe && (cf.order || []).length > 1;
  steam.forEach((p, i) => { const k = (t * 0.6 + i / 3) % 1; p.position.y = 0.35 + k * 0.6; p.position.x = Math.sin(t * 2 + i) * 0.05; p.material.opacity = 0.5 * (1 - k); });
  serveArm.rotation.x = atCafe ? Math.sin(t * 2) * 0.5 : 0;
  if (atCafe) arms[1].rotation.x = -0.7 + Math.sin(t * 1.5) * 0.15;     // sipping
  dock.material.emissiveIntensity = a === "sleep" ? 0.8 + Math.sin(t * 2) * 0.3 : 0.3;
  beacon.visible = Math.sin(t * 3) > 0;

  // day and night
  const night = st && st.night;
  const dusk = !night && (onKey === "meteors" || onKey === "phobos");   // an evening event: the sky darkens
  const target_sky = (night ? NIGHT_SKY : DAY_SKY).clone().lerp(NIGHT_SKY, dusk ? 0.65 : 0).lerp(DUST, night ? storm * 0.3 : storm * 0.8);
  const wnow = (wx && wx.now) || {};
  if (wnow.sunset && !storm) target_sky.lerp(SUNSET_SKY, 0.6);           // Mars sunsets are blue
  if (wnow.fog) target_sky.lerp(FOG_WHITE, 0.55);
  else if (wnow.sky === "clouds" && !night) target_sky.lerp(FOG_WHITE, 0.2);
  scene.background.lerp(target_sky, dt); scene.fog.color.copy(scene.background);
  const fogFar = Math.min(160 - storm * 130, wnow.fog ? 32 : wnow.flurry ? 70 : wnow.sky === "hazy" ? 120 : 160);
  scene.fog.far += (fogFar - scene.fog.far) * dt; scene.fog.near = Math.min(40, scene.fog.far * 0.25);
  const k = night ? 0 : 1;
  sun.intensity += ((GFX === "flat" ? 1.4 : 2.6) * k * (1 - storm * 0.75) + 0.05 - sun.intensity) * dt;
  hemi.intensity += ((night ? 0.25 : GFX === "flat" ? 0.9 : 0.35) - hemi.intensity) * dt;
  if (GFX !== "flat") hemi.color.lerp(night ? HEMI_NIGHT : HEMI_DAY, dt);   // moonless Mars nights are cold and blue
  // sky dome, image lighting, and the sun's shadow box centred on you (snapped, so edges don't shimmer)
  updateSky(scene.background, night, !night && !dusk && storm < 0.6);
  updateClouds(dt, wnow, night, dusk, scene.background);
  if ((envTick++ % 45) === 0 || inside !== envInside) { envInside = inside; updateEnv(inside); }
  if ((envTick % 120) === 1) dress(scene);
  const sx = Math.round(you.x / 2) * 2, sz = Math.round(you.z / 2) * 2;
  sun.target.position.set(sx, 0, sz); sun.position.set(sx + SUN_DIR.x * 100, SUN_DIR.y * 100, sz + SUN_DIR.z * 100);
  stars.material.opacity = 1 - k; stars.material.transparent = true; stars.visible = !!night;
  earth.visible = !!(night || dusk) && storm < 0.6; sunDisc.visible = !night && !dusk && storm < 0.6; stars.visible = !!(night || dusk) && storm < 0.6;
  if (dusk) stars.material.opacity = 0.8;

  // thought bubble above his head
  tmp.set(bozo.position.x, bozo.position.y + 3.1, bozo.position.z).project(camera);
  const behind = tmp.z > 1;
  const camDist = camera.position.distanceTo(bozo.position);
  if (!behind && Math.abs(tmp.x) < 1.1 && Math.abs(tmp.y) < 1.1 && (camDist < 45 || (talkingNow && camDist < 90))) {
    bubble.hidden = false;
    bubble.style.left = ((tmp.x + 1) / 2) * box.clientWidth + "px";
    bubble.style.top = ((1 - tmp.y) / 2) * box.clientHeight + "px";
    bubble.style.opacity = talkingNow ? "1" : String(Math.max(0.35, 1 - camDist / 50));
  } else bubble.hidden = true;

  pipFrame(t, dt);
  onFrame(t, dt);
  lifeFrame(t, dt, a, moving);
  more.frame(t, dt, a, moving, bozo);
  talkFrame(t, dt, a, moving);       // after his habits, so he looks at you while you talk
  if (onKey === "bulbs" && a === "tinker" && !moving) bulb.material.color.set(["#f2c94c", "#e0455a", "#6fa8ff", "#7fe08a"][Math.floor(t * 3) % 4]);
  if ((miniTick++ % 4) === 0) drawMini();
  showLabel();
  renderer.render(scene, camera);
  requestAnimationFrame(frame);
}
dress(scene);
requestAnimationFrame(frame);
