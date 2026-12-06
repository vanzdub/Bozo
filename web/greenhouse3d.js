// Bozo's greenhouse as a working Mars life-support facility (added 2026-12-05).
// The building and the machines' bodies are a Blender model (web/models/greenhouse.glb, made by
// tools/greenhouse_model.py); this file adds everything that moves or shows a machine's state,
// from the real state of the machines (robot/greenhouse.py, in /api/state as garden.facility):
// status lamps, gauge needles, the air handler's fan, oxygen bubbles, the water and nutrient
// levels, the ice in the hopper, the heater's glow, the battery bar, the grow lights, drips on the
// beds, the console screen with live readings, and the airlock doors that open for you and him.
// Sizes and places come from web/gh_layout.js (the Blender script reads the same file).
// Only looks: nothing here changes his state.
import * as THREE from "./vendor/three.module.min.js";
import { GLTFLoader } from "./vendor/GLTFLoader.js";
import LAYOUT from "./gh_layout.js";

export const GH = { x: LAYOUT.origin[0], z: LAYOUT.origin[1] };
const H = LAYOUT.hull, A = LAYOUT.airlock;

// is a world point inside the hull or the airlock?
export function ghInside(x, z) {
  const lx = x - GH.x, lz = z - GH.z;
  return (lx > H.x0 && lx < H.x1 && Math.abs(lz) < H.hw) || (lx >= H.x1 && lx < A.x1 && Math.abs(lz) < A.hw);
}

export function buildGreenhouse(ctx) {
  const { scene, mesh, mat, walls, lookable, lifeLooks, MODEL, LOW } = ctx;
  const g = new THREE.Group(); g.position.set(GH.x, 0, GH.z); scene.add(g);
  const basic = (c, extra) => new THREE.MeshBasicMaterial(Object.assign({ color: c }, extra || {}));
  const ghGlass = new THREE.MeshStandardMaterial({ color: "#cfe8ee", transparent: true, opacity: 0.16, roughness: 0.08, metalness: 0.1,
    side: THREE.DoubleSide, depthWrite: false });
  const small = (geo, m, x, y, z, parent) => { const o = mesh(geo, m, x, y, z, parent || g); o.castShadow = false; return o; };
  let st = null;            // the garden part of /api/state
  let fac = null;           // garden.facility

  // ---------------------------------------------------------------- stand-in blocks (until the model loads, or ?model=off)
  const blocks = [];
  const blk = (geo, m, x, y, z) => { const o = mesh(geo, m, x, y, z, g); blocks.push(o); return o; };
  const frameM = mat("#e8ebec", { metalness: 0.4, roughness: 0.5 });
  blk(new THREE.BoxGeometry(H.x1 - H.x0, 0.1, H.hw * 2), mat("#8a8c8b"), (H.x0 + H.x1) / 2, 0.05, 0);
  [-1, 1].forEach((s) => blk(new THREE.BoxGeometry(H.x1 - H.x0, 2.6, 0.06), ghGlass, (H.x0 + H.x1) / 2, 1.3, s * H.hw));
  blk(new THREE.BoxGeometry(H.x1 - H.x0, 0.06, H.hw * 2), ghGlass, (H.x0 + H.x1) / 2, 4.2, 0);
  blk(new THREE.BoxGeometry(0.1, 4.2, H.hw * 2), mat("#e9e6df"), H.x0, 2.1, 0);
  [-1, 1].forEach((s) => blk(new THREE.BoxGeometry(0.08, 4.2, H.hw - A.doorHalf), ghGlass, H.x1, 2.1, s * (A.doorHalf + (H.hw - A.doorHalf) / 2)));
  for (let i = 0; i <= 12; i++) blk(new THREE.BoxGeometry(0.12, 0.12, H.hw * 2), frameM, H.x0 + i * 1.5, 4.2, 0);
  Object.entries(LAYOUT.machines).forEach(([k, m]) => blk(new THREE.BoxGeometry(m.w, m.h, m.d), mat("#9aa0a6"), m.x, m.h / 2, m.z));
  LAYOUT.beds.forEach((b) => blk(new THREE.BoxGeometry(b.x1 - b.x0, b.top, b.z1 - b.z0), mat("#c9ccce"), (b.x0 + b.x1) / 2, b.top / 2, (b.z0 + b.z1) / 2));
  // airlock walls in the stand-in
  [-1, 1].forEach((s) => blk(new THREE.BoxGeometry(A.x1 - A.x0, A.h, 0.12), mat("#e9e6df"), (A.x0 + A.x1) / 2, A.h / 2, s * A.hw));
  blk(new THREE.BoxGeometry(A.x1 - A.x0, 0.15, A.hw * 2), mat("#e9e6df"), (A.x0 + A.x1) / 2, A.h, 0);

  let growMats = [];
  if (MODEL !== "off") {
    new GLTFLoader().load("models/greenhouse.glb", (gltf) => {
      gltf.scene.traverse((o) => {
        if (!o.isMesh) return;
        o.castShadow = true; o.receiveShadow = true;
        const n = o.material && o.material.name;
        if (n === "Glass") { o.material = ghGlass; o.castShadow = false; }
        else if (n === "GrowLight") { o.material = growMat; o.castShadow = false; }
        else if (n === "BeaconAmber") o.material = beaconMat;
        o.userData.look = houseLook; lifeLooks.push(o);
      });
      g.add(gltf.scene);
      blocks.forEach((o) => { o.visible = false; });
    }, undefined, () => { /* keep the stand-in */ });
  }
  const growMat = new THREE.MeshStandardMaterial({ color: "#3a2a44", emissive: "#d27dff", emissiveIntensity: 0.0, roughness: 0.4 });
  growMats = [growMat];
  const beaconMat = new THREE.MeshStandardMaterial({ color: "#7a5a2a", emissive: "#ffb040", emissiveIntensity: 0.0 });
  // when the model is off, the grow lights are simple bars
  LAYOUT.growLights.forEach((l) => { const o = blk(new THREE.BoxGeometry(l.x1 - l.x0, 0.05, 0.25), growMat, (l.x0 + l.x1) / 2, l.y, l.z); o.castShadow = false; });

  // two pink-purple lamps light the beds at night (always present, so the shaders never change)
  const growLamps = [2.5, 6.5].map((x) => { const l = new THREE.PointLight("#e08cff", 0, 9, 1.6); l.position.set(x, 2.5, 0); g.add(l); return l; });

  // ---------------------------------------------------------------- walls you can't walk through (world boxes)
  const W = (x0, x1, z0, z1) => walls.push([GH.x + Math.min(x0, x1), GH.x + Math.max(x0, x1), GH.z + Math.min(z0, z1), GH.z + Math.max(z0, z1)]);
  W(H.x0 - 0.2, H.x1 + 0.2, -H.hw - 0.25, -H.hw + 0.2); W(H.x0 - 0.2, H.x1 + 0.2, H.hw - 0.2, H.hw + 0.25);
  W(H.x0 - 0.25, H.x0 + 0.15, -H.hw, H.hw);
  W(H.x1 - 0.2, H.x1 + 0.2, -H.hw, -A.doorHalf); W(H.x1 - 0.2, H.x1 + 0.2, A.doorHalf, H.hw);
  W(A.x0, A.x1, -A.hw - 0.08, -A.hw + 0.08); W(A.x0, A.x1, A.hw - 0.08, A.hw + 0.08);
  W(A.x1 - 0.1, A.x1 + 0.1, -A.hw, -A.doorHalf); W(A.x1 - 0.1, A.x1 + 0.1, A.doorHalf, A.hw);
  Object.values(LAYOUT.machines).forEach((m) => W(m.x - m.w / 2, m.x + m.w / 2, m.z - m.d / 2, m.z + m.d / 2));
  LAYOUT.beds.forEach((b) => W(b.x0, b.x1, b.z0, b.z1));
  LAYOUT.channels.forEach((c) => W(c.x0, c.x1, c.z - 0.3, c.z + 0.3));
  { const p = LAYOUT.panel; W(p.x - p.w / 2, p.x + p.w / 2, p.z - p.d / 2, p.z + p.d / 2); }
  LAYOUT.o2Tanks.forEach(([x, z]) => W(x - 0.36, x + 0.36, z - 0.36, z + 0.36));
  { const s = LAYOUT.solarArray; W(s.x0, s.x1, s.z0, s.z1); }
  { const d = LAYOUT.drill; W(d.x - 0.8, d.x + 1.6, d.z - 0.7, d.z + 1.0); }

  // ---------------------------------------------------------------- the airlock doors (slide open when someone is near)
  const doorMat = mat("#d8dcdf", { metalness: 0.4, roughness: 0.45 });
  const doors = [A.x0 + 0.12, A.x1 - 0.12].map((x) => {
    const leaves = [-1, 1].map((s) => {
      const leaf = new THREE.Group(); leaf.position.set(x, 0, s * A.doorHalf / 2); g.add(leaf);
      small(new THREE.BoxGeometry(0.06, A.doorH - 0.05, A.doorHalf - 0.02), doorMat, 0, (A.doorH - 0.05) / 2, 0, leaf).castShadow = true;
      small(new THREE.BoxGeometry(0.07, 0.7, 0.35), ghGlass, 0, 1.9, 0, leaf);
      small(new THREE.BoxGeometry(0.075, 0.12, A.doorHalf - 0.02), basic("#d9b02b"), 0, 1.05, 0, leaf);
      return { leaf, s };
    });
    return { x, leaves, open: 0 };
  });

  // ---------------------------------------------------------------- the sign over the outer door
  const signC = document.createElement("canvas"); signC.width = 512; signC.height = 96;
  { const c = signC.getContext("2d"); c.fillStyle = "#e9dcc0"; c.fillRect(0, 0, 512, 96);
    c.fillStyle = "#2f6f68"; c.font = "bold 48px 'Comic Sans MS', 'Chalkboard', sans-serif"; c.textAlign = "center";
    c.fillText("BOZO'S GARDEN", 256, 52); c.font = "bold 22px sans-serif"; c.fillStyle = "#6d5a48";
    c.fillText("GREENHOUSE · LIFE SUPPORT · KEEP DOORS SHUT", 256, 84); }
  const sign = small(new THREE.PlaneGeometry(1.75, 0.33), new THREE.MeshStandardMaterial({ map: new THREE.CanvasTexture(signC) }), A.x1 + 0.14, A.h - 0.1, 0);
  sign.rotation.y = Math.PI / 2;

  // ---------------------------------------------------------------- his pots on the south bed (as before, now in the big beds)
  const potSlots = [];
  const bedTop = LAYOUT.beds[0].top;
  LAYOUT.pots.forEach(([px, pz], i) => {
    const pg = new THREE.Group(); pg.position.set(px, bedTop, pz); g.add(pg);
    mesh(new THREE.CylinderGeometry(0.2, 0.15, 0.3, 10), mat("#a9583a"), 0, 0.15, 0, pg);
    mesh(new THREE.CylinderGeometry(0.18, 0.18, 0.02, 10), mat("#4a2c1c"), 0, 0.29, 0, pg);
    const plant = new THREE.Group(); plant.position.y = 0.3; pg.add(plant);
    const stem = mesh(new THREE.CylinderGeometry(0.025, 0.03, 1, 6), mat("#4f9a4a"), 0, 0.5, 0, plant);
    const leaves = [0, 1, 2].map((k) => mesh(new THREE.SphereGeometry(0.12, 8, 6), mat("#5fae55"), Math.cos(k * 2.1) * 0.12, 0.3 + k * 0.25, Math.sin(k * 2.1) * 0.12, plant));
    leaves.forEach((l) => l.scale.set(1, 0.45, 1.4));
    const flower = mesh(new THREE.SphereGeometry(0.13, 10, 8), mat("#f2c94c"), 0, 1, 0, plant);
    const drop = small(new THREE.SphereGeometry(0.025, 6, 4), basic("#9fd8ff"), -0.25, 0.35, -0.42, pg);
    pg.visible = false; potSlots.push({ g: pg, plant, stem, leaves, flower, drop, i });
  });
  const can = mesh(new THREE.CylinderGeometry(0.14, 0.16, 0.3, 10), mat("#3f8f86"), 8.0, bedTop + 0.15, 1.35, g);
  lookable(g, houseLook);      // the building, beds and pots say what's growing (machines get their own labels below)

  // ---------------------------------------------------------------- machine parts that move or show their state
  // a point on a machine's front face: `along` across the face, at height y, `out` in front of it
  function face(m, along, y, out) {
    const o = out || 0.02;
    if (m.front === "+z") return [m.x + along, y, m.z + m.d / 2 + o];
    if (m.front === "-z") return [m.x - along, y, m.z - m.d / 2 - o];
    return [m.x - m.w / 2 - o, y, m.z + along];      // "-x"
  }
  const faceRot = (m) => (m.front === "+z" ? 0 : m.front === "-z" ? Math.PI : -Math.PI / 2);
  const dialFace = basic("#f4f1e8"), needleMat = basic("#c0392b"), ringMat = mat("#2a2e33");
  const STATUS_COL = { running: "#3fdc6a", standby: "#2f8f5a", off: "#555b60", fault: "#ff3b3b" };
  const parts = {};
  const LABELS = { oxygen: "OXYGEN MAKER", water: "WATER RECOVERY", air: "AIR HANDLER", solar: "BATTERY BANK", heater: "HEATER",
    irrigation: "NUTRIENTS + DRIP", lights: "GROW LIGHTS", hull: "PRESSURE" };
  Object.entries(LAYOUT.machines).forEach(([k, m]) => {
    const rot = faceRot(m);
    const lamp = small(new THREE.SphereGeometry(0.06, 10, 8), basic("#555b60"), ...face(m, m.lamp[0], m.lamp[1], 0.04));
    const dial = new THREE.Group(); dial.position.set(...face(m, m.dial[0], m.dial[1], 0.03)); dial.rotation.y = rot; g.add(dial);
    small(new THREE.CylinderGeometry(0.12, 0.12, 0.02, 20), ringMat, 0, 0, -0.005, dial).rotation.x = Math.PI / 2;
    small(new THREE.CircleGeometry(0.1, 20), dialFace, 0, 0, 0.008, dial);
    const needle = new THREE.Group(); needle.position.z = 0.012; dial.add(needle);
    small(new THREE.BoxGeometry(0.012, 0.085, 0.004), needleMat, 0, 0.035, 0, needle);
    // a label plate over the front
    const c = document.createElement("canvas"); c.width = 256; c.height = 48;
    const x2 = c.getContext("2d"); x2.fillStyle = "#1d2125"; x2.fillRect(0, 0, 256, 48); x2.fillStyle = "#f2c94c";
    x2.font = "bold 26px sans-serif"; x2.textAlign = "center"; x2.fillText(LABELS[k], 128, 33);
    const lw = Math.min(0.9, m.front === "-x" ? m.d : m.w * 0.8);
    const lab = small(new THREE.PlaneGeometry(lw, lw * 48 / 256), new THREE.MeshBasicMaterial({ map: new THREE.CanvasTexture(c) }),
      ...face(m, 0, m.h + 0.12, 0.0));
    lab.rotation.y = rot;
    // an invisible box in front of the machine, for the label when you look at it
    const hit = new THREE.Mesh(new THREE.BoxGeometry(m.w + 0.1, m.h, m.d + 0.1), new THREE.MeshBasicMaterial({ visible: false }));
    hit.position.set(m.x, m.h / 2, m.z); g.add(hit);
    hit.userData.look = () => machineLook(k); lifeLooks.push(hit);
    parts[k] = { lamp, needle, m };
  });
  // air handler: fan blades
  const fanM = LAYOUT.machines[LAYOUT.fan.machine];
  const fan = new THREE.Group(); fan.position.set(...face(fanM, 0, LAYOUT.fan.y, 0.05)); g.add(fan);
  const bladeMat = mat("#b8bec4", { metalness: 0.6, roughness: 0.35 });
  for (let i = 0; i < 5; i++) { const b = small(new THREE.BoxGeometry(0.16, LAYOUT.fan.r * 0.95, 0.02), bladeMat, 0, 0, 0, fan);
    b.geometry.translate(0, LAYOUT.fan.r * 0.47, 0); b.rotation.z = i * Math.PI * 2 / 5; b.rotation.y = 0.35; }
  small(new THREE.CylinderGeometry(0.09, 0.09, 0.08, 12), mat("#3a3f45"), 0, 0, 0.02, fan).rotation.x = Math.PI / 2;
  // oxygen maker: bubbles in the column
  const bub = LAYOUT.bubbles, oxM = LAYOUT.machines[bub.machine];
  const bubPos = [oxM.x + bub.dx, oxM.z + oxM.d / 2 - 0.3];
  const bubMat = new THREE.MeshBasicMaterial({ color: "#e8fbff", transparent: true, opacity: 0.85 });
  const bubbles = Array.from({ length: LOW ? 6 : 10 }, (_, i) => small(new THREE.SphereGeometry(0.025 + (i % 3) * 0.008, 6, 5), bubMat, bubPos[0], bub.y0, bubPos[1]));
  const waterLiquid = (r, h, col) => new THREE.Mesh(new THREE.CylinderGeometry(r, r, h, 18), new THREE.MeshStandardMaterial({ color: col, transparent: true, opacity: 0.75, roughness: 0.1 }));
  const bubWater = waterLiquid(bub.r - 0.02, bub.y1 - bub.y0 - 0.05, "#7fc8e8"); bubWater.position.set(bubPos[0], (bub.y0 + bub.y1) / 2, bubPos[1]); g.add(bubWater);
  // water tank level
  const wt = LAYOUT.waterTank;
  const water = waterLiquid(wt.r - 0.03, 1, "#4aa3d8"); water.position.set(wt.x, wt.y0, wt.z); g.add(water);
  water.geometry.translate(0, 0.5, 0);
  // ice in the hopper
  const hp = LAYOUT.hopper;
  const ice = small(new THREE.BoxGeometry(1, 1, 1), mat("#dfeef5", { roughness: 0.25 }), hp.x, hp.y0, hp.z); ice.geometry.translate(0, 0.5, 0);
  // nutrient tanks (A, B and pH) with their levels
  const nt = LAYOUT.nutrientTank, tankShell = new THREE.MeshStandardMaterial({ color: "#f4f4f0", transparent: true, opacity: 0.35, roughness: 0.2, depthWrite: false });
  const nutr = LAYOUT.nutrientTanks.map((t) => {
    small(new THREE.CylinderGeometry(nt.r, nt.r, nt.y1 - nt.y0, 16, 1, true), tankShell, t.x, (nt.y0 + nt.y1) / 2, nt.z);
    const l = waterLiquid(nt.r - 0.02, 1, t.color); l.position.set(t.x, nt.y0, nt.z); l.geometry.translate(0, 0.5, 0); g.add(l);
    return l;
  });
  // heater coils glow behind the grille
  const hc = LAYOUT.heaterCoil;
  const coilMat = new THREE.MeshStandardMaterial({ color: "#3a1a10", emissive: "#ff5a1a", emissiveIntensity: 0 });
  const coil = small(new THREE.PlaneGeometry(hc.w, hc.h), coilMat, hc.x, hc.y, hc.z - 0.005); coil.rotation.y = Math.PI;
  // battery charge bar
  const bb = LAYOUT.batteryBar;
  const batBack = small(new THREE.PlaneGeometry(bb.w, 0.1), basic("#1a1d20"), bb.x, bb.y, bb.z - 0.005); batBack.rotation.y = Math.PI;
  const batMat = basic("#3fdc6a");
  const bat = small(new THREE.PlaneGeometry(bb.w - 0.04, 0.07), batMat, bb.x, bb.y, bb.z - 0.01); bat.rotation.y = Math.PI;
  // a flashing amber beacon on the airlock when something needs him
  const beacon = small(new THREE.SphereGeometry(0.1, 10, 8), beaconMat, (A.x0 + A.x1) / 2, A.h + 0.42, 0);
  // the console screen
  const ps = LAYOUT.panel.screen;
  const scr = document.createElement("canvas"); scr.width = 640; scr.height = 360;
  const scrTex = new THREE.CanvasTexture(scr); scrTex.colorSpace = THREE.SRGBColorSpace;
  const screen = small(new THREE.PlaneGeometry(ps[3], ps[4]), new THREE.MeshBasicMaterial({ map: scrTex, toneMapped: false }), ps[0], ps[1], ps[2]);
  screen.rotation.y = Math.PI / 2;
  screen.userData.look = () => fac ? "Life support console  · " + (fac.alarms.length ? "alarms: " + fac.alarms.join(", ") : "all normal") +
    "  · " + fac.fixed + " faults fixed so far" : "Life support console"; lifeLooks.push(screen);

  function drawScreen(blink) {
    const c = scr.getContext("2d"), W2 = scr.width, H2 = scr.height;
    c.fillStyle = "#0b1a14"; c.fillRect(0, 0, W2, H2);
    c.fillStyle = "#7fe0a0"; c.font = "bold 26px monospace"; c.fillText("GREENHOUSE LIFE SUPPORT", 20, 38);
    if (!fac) { c.fillText("starting up...", 20, 90); scrTex.needsUpdate = true; return; }
    const r = fac.readings;
    const rows = [["OXYGEN", r.o2.toFixed(1) + " %", r.o2 >= 19.5 && r.o2 <= 23], ["CO2", r.co2 + " ppm", r.co2 >= 600],
      ["TEMP IN", r.temp.toFixed(1) + " C", r.temp >= 12 && r.temp <= 30], ["OUTSIDE", r.out_temp + " C", true],
      ["PRESSURE", r.pressure.toFixed(1) + " kPa", r.pressure >= 55], ["HUMIDITY", r.humidity + " %", r.humidity < 90],
      ["BATTERY", r.battery + " %", r.battery >= 20], ["WATER", r.water + " L", r.water >= 25],
      ["ICE", r.ice + " kg", r.ice >= 15], ["NUTRIENTS", r.nutrients + " %", r.nutrients >= 15]];
    c.font = "22px monospace";
    rows.forEach(([k, v, ok], i) => {
      const x = 20 + (i % 2) * 300, y = 80 + Math.floor(i / 2) * 32;
      c.fillStyle = "#5c8a72"; c.fillText(k, x, y); c.fillStyle = ok ? "#c8f5d8" : (blink ? "#ff5a5a" : "#ffb0b0"); c.fillText(v, x + 140, y);
    });
    (fac.machines || []).forEach((m, i) => {
      const x = 20 + (i % 4) * 152, y = 262 + Math.floor(i / 4) * 30;
      c.fillStyle = m.status === "fault" ? (blink ? "#ff3b3b" : "#5a1a1a") : STATUS_COL[m.status] || "#555";
      c.beginPath(); c.arc(x + 8, y - 7, 7, 0, 7); c.fill();
      c.fillStyle = "#a8c8b8"; c.font = "17px monospace"; c.fillText(m.key.toUpperCase(), x + 22, y);
    });
    c.fillStyle = fac.alarms.length ? (blink ? "#ffb040" : "#a07030") : "#5c8a72"; c.font = "bold 20px monospace";
    c.fillText(fac.alarms.length ? "ALARM: " + fac.alarms.join(", ").toUpperCase() : "ALL SYSTEMS NORMAL", 20, 345);
    scrTex.needsUpdate = true;
  }
  drawScreen(false);

  // ---------------------------------------------------------------- labels
  function houseLook() {
    if (!st) return "";
    const ps2 = (st.pots || []).map((p) => p.kind ? p.name + " (" + p.stage + (p.wilting ? ", wilting!" : p.thirsty ? ", thirsty" : "") + ")" : "an empty pot");
    return "His greenhouse, a little life-support facility  · " + ps2.join(", ") + "  · he is " + st.skill +
      (fac ? "  · inside " + fac.readings.temp.toFixed(0) + " C, outside " + fac.readings.out_temp + " C" : "");
  }
  function machineLook(k) {
    const m = fac && fac.machines.find((x) => x.key === k);
    if (!m) return LABELS[k].toLowerCase();
    return "The " + m.name + ": " + m.does + "  · " + (m.status === "fault" ? "FAULT: " + m.fault : m.status) + "  · " + m.reading;
  }

  // ---------------------------------------------------------------- where he works, and how he gets in and out
  const P = (lx, lz) => new THREE.Vector3(GH.x + lx, 0, GH.z + lz);
  function spot() {
    const j = fac && fac.job;
    let key = (j && j.place) || "beds";
    if (j && j.task === "ice") key = j.left > 6 ? "drill" : "water";
    if (j && j.task === "brush") key = "brush";
    if (j && j.task === "rounds") key = "panel";
    const s = LAYOUT.spots[key] || LAYOUT.spots.beds;
    return { pos: P(s[0], s[1]), face: s[2] };
  }
  const R = LAYOUT.route, box2 = R.box;
  function crosses(ax, az, bx, bz) {   // does the straight line a-b cut the hull's box? (local)
    let t0 = 0, t1 = 1; const dx = bx - ax, dz = bz - az;
    for (const [p, q] of [[-dx, ax - box2[0]], [dx, box2[1] - ax], [-dz, az - box2[2]], [dz, box2[3] - az]]) {
      if (p === 0) { if (q < 0) return false; continue; }
      const r = q / p;
      if (p < 0) { if (r > t1) return false; if (r > t0) t0 = r; } else { if (r < t0) return false; if (r < t1) t1 = r; }
    }
    return t0 < t1;
  }
  function outside(a, b) {          // a way round the hull from a to b (both outside), local
    if (!crosses(a[0], a[1], b[0], b[1])) return b;
    let best = null, bl = 1e9;
    const d = (p, q) => Math.hypot(p[0] - q[0], p[1] - q[1]);
    R.corners.forEach((c) => {
      if (crosses(a[0], a[1], c[0], c[1])) return;
      if (!crosses(c[0], c[1], b[0], b[1])) { const l = d(a, c) + d(c, b); if (l < bl) { bl = l; best = c; } return; }
      R.corners.forEach((c2) => {
        if (c2 === c || crosses(c[0], c[1], c2[0], c2[1]) || crosses(c2[0], c2[1], b[0], b[1])) return;
        const l = d(a, c) + d(c, c2) + d(c2, b); if (l < bl) { bl = l; best = c; }
      });
    });
    return best || b;
  }
  // the next point to walk to on the way from `from` to `to` (world vectors)
  function route(from, to) {
    const a = [from.x - GH.x, from.z - GH.z], b = [to.x - GH.x, to.z - GH.z];
    const ia = ghInside(from.x, from.z), ib = ghInside(to.x, to.z);
    const near = (p, q, r) => Math.hypot(p[0] - q[0], p[1] - q[1]) < (r || 0.45);
    let n;
    if (ia && ib) n = b;
    else if (ia) n = a[0] < R.in[0] - 0.2 && !near(a, R.in) ? R.in : R.out;             // leaving: inner door, then outer
    else if (ib) n = near(a, R.out, 0.6) || (a[0] > A.x1 - 0.5 && a[0] < R.out[0] + 0.3 && Math.abs(a[1]) < 0.6)
      ? R.in : outside(a, R.out);                                                    // coming in: round to the door
    else n = outside(a, b);
    return n === b ? to : P(n[0], n[1]);
  }

  // ---------------------------------------------------------------- state
  function show(gardenSt) {
    st = gardenSt; fac = (gardenSt && gardenSt.facility) || null;
    const pots = (st && st.pots) || [];
    potSlots.forEach((s, i) => {
      const p = pots[i];
      s.g.visible = !!p;
      if (!p) return;
      s.plant.visible = !!p.kind;
      if (!p.kind) return;
      const gr = Math.max(0.04, (p.growth || 0) / 100);
      const tall = p.kind === "sunflower" ? 1.4 : p.kind === "moss" ? 0.12 : p.kind === "cactus" ? 0.6 : p.kind === "radish" ? 0.35 : 0.9;
      s.stem.scale.y = tall * gr; s.stem.position.y = tall * gr / 2;
      s.stem.visible = p.kind !== "moss";
      s.leaves.forEach((l, k) => {
        l.visible = gr > 0.08 + k * 0.25 || p.kind === "moss";
        l.position.y = p.kind === "moss" ? 0.02 : Math.min(tall * gr, 0.15 + k * tall * 0.28 * gr);
        const sc = p.kind === "moss" ? 1.6 * Math.max(0.3, gr) : 0.6 + gr * 0.6;
        l.scale.set(sc, p.kind === "moss" ? 0.25 : 0.45 * sc, 1.4 * sc);
        l.material.color.set(p.wilting ? "#8f8a45" : p.kind === "cactus" ? "#4d8a5a" : "#5fae55");
      });
      s.flower.visible = p.stage === "budding" || p.stage === "flowering";
      s.flower.position.y = p.kind === "moss" ? 0.08 : tall * gr + 0.05;
      s.flower.scale.setScalar(p.stage === "flowering" ? (p.kind === "sunflower" ? 1.6 : 1) : 0.45);
      s.flower.material.color.set(p.stage === "budding" ? "#7fae55" : p.color || "#f2c94c");
      s.plant.rotation.z = p.wilting ? 0.35 : 0;
    });
    if (!fac) return;
    const r = fac.readings, M = {};
    fac.machines.forEach((m) => { M[m.key] = m; });
    const val = { oxygen: r.o2_store / 100, water: r.water / fac.tank_max, air: Math.min(1, r.co2 / 1500), solar: r.battery / 100,
      heater: Math.max(0, Math.min(1, (r.temp + 10) / 45)), irrigation: r.nutrients / 100, lights: fac.lights_on ? 0.9 : 0.05,
      hull: Math.max(0, Math.min(1, r.pressure / 80)) };
    Object.entries(parts).forEach(([k, p]) => {
      p.status = (M[k] && M[k].status) || "off";
      p.lamp.material.color.set(STATUS_COL[p.status] || "#555b60");
      p.target = -2.2 + 4.4 * Math.max(0, Math.min(1, val[k] || 0));
    });
    water.scale.y = Math.max(0.01, (wt.y1 - wt.y0 - 0.05) * r.water / fac.tank_max);
    const ik = Math.max(0, Math.min(1, r.ice / fac.hopper_max));
    ice.visible = ik > 0.02; ice.scale.set(0.2 + 0.55 * ik, Math.max(0.01, (hp.y1 - hp.y0 - 0.1) * ik), 0.2 + 0.55 * ik);
    nutr.forEach((l, i) => { l.scale.y = Math.max(0.01, (nt.y1 - nt.y0 - 0.04) * Math.max(0, r.nutrients - i * 3) / 100); });
    bat.scale.x = Math.max(0.02, r.battery / 100); bat.position.x = bb.x + (bb.w - 0.04) * (1 - bat.scale.x) / 2;
    batMat.color.set(r.battery < 15 ? "#e0455a" : r.battery < 40 ? "#e0a030" : "#3fdc6a");
    drawScreen(false);
  }

  // ---------------------------------------------------------------- every frame
  let blinkT = 0, scrBlink = false;
  const tmpV = new THREE.Vector3();
  function frame(t, dt, info) {
    // doors: open when you or he is near
    doors.forEach((d) => {
      tmpV.set(GH.x + d.x, 0, GH.z);
      const near = Math.hypot(info.you.x - tmpV.x, info.you.z - tmpV.z) < 3.2 || info.bozo.distanceTo(tmpV) < 3.4;
      d.open += ((near ? 1 : 0) - d.open) * Math.min(1, dt * 3);
      d.leaves.forEach(({ leaf, s }) => { leaf.position.z = s * (A.doorHalf / 2 + d.open * (A.doorHalf - 0.05)); });
    });
    // gauges ease toward their readings; lamps blink on a fault
    const blink = Math.sin(t * 6) > 0;
    Object.values(parts).forEach((p) => {
      if (p.target != null) p.needle.rotation.z += (-p.target - p.needle.rotation.z) * Math.min(1, dt * 2);
      if (p.status === "fault") p.lamp.material.color.set(blink ? "#ff3b3b" : "#3a1010");
      p.needle.rotation.z += p.status === "running" ? Math.sin(t * 9 + p.m.x) * 0.002 : 0;    // a little needle tremble
    });
    if (!fac) return;
    const on = (k) => { const m = fac.machines.find((x) => x.key === k); return m && (m.status === "running"); };
    // fan, bubbles, heater, lights, drips
    fan.rotation.z -= dt * (on("air") ? 14 : 0);
    const making = on("oxygen");
    bubbles.forEach((b, i) => {
      b.visible = making;
      if (!making) return;
      const k = (t * 0.45 + i / bubbles.length) % 1;
      b.position.set(bubPos[0] + Math.sin(t * 3 + i * 1.7) * 0.05, bub.y0 + k * (bub.y1 - bub.y0 - 0.05), bubPos[1] + Math.cos(t * 2.4 + i) * 0.05);
    });
    coilMat.emissiveIntensity += ((fac.heat_on ? 1.6 + Math.sin(t * 2) * 0.15 : 0) - coilMat.emissiveIntensity) * Math.min(1, dt * 1.5);
    const lightsOn = fac.lights_on;
    growMats.forEach((m) => { m.emissiveIntensity += ((lightsOn ? 2.2 : 0.05) - m.emissiveIntensity) * Math.min(1, dt * 2); });
    growLamps.forEach((l) => { l.intensity += ((lightsOn ? 14 : 0) - l.intensity) * Math.min(1, dt * 2); });
    const dripping = on("irrigation");
    potSlots.forEach((s) => {
      s.drop.visible = dripping && s.g.visible;
      if (s.drop.visible) { const k = (t * 0.8 + s.i * 0.37) % 1; s.drop.position.y = 0.35 - k * 0.3; }
    });
    beaconMat.emissiveIntensity = fac.alarms.length ? (Math.sin(t * 5) > 0 ? 2.5 : 0.1) : 0.05;
    // his watering can tips while he waters by hand or tends the plants
    const j = fac.job, here = info.a === "garden" && !info.moving;
    can.rotation.z = here && j && (j.task === "water" || j.task === "tend") ? -0.6 + Math.sin(t * 2) * 0.2 : 0;
    // the console blinks its alarms
    blinkT += dt;
    if (blinkT > 0.6) { blinkT = 0; scrBlink = !scrBlink; if (fac.alarms.length || fac.machines.some((m) => m.status === "fault")) drawScreen(scrBlink); }
  }

  // poses for his jobs (arms, head), so you can see what he's doing
  function pose(t, arms, head) {
    const j = fac && fac.job;
    if (!j) return false;
    if (j.task === "fix") { arms[1].rotation.x = -1.2 + Math.sin(t * 9) * 0.25; arms[0].rotation.x = -0.8; head.rotation.x = 0.25; }
    else if (j.task === "rounds") { arms[0].rotation.x = -1.0; head.rotation.x = -0.05 + Math.sin(t * 0.8) * 0.08; head.rotation.y = Math.sin(t * 0.5) * 0.3; }
    else if (j.task === "brush") { arms[1].rotation.x = -1.6; arms[1].rotation.z = Math.sin(t * 4) * 0.5; }
    else if (j.task === "ice") { arms[0].rotation.x = -1.0; arms[1].rotation.x = -1.0; }
    else if (j.task === "mix") { arms[1].rotation.x = -1.0 + Math.sin(t * 5) * 0.15; head.rotation.x = 0.3; }
    else if (j.task === "water" || j.task === "tend") { arms[1].rotation.x = -0.9 + Math.sin(t * 2) * 0.2; head.rotation.x = 0.3; }
    else return false;
    return true;
  }

  return { group: g, show, frame, spot, route, pose, inside: ghInside };
}
