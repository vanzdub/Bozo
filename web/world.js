// Bozo's walkable 3D world (three.js, vendored in web/vendor).
// You walk around his Mars base in first person and watch him go about
// whatever he is really doing (from /api/state). Inside the warehouse the
// racks hold his drawings (from /api/racks, drawn by draw.js).
// Original design: a rusty Mars outpost, not modelled on any other game.
import * as THREE from "/vendor/three.module.min.js";
import { GLTFLoader } from "/vendor/GLTFLoader.js";

const box = document.getElementById("world");
const renderer = new THREE.WebGLRenderer({ antialias: true });
renderer.setPixelRatio(Math.min(2, window.devicePixelRatio || 1));
renderer.shadowMap.enabled = true;
box.appendChild(renderer.domElement);

const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(70, 1, 0.1, 400);
const DAY_SKY = new THREE.Color("#e2a98a"), NIGHT_SKY = new THREE.Color("#16132b");
scene.background = DAY_SKY.clone();
scene.fog = new THREE.Fog(DAY_SKY.clone(), 40, 160);

const hemi = new THREE.HemisphereLight("#ffe2c8", "#7a3a22", 0.9);
scene.add(hemi);
const sun = new THREE.DirectionalLight("#fff1dc", 1.4);
sun.position.set(40, 60, 20);
sun.castShadow = true;
sun.shadow.mapSize.set(1024, 1024);
Object.assign(sun.shadow.camera, { left: -50, right: 50, top: 50, bottom: -50 });
scene.add(sun);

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
const ground = mesh(groundGeo, mat("#b4592f"), 0, 0, 0);
ground.castShadow = false;

// rocks
const rockMat = mat("#7d3c22");
for (let i = 0; i < 70; i++) {
  const a = i * 2.39, r = 14 + ((i * 37) % 80);
  const x = Math.cos(a) * r, z = Math.sin(a) * r;
  if (Math.abs(x) < 24 && z < 0 && z > -54) continue;
  const s = 0.3 + ((i * 13) % 10) / 8;
  const rock = mesh(new THREE.DodecahedronGeometry(s, 0), rockMat, x, duneHeight(x, z) + s * 0.4, z);
  rock.rotation.set(i, i * 2, 0);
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

// ---------------------------------------------------------------- the warehouse (his mind)
// A big steel shed: 40 wide (x), 11 tall, 36 deep (z from -50 to -14), roll-up door in front.
const W = { x0: -20, x1: 20, z0: -50, z1: -14, h: 11, doorHalf: 4.5, doorH: 7 };
const wallMat = mat("#8a8f93"), ribMat = mat("#6d7377"), roofMat = mat("#4c5054"), floorMat = mat("#7b7d7c");
const steelMat = mat("#c27c2c"), beamMat = mat("#3d4146");
const walls = [];   // for collisions: [xmin, xmax, zmin, zmax]
function wall(x0, x1, z0, z1, h = W.h, y = 0) {
  const w = x1 - x0, d = z1 - z0;
  mesh(new THREE.BoxGeometry(w, h, d), wallMat, (x0 + x1) / 2, y + h / 2, (z0 + z1) / 2);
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
mesh(new THREE.BoxGeometry(W.x1 - W.x0 + 1, 0.4, W.z1 - W.z0 + 1), roofMat, 0, W.h + 0.2, (W.z0 + W.z1) / 2);
for (let z = W.z0 + 3; z < W.z1; z += 6) {
  mesh(new THREE.BoxGeometry(W.x1 - W.x0, 0.6, 0.3), beamMat, 0, W.h - 0.4, z);
  [W.x0 + 0.8, W.x1 - 0.8].forEach((x) => mesh(new THREE.BoxGeometry(0.4, W.h, 0.4), beamMat, x, W.h / 2, z));
}
// skylights
for (let z = W.z0 + 6; z < W.z1 - 2; z += 6)
  mesh(new THREE.PlaneGeometry(3, 2.2), new THREE.MeshBasicMaterial({ color: "#e8c9a8" }), 0, W.h - 0.01, z).rotation.x = Math.PI / 2;
// concrete floor with painted aisle lines
const floor = mesh(new THREE.BoxGeometry(W.x1 - W.x0, 0.1, W.z1 - W.z0), floorMat, 0, 0.05, (W.z0 + W.z1) / 2);
floor.castShadow = false;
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
  bulb: ["#f6f0c8", 1], flag: ["#e85b4a", 3], pebble: ["#8a8079", 1] };
const hoardItems = [];
function hoardShape(kind) {
  const [color, shape] = HOARD_LOOK[kind] || ["#aaa", 0];
  const g = [new THREE.BoxGeometry(0.22, 0.16, 0.16), new THREE.SphereGeometry(0.12, 10, 8),
    new THREE.CylinderGeometry(0.12, 0.12, 0.05, 12), new THREE.CylinderGeometry(0.04, 0.04, 0.3, 6)][shape];
  return new THREE.Mesh(g, mat(color));
}
function showHoard(kinds) {
  kinds = (kinds || []).slice(-20);
  const key = kinds.join(",");
  if (shelf.userData.key === key) return;
  shelf.userData.key = key;
  hoardItems.forEach((m) => shelf.remove(m)); hoardItems.length = 0;
  kinds.forEach((k, i) => {
    const m = hoardShape(k);
    const row = Math.floor(i / 7), col = i % 7;
    m.position.set(-1.2 + col * 0.4, 0.62 + row * 0.7, 0);
    shelf.add(m); hoardItems.push(m);
  });
}

// ---------------------------------------------------------------- Bozo
const bozo = new THREE.Group(); scene.add(bozo);
const body = new THREE.Group(); bozo.add(body);
const tan = mat("#c9b79c"), dark = mat("#3a3a3a"), rust = mat("#9a5a32");
mesh(new THREE.BoxGeometry(1.5, 0.45, 1.7), dark, 0, 0.25, 0, body);                 // treads
mesh(new THREE.BoxGeometry(1.2, 1.1, 1.0), tan, 0, 1.0, 0, body);                     // torso
mesh(new THREE.BoxGeometry(1.24, 0.12, 1.04), rust, 0, 1.5, 0, body);
let chest = mesh(new THREE.PlaneGeometry(0.6, 0.22), new THREE.MeshBasicMaterial({ color: "#7fe08a" }), 0, 1.15, 0.51, body);
const head = new THREE.Group(); head.position.y = 1.95; body.add(head);
mesh(new THREE.BoxGeometry(1.0, 0.7, 0.8), mat("#d8c7ab"), 0, 0, 0, head);
const eyeMat = new THREE.MeshBasicMaterial({ color: "#2b9fd6" });
const eyes = [-0.22, 0.22].map((x) => mesh(new THREE.SphereGeometry(0.11, 10, 10), eyeMat, x, 0.05, 0.4, head));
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
  new GLTFLoader().load("/models/" + MODEL + ".glb", (gltf) => useModel(gltf.scene),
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

// where he goes for each action
const SPOTS = {
  recharge: [14, -3.5], sleep: [-13, -47.5], sort_racks: [0, -32], draw: [-12, -18.6], research: [13, -47.6], browse: [-4, -47.1],
  ponder: [0, -40], wander: [24, 16], watch_sky: [-8, 14], tinker: [24, -8.5],
};
bozo.position.set(0, 0, -10);
let target = new THREE.Vector3(0, 0, -10);
let wanderSeed = 0;

// ---------------------------------------------------------------- you (first person)
const you = { x: 0, z: 16, yaw: 0, pitch: -0.05 };
const keys = {};
const bob = { phase: 0, amp: 0 };   // camera head bob while walking/running
window.bozoWorld = { you, bozo };   // handy for testing in the browser console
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
  if (blocked(you.x, you.z)) { you.x = bozo.position.x; you.z = bozo.position.z + 7; }
  you.yaw = Math.atan2(-(bozo.position.x - you.x), -(bozo.position.z - you.z)); you.pitch = -0.1;
});

function blocked(x, z) {
  const r = 0.45;
  return walls.some((w) => x > w[0] - r && x < w[1] + r && z > w[2] - r && z < w[3] + r) ||
    Math.hypot(x - bozo.position.x, z - bozo.position.z) < 1.3 || Math.hypot(x, z) > 120;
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
  bubble.textContent = st.thought;
  const bd = st.body || {};
  spareParts.forEach((p, i) => (p.visible = i < (bd.parts || 0)));
  showHoard(st.hoard);
  wornLean = { "in good shape": 0, "a bit squeaky": 0.02, "rattly": 0.05, "falling apart": 0.09 }[bd.condition] || 0;
  glitch = bd.glitch || "";
  const mr = st.mars || {};
  storm = mr.storm ? mr.storm_strength || 0.5 : 0;
});
let wornLean = 0, glitch = "", storm = 0, workId = 0, workT0 = 0, lastBlink = 0;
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

// look at a picture to read what it is; click it (or press Enter) for the tour
const ray = new THREE.Raycaster(), label = document.getElementById("rack-label");
let lookedAt = null;
function showLabel() {
  ray.setFromCamera({ x: 0, y: 0 }, camera);
  const hit = ray.intersectObjects(loader)[0];
  if (hit && hit.distance < 6) {
    const m = hit.object.userData;
    lookedAt = hit.object;
    label.textContent = m.text + "  [" + m.badge + "]  taught by " + m.by + "  · click for the story";
    label.hidden = false;
  } else { label.hidden = true; lookedAt = null; }
}
function openTour(obj) {
  if (!window.BozoTour) return;
  const list = loader.map((o) => o.userData);
  window.BozoTour.open(list, loader.indexOf(obj));
  Object.keys(keys).forEach((k) => (keys[k] = false));   // don't keep walking behind the card
}
function tourAt(ndc) {
  ray.setFromCamera(ndc, camera);
  const hit = ray.intersectObjects(loader)[0];
  if (hit && hit.distance < 12) openTour(hit.object);
}
addEventListener("keydown", (e) => {
  if (e.key === "Enter" && lookedAt && !(document.activeElement && /INPUT|TEXTAREA|BUTTON|CANVAS/.test(document.activeElement.tagName)) &&
      document.getElementById("tour").hidden) openTour(lookedAt);
});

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

  // Bozo rolls toward his spot, slowly (he is old)
  tmp.copy(target).sub(bozo.position); tmp.y = 0;
  const dist = tmp.length();
  const moving = dist > 0.3 && glitch !== "freeze";
  if (moving) {
    // go through the door, not the wall
    const insideB = bozo.position.z < W.z1 && bozo.position.z > W.z0;
    const targetInside = target.z < W.z1 && target.z > W.z0;
    let goal = target;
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
    const faceTo = { draw: Math.PI, research: Math.PI, browse: Math.PI, tinker: Math.PI, sort_racks: Math.PI, recharge: Math.PI * 0.75, watch_sky: Math.PI * 1.2 }[a];
    if (faceTo != null) { let dr = faceTo - bozo.rotation.y; dr = Math.atan2(Math.sin(dr), Math.cos(dr)); bozo.rotation.y += dr * Math.min(1, dt * 2); }
  }
  screen.material.emissiveIntensity = a === "research" || (working && t - workT0 < 18) ? 0.6 + Math.sin(t * 10) * 0.3 : 0.45;
  pcScreen.material.emissiveIntensity = a === "browse" ? 0.35 : 0.15;
  deskLamp.material.emissiveIntensity = a === "browse" && st && st.night ? 1.2 : 0;
  if (a === "browse" && !moving) arms[1].rotation.x = -0.9 + Math.sin(t * 14) * 0.08;   // typing and clicking
  dock.material.emissiveIntensity = a === "sleep" ? 0.8 + Math.sin(t * 2) * 0.3 : 0.3;
  beacon.visible = Math.sin(t * 3) > 0;

  // day and night
  const night = st && st.night;
  const target_sky = (night ? NIGHT_SKY : DAY_SKY).clone().lerp(DUST, night ? storm * 0.3 : storm * 0.8);
  scene.background.lerp(target_sky, dt); scene.fog.color.copy(scene.background);
  scene.fog.far += ((160 - storm * 130) - scene.fog.far) * dt; scene.fog.near = Math.min(40, scene.fog.far * 0.25);
  const k = night ? 0 : 1;
  sun.intensity += (1.4 * k * (1 - storm * 0.75) + 0.05 - sun.intensity) * dt;
  hemi.intensity += ((night ? 0.25 : 0.9) - hemi.intensity) * dt;
  stars.material.opacity = 1 - k; stars.material.transparent = true; stars.visible = !!night;
  earth.visible = !!night && storm < 0.6; sunDisc.visible = !night && storm < 0.6; stars.visible = !!night && storm < 0.6;

  // thought bubble above his head
  tmp.set(bozo.position.x, bozo.position.y + 3.1, bozo.position.z).project(camera);
  const behind = tmp.z > 1;
  const camDist = camera.position.distanceTo(bozo.position);
  if (!behind && Math.abs(tmp.x) < 1.1 && Math.abs(tmp.y) < 1.1 && camDist < 45) {
    bubble.hidden = false;
    bubble.style.left = ((tmp.x + 1) / 2) * box.clientWidth + "px";
    bubble.style.top = ((1 - tmp.y) / 2) * box.clientHeight + "px";
    bubble.style.opacity = String(Math.max(0.35, 1 - camDist / 50));
  } else bubble.hidden = true;

  showLabel();
  renderer.render(scene, camera);
  requestAnimationFrame(frame);
}
requestAnimationFrame(frame);
