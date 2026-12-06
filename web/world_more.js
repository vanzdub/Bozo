// Twenty more things in the 3D world (added 2026-12-06 at the owner's request), from the "life" part of
// /api/state (robot/life.py): the Rusty Hammer workshop and the projects he builds there (a swing, a wind
// chime, a bridge over the gully, a sky bench, a house for Pip, a radio tower, a welcome sign), market-day
// stalls and their traders, the mail rocket on its pad, his beetle-bot, the far places he explores (the Big
// Crater, the Whispering Caves, the old crashed probe), a shelter corner, and bunting on his found day.
// Simple shapes only, all original (no real brand). Only looks: nothing here changes his state.
import * as THREE from "./vendor/three.module.min.js";

export const WS = { x: -36, z: -4 };          // the Rusty Hammer workshop (door faces +x, toward his base)
export const MARKET = { x: 16, z: 32 };       // market stalls, on the open ground past the kiosk
export const PAD = { x: -12, z: 30 };         // the mail rocket's landing pad
export const FAR = { crater: [-64, 54], caves: [-86, -26], probe: [70, -48] };
export const GULLY = { x: -48, z: 38 };       // the gully on the way to the crater (the bridge goes here)
export const BUILT_AT = { swing: [-2, 24], bench: [-11, 18], pip_house: [9, -11], radio_tower: [30, -24],
  sign: [4, 21], windchime: [WS.x + 3.3, WS.z + 2.2], bridge: [GULLY.x, GULLY.z] };
export const MORE_SPOTS = { shelter: [-15, -43], workshop: [WS.x + 4.2, WS.z], market: [MARKET.x - 1, MARKET.z - 4],
  explore: FAR.crater };
// keep rocks off these spots: [x, z, radius]
export const CLEAR = [[WS.x, WS.z, 7], [MARKET.x, MARKET.z, 8], [PAD.x, PAD.z, 4], [GULLY.x, GULLY.z, 6],
  ...Object.values(BUILT_AT).map(([x, z]) => [x, z, 2.5]), ...Object.values(FAR).map(([x, z]) => [x, z, 12])];
export function clearOf(x, z) { return !CLEAR.some(([cx, cz, r]) => Math.hypot(x - cx, z - cz) < r); }

const PROJECT_NAMES = { swing: "his swing", windchime: "his wind chime", bridge: "his bridge over the gully",
  bench: "his sky-watching bench", pip_house: "Pip's little house", radio_tower: "his radio tower", sign: "his welcome sign" };

export function buildMore(ctx) {
  const { scene, mesh, mat, walls, lookable, duneHeight } = ctx;
  const basic = (c, extra) => new THREE.MeshBasicMaterial(Object.assign({ color: c }, extra || {}));
  const wood = mat("#8a5a36"), darkWood = mat("#5e3d25"), metal = mat("#8b8f94", { metalness: 0.5, roughness: 0.45 });
  const rust = mat("#9a4a2a"), cream = mat("#e9dcc2");
  const at = (x, z) => duneHeight(x, z);
  let life = {}, st = null;
  const group = (x, z, ry) => { const g = new THREE.Group(); g.position.set(x, at(x, z), z); if (ry) g.rotation.y = ry; scene.add(g); return g; };
  const sign = (text, w, h, bg, fg, font) => {
    const c = document.createElement("canvas"); c.width = 512; c.height = Math.round(512 * h / w);
    const g = c.getContext("2d"); g.fillStyle = bg; g.fillRect(0, 0, c.width, c.height);
    g.fillStyle = fg; g.font = font || "bold 54px sans-serif"; g.textAlign = "center"; g.textBaseline = "middle";
    g.fillText(text, c.width / 2, c.height / 2);
    return new THREE.MeshBasicMaterial({ map: new THREE.CanvasTexture(c) });
  };

  // ---------------------------------------------------------------- the Rusty Hammer workshop
  const ws = group(WS.x, WS.z, 0);
  ws.visible = false;
  const wallMat = mat("#7b6a5a"), roofMat = mat("#4a4f55", { metalness: 0.4, roughness: 0.6 });
  mesh(new THREE.BoxGeometry(6, 3.2, 0.25), wallMat, 0, 1.6, -2.5, ws);         // back... (the shed runs along x)
  mesh(new THREE.BoxGeometry(6, 3.2, 0.25), wallMat, 0, 1.6, 2.5, ws);
  mesh(new THREE.BoxGeometry(0.25, 3.2, 5.2), wallMat, -3, 1.6, 0, ws);
  mesh(new THREE.BoxGeometry(0.25, 0.8, 5.2), wallMat, 3, 2.8, 0, ws);           // over the big open door (faces +x)
  [-1.9, 1.9].forEach((z) => mesh(new THREE.BoxGeometry(0.25, 2.4, 1.4), wallMat, 3, 1.2, z, ws));
  const roof = mesh(new THREE.BoxGeometry(6.8, 0.2, 6), roofMat, 0, 3.5, 0, ws); roof.rotation.z = 0.08;
  mesh(new THREE.BoxGeometry(3.6, 0.15, 1.2), darkWood, -0.8, 1.0, -1.7, ws);    // workbench
  [-2.4, 0.8].forEach((x) => mesh(new THREE.BoxGeometry(0.12, 1.0, 1.0), darkWood, x, 0.5, -1.7, ws));
  mesh(new THREE.BoxGeometry(0.6, 0.35, 0.4), mat("#b03a2e"), -1.8, 1.25, -1.8, ws);    // a red toolbox
  // Hammy, the old tool arm on a rail
  const hammy = new THREE.Group(); hammy.position.set(-0.8, 3.1, -1.4); ws.add(hammy);
  mesh(new THREE.BoxGeometry(0.16, 1.2, 0.16), metal, 0, -0.6, 0, hammy);
  const hammyElbow = new THREE.Group(); hammyElbow.position.y = -1.2; hammy.add(hammyElbow);
  mesh(new THREE.BoxGeometry(0.14, 0.9, 0.14), metal, 0, -0.45, 0, hammyElbow);
  mesh(new THREE.BoxGeometry(0.45, 0.16, 0.16), rust, 0, -0.95, 0, hammyElbow);        // the hammer in its claw
  const wsSign = mesh(new THREE.PlaneGeometry(3.4, 0.7), sign("THE RUSTY HAMMER", 3.4, 0.7, "#2b2420", "#e9a23b", "bold 46px sans-serif"), 3.14, 3.05, 0, ws);
  wsSign.rotation.y = Math.PI / 2;
  const roofHammer = new THREE.Group(); roofHammer.position.set(0, 4.1, 0); ws.add(roofHammer);
  mesh(new THREE.BoxGeometry(0.12, 1.1, 0.12), wood, 0, 0, 0, roofHammer);
  mesh(new THREE.BoxGeometry(0.7, 0.3, 0.3), metal, 0, 0.55, 0, roofHammer);
  const wsLight = new THREE.PointLight("#ffbf7a", 0, 9, 1.6); wsLight.position.set(0, 2.6, 0); ws.add(wsLight);
  const planks = new THREE.Group(); planks.position.set(1.6, 0, 1.4); ws.add(planks);           // the project on the go
  for (let i = 0; i < 4; i++) mesh(new THREE.BoxGeometry(1.8, 0.1, 0.3), wood, 0, 0.06 + i * 0.11, (i % 2) * 0.2, planks);
  walls.push([WS.x - 3.2, WS.x + 3.2, WS.z - 2.7, WS.z - 2.3], [WS.x - 3.2, WS.x + 3.2, WS.z + 2.3, WS.z + 2.7],
    [WS.x - 3.2, WS.x - 2.8, WS.z - 2.7, WS.z + 2.7]);
  lookable(ws, () => {
    const b = life.building ? PROJECT_NAMES[life.building] : "";
    return "the Rusty Hammer, an old workshop with a tool arm called Hammy" + (b ? "  · he's building " + b.replace("his ", "") : "") +
      "  · open 8:00 to 20:00";
  });

  // ---------------------------------------------------------------- things he has built
  const built = {};
  const make = (key, fn) => { const [x, z] = BUILT_AT[key]; const g = group(x, z, 0); g.visible = false; fn(g); built[key] = g;
    lookable(g, () => PROJECT_NAMES[key] + ", built at his workshop"); return g; };
  let swingSeat = null;
  make("swing", (g) => {
    [-1.1, 1.1].forEach((x) => { const p = mesh(new THREE.BoxGeometry(0.14, 2.6, 0.14), wood, x, 1.3, 0, g); p.rotation.z = x > 0 ? -0.08 : 0.08; });
    mesh(new THREE.BoxGeometry(2.4, 0.14, 0.14), wood, 0, 2.6, 0, g);
    swingSeat = new THREE.Group(); swingSeat.position.y = 2.55; g.add(swingSeat);
    [-0.35, 0.35].forEach((x) => mesh(new THREE.BoxGeometry(0.03, 1.9, 0.03), mat("#c9b79a"), x, -0.95, 0, swingSeat));
    mesh(new THREE.BoxGeometry(0.9, 0.08, 0.35), mat("#c0392b"), 0, -1.9, 0, swingSeat);
  });
  let chimes = [];
  make("windchime", (g) => {
    g.position.y = at(WS.x, WS.z) + 2.6;
    mesh(new THREE.CylinderGeometry(0.18, 0.18, 0.04, 10), wood, 0, 0, 0, g);
    chimes = [0, 1, 2, 3].map((i) => { const c = new THREE.Group(); c.position.set(Math.cos(i * 1.57) * 0.12, -0.05, Math.sin(i * 1.57) * 0.12); g.add(c);
      mesh(new THREE.CylinderGeometry(0.025, 0.025, 0.4 + i * 0.08, 6), metal, 0, -0.25 - i * 0.04, 0, c); return c; });
  });
  // the gully is always there; the bridge appears once he has built it
  const gully = mesh(new THREE.BoxGeometry(3, 0.05, 14), basic("#3a1e12"), GULLY.x, at(GULLY.x, GULLY.z) + 0.03, GULLY.z);
  gully.rotation.y = 0.5; gully.receiveShadow = false; gully.castShadow = false;
  lookable(gully, () => "a deep gully on the way to the Big Crater" + (life.built && life.built.includes("bridge") ? ", with his bridge over it" : ""));
  make("bridge", (g) => {
    g.rotation.y = 0.5 + Math.PI / 2;
    for (let i = 0; i < 9; i++) mesh(new THREE.BoxGeometry(0.4, 0.1, 1.4), wood, -1.8 + i * 0.45, 0.35 + Math.sin(i / 8 * Math.PI) * 0.25, 0, g);
    [-0.75, 0.75].forEach((z) => mesh(new THREE.BoxGeometry(4.2, 0.06, 0.06), mat("#c9b79a"), 0, 1.0, z, g));
  });
  make("bench", (g) => {
    g.rotation.y = Math.PI * 1.2;
    mesh(new THREE.BoxGeometry(1.8, 0.1, 0.5), wood, 0, 0.55, 0, g);
    mesh(new THREE.BoxGeometry(1.8, 0.5, 0.08), wood, 0, 0.85, -0.25, g);
    [-0.8, 0.8].forEach((x) => mesh(new THREE.BoxGeometry(0.1, 0.55, 0.45), darkWood, x, 0.27, 0, g));
  });
  make("pip_house", (g) => {
    mesh(new THREE.BoxGeometry(0.9, 0.7, 0.9), mat("#6fa8c6"), 0, 0.35, 0, g);
    const r1 = mesh(new THREE.BoxGeometry(0.7, 0.06, 1.0), mat("#c05a32"), -0.25, 0.85, 0, g); r1.rotation.z = 0.6;
    const r2 = mesh(new THREE.BoxGeometry(0.7, 0.06, 1.0), mat("#c05a32"), 0.25, 0.85, 0, g); r2.rotation.z = -0.6;
    mesh(new THREE.CircleGeometry(0.18, 12), basic("#1d2a33"), 0, 0.4, 0.46, g);
  });
  let towerLight = null;
  make("radio_tower", (g) => {
    for (let i = 0; i < 6; i++) {
      const w = 1.4 - i * 0.2, y = i * 2;
      [[-1, -1], [1, -1], [1, 1], [-1, 1]].forEach(([sx, sz]) => mesh(new THREE.BoxGeometry(0.08, 2.05, 0.08), metal, sx * w / 2, y + 1, sz * w / 2, g));
      [0, Math.PI / 2].forEach((ry) => { const c = mesh(new THREE.BoxGeometry(w * 1.3, 0.05, 0.05), metal, 0, y + 1, 0, g); c.rotation.set(0, ry, 0.9); });
    }
    mesh(new THREE.CylinderGeometry(0.03, 0.03, 2, 6), metal, 0, 13, 0, g);
    towerLight = mesh(new THREE.SphereGeometry(0.16, 8, 6), basic("#ff4a5a"), 0, 14.1, 0, g);
    walls.push([BUILT_AT.radio_tower[0] - 0.9, BUILT_AT.radio_tower[0] + 0.9, BUILT_AT.radio_tower[1] - 0.9, BUILT_AT.radio_tower[1] + 0.9]);
  });
  make("sign", (g) => {
    g.rotation.y = 0.3;
    [-0.9, 0.9].forEach((x) => mesh(new THREE.BoxGeometry(0.1, 1.8, 0.1), wood, x, 0.9, 0, g));
    mesh(new THREE.PlaneGeometry(2.1, 0.8), sign("WELCOME  BOZO'S BASE", 2.1, 0.8, "#efe3c8", "#8e3c1f", "bold 44px sans-serif"), 0, 1.45, 0.06, g);
  });
  // a little pile of planks where a project is going up
  const site = group(0, 0, 0); site.visible = false;
  for (let i = 0; i < 5; i++) mesh(new THREE.BoxGeometry(1.6, 0.1, 0.25), wood, 0, 0.06 + i * 0.1, (i % 2) * 0.3 - 0.15, site);
  mesh(new THREE.BoxGeometry(0.4, 0.3, 0.3), mat("#b03a2e"), 1.1, 0.15, 0, site);
  lookable(site, () => life.building ? PROJECT_NAMES[life.building] + ", still being built" : "");

  // ---------------------------------------------------------------- market day
  const market = group(MARKET.x, MARKET.z, 0); market.visible = false;
  const TRADERS = [["Old Rattlecase", "#7a5c3a", "#d9b02b"], ["Madame Ohm", "#4d5d8a", "#7fd8ff"],
    ["Sprig", "#4f8a3a", "#b8e07a"], ["Grumbles", "#5b5b5b", "#e0455a"]];
  const traderBots = [];
  TRADERS.forEach(([name, body, awning], i) => {
    const a = (i - 1.5) * 0.7, x = Math.sin(a) * 6, z = Math.cos(a) * 3;
    const stall = new THREE.Group(); stall.position.set(x, 0, z); stall.rotation.y = a + Math.PI; market.add(stall);
    mesh(new THREE.BoxGeometry(2, 0.9, 0.8), darkWood, 0, 0.45, 0, stall);
    [-0.9, 0.9].forEach((sx) => mesh(new THREE.BoxGeometry(0.08, 2.2, 0.08), wood, sx, 1.1, -0.35, stall));
    const aw = mesh(new THREE.BoxGeometry(2.3, 0.08, 1.2), mat(awning), 0, 2.2, 0, stall); aw.rotation.x = -0.25;
    for (let k = 0; k < 3; k++) mesh(new THREE.BoxGeometry(0.25, 0.2, 0.25), mat(["#d9b02b", "#c0392b", "#6fa8ff"][(k + i) % 3]), -0.5 + k * 0.5, 1.0, 0, stall);
    const bot = new THREE.Group(); bot.position.set(0, 0, -0.9); stall.add(bot);
    mesh(new THREE.CylinderGeometry(0.35, 0.4, 1.1, 10), mat(body), 0, 0.7, 0, bot);
    mesh(new THREE.BoxGeometry(0.5, 0.4, 0.4), mat(body), 0, 1.45, 0, bot);
    mesh(new THREE.BoxGeometry(0.36, 0.1, 0.05), basic(awning), 0, 1.48, 0.21, bot);
    traderBots.push(bot);
    lookable(stall, () => name + "'s stall · market day" + (life.market ? ", open now" : ""));
  });

  // ---------------------------------------------------------------- the mail rocket
  const pad = mesh(new THREE.CylinderGeometry(1.6, 1.7, 0.12, 24), mat("#5a5f66", { metalness: 0.3 }), PAD.x, at(PAD.x, PAD.z) + 0.06, PAD.z);
  lookable(pad, () => "a little landing pad. now and then a mail rocket lands here, from somewhere far away");
  const rocket = group(PAD.x, PAD.z, 0); rocket.visible = false;
  mesh(new THREE.CylinderGeometry(0.35, 0.45, 2.2, 12), cream, 0, 1.4, 0, rocket);
  mesh(new THREE.ConeGeometry(0.35, 0.7, 12), mat("#c0392b"), 0, 2.85, 0, rocket);
  [0, 1, 2].forEach((k) => { const f = mesh(new THREE.BoxGeometry(0.06, 0.6, 0.5), mat("#c0392b"), 0, 0.5, 0, rocket);
    f.position.set(Math.cos(k * 2.09) * 0.45, 0.5, Math.sin(k * 2.09) * 0.45); f.rotation.y = -k * 2.09; });
  mesh(new THREE.CircleGeometry(0.14, 12), basic("#7fd8ff"), 0, 1.9, 0.36, rocket);
  lookable(rocket, () => "a mail rocket! it brought him something from somewhere far away");

  // ---------------------------------------------------------------- his beetle-bot
  const beetle = new THREE.Group(); beetle.visible = false; scene.add(beetle);
  mesh(new THREE.SphereGeometry(0.16, 10, 6, 0, Math.PI * 2, 0, Math.PI / 2), mat("#2f5d4a", { metalness: 0.6, roughness: 0.3 }), 0, 0.05, 0, beetle);
  mesh(new THREE.SphereGeometry(0.06, 6, 5), mat("#1b2b24"), 0, 0.07, 0.16, beetle);
  const beetleEyes = [-0.03, 0.03].map((x) => mesh(new THREE.SphereGeometry(0.015, 5, 4), basic("#c8ff8a"), x, 0.1, 0.21, beetle));
  beetle.scale.setScalar(1.6);
  lookable(beetle, () => life.beetle ? life.beetle.name + ", his beetle-bot · " + life.beetle.doing + " · " + life.beetle.happy : "");
  const beetlePos = new THREE.Vector3(0, 0, -8);

  // ---------------------------------------------------------------- far places
  const crater = group(FAR.crater[0], FAR.crater[1], 0);
  for (let i = 0; i < 26; i++) {
    const a = i / 26 * Math.PI * 2, r = 9 + Math.sin(i * 3.1) * 0.8;
    const rk = mesh(new THREE.DodecahedronGeometry(1.1 + (i % 3) * 0.4, 0), mat("#8e4a2a"), Math.cos(a) * r, 0.4, Math.sin(a) * r, crater);
    rk.rotation.set(i, i * 2, 0);
  }
  mesh(new THREE.CircleGeometry(8, 28), basic("#5e2a16"), 0, 0.05, 0, crater).rotation.x = -Math.PI / 2;
  lookable(crater, () => "the Big Crater, far out in the dunes");
  const caves = group(FAR.caves[0], FAR.caves[1], Math.PI * 0.35);
  mesh(new THREE.SphereGeometry(8, 16, 10, 0, Math.PI * 2, 0, Math.PI / 2), mat("#9a5232"), 0, -1, 0, caves).scale.set(1.4, 0.9, 1);
  const mouth = mesh(new THREE.CircleGeometry(1.8, 16, 0, Math.PI), basic("#140b08"), 0, 0.1, 7.6, caves);
  mouth.rotation.y = 0;
  lookable(caves, () => "the Whispering Caves: the wind whistles in them");
  const probe = group(FAR.probe[0], FAR.probe[1], 0.7);
  const hull = mesh(new THREE.CylinderGeometry(1.2, 1.4, 3.4, 14), metal, 0, 0.9, 0, probe); hull.rotation.z = 1.2;
  const pdish = new THREE.Group(); pdish.position.set(-1.2, 2.2, 0); probe.add(pdish);
  mesh(new THREE.SphereGeometry(1.3, 14, 8, 0, Math.PI * 2, 0, Math.PI / 3), mat("#d0d3d6", { side: THREE.DoubleSide, metalness: 0.4 }), 0, 0, 0, pdish).rotation.x = Math.PI;
  mesh(new THREE.BoxGeometry(3.6, 0.06, 1.2), mat("#2c3e66", { metalness: 0.3 }), 1.4, 0.3, 1.6, probe).rotation.y = 0.5;   // a broken panel
  lookable(probe, () => "an old crashed probe, half buried in the sand");
  walls.push([FAR.probe[0] - 2, FAR.probe[0] + 2, FAR.probe[1] - 2, FAR.probe[1] + 2]);

  // ---------------------------------------------------------------- his found day: bunting over the warehouse door
  const bunting = new THREE.Group(); bunting.visible = false; bunting.position.set(0, 7.6, -13.7); scene.add(bunting);
  for (let i = 0; i < 12; i++) {
    const f = mesh(new THREE.ConeGeometry(0.28, 0.6, 3), mat(["#e0455a", "#f2c94c", "#6fa8ff", "#7fe08a"][i % 4]), -4.4 + i * 0.8, -Math.sin(i / 11 * Math.PI) * 0.6, 0, bunting);
    f.rotation.x = Math.PI;
  }

  function show(state) {
    st = state;
    life = (state && state.life) || {};
    ws.visible = !!life.workshop_found;
    const b = life.built || [];
    Object.keys(built).forEach((k) => (built[k].visible = b.includes(k)));
    const cur = life.building;
    site.visible = !!cur;
    if (cur) {
      const [x, z] = cur === "windchime" ? [WS.x + 1.6, WS.z + 1.4] : BUILT_AT[cur];
      site.position.set(x + 1.2, at(x + 1.2, z), z + 0.8);
    }
    planks.visible = !!cur;
    market.visible = !!life.market;
    rocket.visible = !!life.mail_rocket;
    beetle.visible = !!(life.beetle && !life.beetle.away);
    bunting.visible = !!life.party;
  }

  function spotFor(action) {
    if (action === "explore") return FAR[life.exploring] ? FAR[life.exploring].map((v, i) => v + (i ? -10 : 8)) : MORE_SPOTS.explore;
    return MORE_SPOTS[action];
  }

  const tmp = new THREE.Vector3();
  function frame(t, dt, a, moving, bozo) {
    const working = a === "workshop" && !moving;
    hammy.rotation.z = working ? Math.sin(t * 1.3) * 0.5 : 0;
    hammyElbow.rotation.z = working ? -0.6 + Math.sin(t * 6) * 0.4 : -0.2;
    wsLight.intensity += ((ws.visible && (working || (st && st.night && a === "workshop")) ? 10 : 0) - wsLight.intensity) * Math.min(1, dt * 3);
    if (swingSeat) swingSeat.rotation.x = Math.sin(t * 1.1) * 0.12;
    chimes.forEach((c, i) => { c.rotation.x = Math.sin(t * 2 + i) * 0.15; c.rotation.z = Math.cos(t * 1.7 + i) * 0.15; });
    if (towerLight) towerLight.visible = Math.sin(t * 2.4) > 0;
    pdish.rotation.y = Math.sin(t * 0.05) * 0.3;
    traderBots.forEach((bot, i) => { bot.rotation.y = Math.sin(t * 0.6 + i) * 0.5; bot.position.y = Math.abs(Math.sin(t * 2 + i)) * 0.05; });
    if (rocket.visible) rocket.rotation.y += dt * 0.1;
    if (beetle.visible && bozo) {
      // it scuttles along a little behind and to the side of him
      tmp.set(bozo.position.x - Math.sin(bozo.rotation.y) * 1.1 + Math.cos(bozo.rotation.y) * 0.6, 0,
        bozo.position.z - Math.cos(bozo.rotation.y) * 1.1 - Math.sin(bozo.rotation.y) * 0.6);
      const d = tmp.distanceTo(beetlePos);
      if (d > 30) beetlePos.copy(tmp);
      beetlePos.lerp(tmp, Math.min(1, dt * (d > 1.5 ? 2.5 : 0.8)));
      const inside = beetlePos.x > -20 && beetlePos.x < 20 && beetlePos.z > -50 && beetlePos.z < -14;
      beetle.position.set(beetlePos.x, (inside ? 0.05 : at(beetlePos.x, beetlePos.z)) + 0.02, beetlePos.z);
      if (d > 0.05) beetle.rotation.y = Math.atan2(tmp.x - beetlePos.x, tmp.z - beetlePos.z);
      beetleEyes.forEach((e) => (e.visible = Math.sin(t * 1.3) > -0.9));
    }
  }

  function mini(mxy, g) {
    const box = (x, z, w, h, c) => { const [a, b] = mxy(x, z); g.fillStyle = c; g.fillRect(a - w / 2, b - h / 2, w, h); };
    if (ws.visible) box(WS.x, WS.z, 8, 7, "#7b6a5a");
    if (market.visible) box(MARKET.x, MARKET.z, 9, 5, "#d9b02b");
    box(PAD.x, PAD.z, 4, 4, rocket.visible ? "#e0455a" : "#5a5f66");
    (life.built || []).forEach((k) => { if (k !== "windchime" && k !== "bridge") box(BUILT_AT[k][0], BUILT_AT[k][1], 3, 3, "#c9b79a"); });
  }

  return { show, frame, spotFor, mini };
}
