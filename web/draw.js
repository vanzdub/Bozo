// Bozo's hand-drawn look: wobbly crayon strokes on rough paper.
// Everything is generated from a small JSON "spec" (see robot/drawing.py),
// seeded so the same memory always looks the same. No images are loaded.
"use strict";

function mulberry32(a) {
  return function () {
    a |= 0; a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

// ---------------------------------------------------------------- primitives
function crayon(ctx, pts, rnd, opt) {
  // draw a polyline 2-3 times with small jitter, like a crayon going over it again
  const passes = opt.passes || 2;
  const w = opt.wobble * opt.size * 0.02;
  ctx.lineCap = "round"; ctx.lineJoin = "round";
  ctx.strokeStyle = opt.color; ctx.lineWidth = opt.width || Math.max(1.5, opt.size * 0.018);
  for (let p = 0; p < passes; p++) {
    ctx.globalAlpha = p === 0 ? 0.9 : 0.45;
    ctx.beginPath();
    pts.forEach((q, i) => {
      const x = q[0] + (rnd() - 0.5) * w * 2, y = q[1] + (rnd() - 0.5) * w * 2;
      if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
    });
    if (opt.close) ctx.closePath();
    ctx.stroke();
  }
  ctx.globalAlpha = 1;
}

function fillScribble(ctx, pts, rnd, color, size, density) {
  // crayon fill: hatch strokes clipped to the shape
  ctx.save();
  ctx.beginPath();
  pts.forEach((q, i) => (i ? ctx.lineTo(q[0], q[1]) : ctx.moveTo(q[0], q[1])));
  ctx.closePath();
  ctx.clip();
  let minx = Infinity, maxx = -Infinity, miny = Infinity, maxy = -Infinity;
  pts.forEach((q) => { minx = Math.min(minx, q[0]); maxx = Math.max(maxx, q[0]); miny = Math.min(miny, q[1]); maxy = Math.max(maxy, q[1]); });
  ctx.strokeStyle = color; ctx.globalAlpha = 0.55; ctx.lineWidth = Math.max(2, size * 0.03);
  const step = Math.max(3, size * (0.05 / (density || 1)));
  const ang = (rnd() - 0.5) * 0.8;
  for (let d = -(maxy - miny) - (maxx - minx); d < (maxx - minx) + (maxy - miny); d += step) {
    ctx.beginPath();
    ctx.moveTo(minx + d, miny - 5);
    ctx.lineTo(minx + d + (maxy - miny) * Math.tan(ang) + (rnd() - 0.5) * step, maxy + 5);
    ctx.stroke();
  }
  ctx.restore();
  ctx.globalAlpha = 1;
}

function circle(cx, cy, r, n, rnd, wob) {
  const pts = [];
  n = n || 24;
  const start = rnd() * Math.PI * 2;
  for (let i = 0; i <= n + 1; i++) {
    const a = start + (i / n) * Math.PI * 2;
    const rr = r * (1 + (rnd() - 0.5) * 0.08 * wob);
    pts.push([cx + Math.cos(a) * rr, cy + Math.sin(a) * rr]);
  }
  return pts;
}

function poly(cx, cy, r, list) { return list.map((p) => [cx + p[0] * r, cy + p[1] * r]); }

// ---------------------------------------------------------------- shapes
// each shape draws itself centred at (x,y) with radius r
const SHAPES = {
  blob(c, x, y, r, rnd, o) { const p = circle(x, y, r * 0.8, 10, rnd, 3); fillScribble(c, p, rnd, o.color, r); crayon(c, p, rnd, o); },
  sun(c, x, y, r, rnd, o) {
    const p = circle(x, y, r * 0.45, 20, rnd, o.wobble); fillScribble(c, p, rnd, o.color, r); crayon(c, p, rnd, o);
    for (let i = 0; i < 9; i++) { const a = (i / 9) * Math.PI * 2; crayon(c, [[x + Math.cos(a) * r * 0.6, y + Math.sin(a) * r * 0.6], [x + Math.cos(a) * r * 0.95, y + Math.sin(a) * r * 0.95]], rnd, o); }
  },
  star(c, x, y, r, rnd, o) {
    const p = []; for (let i = 0; i <= 10; i++) { const a = -Math.PI / 2 + (i / 10) * Math.PI * 2, rr = i % 2 ? r * 0.4 : r * 0.9; p.push([x + Math.cos(a) * rr, y + Math.sin(a) * rr]); }
    fillScribble(c, p, rnd, o.color, r); crayon(c, p, rnd, o);
  },
  moon(c, x, y, r, rnd, o) {
    const p = []; for (let i = 0; i <= 16; i++) { const a = Math.PI * 0.3 + (i / 16) * Math.PI * 1.4; p.push([x + Math.cos(a) * r * 0.8, y + Math.sin(a) * r * 0.8]); }
    for (let i = 16; i >= 0; i--) { const a = Math.PI * 0.3 + (i / 16) * Math.PI * 1.4; p.push([x + r * 0.3 + Math.cos(a) * r * 0.6, y + Math.sin(a) * r * 0.6]); }
    fillScribble(c, p, rnd, o.color, r); crayon(c, p, rnd, o);
  },
  planet(c, x, y, r, rnd, o) {
    const p = circle(x, y, r * 0.6, 22, rnd, o.wobble); fillScribble(c, p, rnd, o.color, r); crayon(c, p, rnd, o);
    const ring = []; for (let i = 0; i <= 24; i++) { const a = (i / 24) * Math.PI * 2; ring.push([x + Math.cos(a) * r, y + Math.sin(a) * r * 0.25]); }
    crayon(c, ring, rnd, Object.assign({}, o, { color: "#6b5b4b" }));
  },
  spiral(c, x, y, r, rnd, o) { const p = []; for (let i = 0; i < 60; i++) { const a = i * 0.35, rr = (i / 60) * r; p.push([x + Math.cos(a) * rr, y + Math.sin(a) * rr]); } crayon(c, p, rnd, o); },
  rocket(c, x, y, r, rnd, o) {
    const b = poly(x, y, r, [[0, -1], [0.3, -0.5], [0.3, 0.6], [-0.3, 0.6], [-0.3, -0.5], [0, -1]]); fillScribble(c, b, rnd, o.color, r); crayon(c, b, rnd, o);
    crayon(c, poly(x, y, r, [[0.3, 0.3], [0.55, 0.8], [0.3, 0.6]]), rnd, o); crayon(c, poly(x, y, r, [[-0.3, 0.3], [-0.55, 0.8], [-0.3, 0.6]]), rnd, o);
    crayon(c, poly(x, y, r, [[-0.15, 0.65], [0, 1], [0.15, 0.65]]), rnd, Object.assign({}, o, { color: "#ec6a2e" }));
  },
  tree(c, x, y, r, rnd, o) {
    crayon(c, poly(x, y, r, [[-0.08, 1], [-0.06, 0.2], [0.06, 0.2], [0.08, 1]]), rnd, Object.assign({}, o, { color: "#7a4f2e" }));
    const top = circle(x, y - r * 0.2, r * 0.55, 14, rnd, 2.5); fillScribble(c, top, rnd, o.color, r); crayon(c, top, rnd, o);
  },
  flower(c, x, y, r, rnd, o) {
    crayon(c, [[x, y + r], [x + r * 0.05, y]], rnd, Object.assign({}, o, { color: "#4e9a46" }));
    for (let i = 0; i < 6; i++) { const a = (i / 6) * Math.PI * 2; const p = circle(x + Math.cos(a) * r * 0.32, y - r * 0.2 + Math.sin(a) * r * 0.32, r * 0.2, 10, rnd, 1); fillScribble(c, p, rnd, o.color, r * 0.5); crayon(c, p, rnd, o); }
    const m = circle(x, y - r * 0.2, r * 0.14, 10, rnd, 1); fillScribble(c, m, rnd, "#f2c94c", r * 0.5);
  },
  grass(c, x, y, r, rnd, o) { for (let i = -4; i <= 4; i++) crayon(c, [[x + i * r * 0.18, y + r * 0.6], [x + i * r * 0.2 + (rnd() - 0.5) * r * 0.3, y - r * 0.3]], rnd, o); },
  fruit(c, x, y, r, rnd, o) { const p = circle(x, y, r * 0.55, 18, rnd, o.wobble); fillScribble(c, p, rnd, o.color, r); crayon(c, p, rnd, o); crayon(c, [[x, y - r * 0.5], [x + r * 0.1, y - r * 0.8]], rnd, Object.assign({}, o, { color: "#5a3a1a" })); },
  animal(c, x, y, r, rnd, o) {
    // one body, many animals: features come from the spec (o.f), never from pictures
    const f = o.f || {}, dark = Object.assign({}, o, { color: "#3b2f28" });
    const legLen = f.legs === "long" ? 0.95 : 0.75, neck = f.neck || 0;
    const hx = x + r * (neck ? 0.62 : 0.7), hy = y - r * (0.3 + neck * 0.35);
    const body = []; for (let i = 0; i <= 20; i++) { const a = (i / 20) * Math.PI * 2; body.push([x + Math.cos(a) * r * 0.6, y + Math.sin(a) * r * (f.hump ? 0.36 : 0.32)]); }
    if (f.hump) { const hm = circle(x - r * 0.05, y - r * 0.3, r * 0.22, 10, rnd, 1); fillScribble(c, hm, rnd, o.color, r); crayon(c, hm, rnd, o); }
    [-0.4, -0.15, 0.2, 0.45].forEach((dx) => crayon(c, [[x + dx * r, y + r * 0.2], [x + dx * r + (rnd() - 0.5) * r * 0.1, y + r * legLen]], rnd, Object.assign({}, o, { width: Math.max(2, r * 0.06) })));
    fillScribble(c, body, rnd, f.wool ? "#f4f1ea" : o.color, r); crayon(c, body, rnd, o);
    if (f.wool) for (let i = 0; i < 7; i++) crayon(c, circle(x + (rnd() - 0.5) * r * 0.9, y + (rnd() - 0.5) * r * 0.4, r * 0.12, 8, rnd, 2), rnd, Object.assign({}, o, { color: "#bdb6a8" }));
    if (f.spots || f.patches) for (let i = 0; i < 5; i++) { const sp = circle(x + (rnd() - 0.5) * r * 0.8, y + (rnd() - 0.5) * r * 0.35, r * (f.patches ? 0.12 : 0.07), 8, rnd, 2); fillScribble(c, sp, rnd, "#4a3a2a", r * 0.3, 2); }
    if (f.stripes) for (let i = -2; i <= 2; i++) crayon(c, [[x + i * r * 0.2, y - r * 0.28], [x + i * r * 0.2 + r * 0.05, y + r * 0.28]], rnd, dark);
    if (neck) crayon(c, [[x + r * 0.45, y - r * 0.15], [hx - r * 0.05, hy + r * 0.15]], rnd, Object.assign({}, o, { width: Math.max(4, r * 0.16) }));
    if (f.mane) for (let i = 0; i < 4 + f.mane * 3; i++) { const a = (i / (4 + f.mane * 3)) * Math.PI * 2; crayon(c, [[hx + Math.cos(a) * r * 0.2, hy + Math.sin(a) * r * 0.2], [hx + Math.cos(a) * r * (0.28 + f.mane * 0.06), hy + Math.sin(a) * r * (0.28 + f.mane * 0.06)]], rnd, Object.assign({}, o, { color: "#8a5a26" })); }
    const head = circle(hx, hy, r * (f.trunk ? 0.3 : 0.24), 12, rnd, 1.5); fillScribble(c, head, rnd, o.color, r); crayon(c, head, rnd, o);
    if (f.ears === "floppy") [-0.12, 0.1].forEach((d) => crayon(c, [[hx + d * r, hy - r * 0.18], [hx + d * r - r * 0.06, hy + r * 0.12]], rnd, Object.assign({}, dark, { width: Math.max(3, r * 0.08) })));
    if (f.ears === "pointy") [-0.12, 0.12].forEach((d) => crayon(c, [[hx + d * r - r * 0.07, hy - r * 0.18], [hx + d * r, hy - r * 0.38], [hx + d * r + r * 0.07, hy - r * 0.18]], rnd, o));
    if (f.ears === "round") [-0.15, 0.15].forEach((d) => crayon(c, circle(hx + d * r, hy - r * 0.24, r * 0.08, 8, rnd, 1), rnd, o));
    if (f.ears === "long") [-0.08, 0.08].forEach((d) => crayon(c, [[hx + d * r, hy - r * 0.2], [hx + d * r * 1.5, hy - r * 0.62]], rnd, Object.assign({}, o, { width: Math.max(3, r * 0.08) })));
    if (f.ears === "big") { const e = circle(hx - r * 0.18, hy, r * 0.2, 10, rnd, 1.5); fillScribble(c, e, rnd, o.color, r * 0.6); crayon(c, e, rnd, dark); }
    if (f.trunk) crayon(c, [[hx + r * 0.22, hy + r * 0.05], [hx + r * 0.32, hy + r * 0.35], [hx + r * 0.26, hy + r * 0.6], [hx + r * 0.36, hy + r * 0.66]], rnd, Object.assign({}, o, { width: Math.max(4, r * 0.1) }));
    if (f.horns) [-0.1, 0.1].forEach((d) => crayon(c, [[hx + d * r, hy - r * 0.2], [hx + d * r * 1.8, hy - r * 0.4]], rnd, Object.assign({}, o, { color: "#d8cfbf" })));
    if (f.antlers) [-0.1, 0.1].forEach((d) => { crayon(c, [[hx + d * r, hy - r * 0.2], [hx + d * r * 2.5, hy - r * 0.55]], rnd, dark); crayon(c, [[hx + d * r * 1.7, hy - r * 0.38], [hx + d * r * 0.8, hy - r * 0.55]], rnd, dark); });
    if (f.nose) { const n = circle(hx + r * 0.22, hy + r * 0.04, r * (f.nose > 1 ? 0.09 : 0.05), 8, rnd, 1); fillScribble(c, n, rnd, f.nose > 1 ? "#d07a86" : "#222", r * 0.3, 2); }
    if (f.whiskers) [-0.05, 0.05].forEach((d) => crayon(c, [[hx + r * 0.18, hy + r * 0.06 + d * r], [hx + r * 0.45, hy + d * r * 2.5]], rnd, Object.assign({}, dark, { width: 1 })));
    const tail = f.tail || "plain";
    const tp = tail === "up" ? [[x - r * 0.58, y - r * 0.1], [x - r * 0.8, y - r * 0.5]] :
      tail === "curl" ? [[x - r * 0.58, y - r * 0.05], [x - r * 0.78, y - r * 0.25], [x - r * 0.7, y - r * 0.4], [x - r * 0.6, y - r * 0.3]] :
      tail === "long" ? [[x - r * 0.58, y - r * 0.05], [x - r * 0.95, y + r * 0.2], [x - r * 1.0, y + r * 0.35]] :
      [[x - r * 0.6, y - r * 0.05], [x - r * 0.9, y - r * 0.35]];
    crayon(c, tp, rnd, Object.assign({}, o, { width: tail === "bushy" ? Math.max(5, r * 0.14) : undefined }));
    c.fillStyle = "#222"; c.beginPath(); c.arc(hx + r * 0.08, hy - r * 0.05, Math.max(1.5, r * 0.04), 0, 7); c.fill();
  },
  bird(c, x, y, r, rnd, o) {
    const b = circle(x, y, r * 0.45, 14, rnd, 1.5); fillScribble(c, b, rnd, o.color, r); crayon(c, b, rnd, o);
    crayon(c, poly(x, y, r, [[0.4, -0.1], [0.75, 0], [0.4, 0.1]]), rnd, Object.assign({}, o, { color: "#e0a030" }));
    crayon(c, poly(x, y, r, [[-0.2, 0], [-0.1, -0.6], [0.2, -0.1]]), rnd, o);
    c.fillStyle = "#222"; c.beginPath(); c.arc(x + r * 0.2, y - r * 0.15, Math.max(1.5, r * 0.04), 0, 7); c.fill();
  },
  fish(c, x, y, r, rnd, o) {
    const p = []; for (let i = 0; i <= 20; i++) { const a = (i / 20) * Math.PI * 2; p.push([x + Math.cos(a) * r * 0.6, y + Math.sin(a) * r * 0.3]); }
    fillScribble(c, p, rnd, o.color, r); crayon(c, p, rnd, o);
    crayon(c, poly(x, y, r, [[-0.55, 0], [-0.95, -0.35], [-0.95, 0.35], [-0.55, 0]]), rnd, o);
    const f = o.f || {};
    if (f.fin) crayon(c, poly(x, y, r, [[-0.1, -0.28], [0.05, -0.65], [0.2, -0.28]]), rnd, o);
    if (f.spout) for (let i = -1; i <= 1; i++) crayon(c, [[x + r * 0.2, y - r * 0.3], [x + r * (0.2 + i * 0.18), y - r * 0.75]], rnd, Object.assign({}, o, { color: "#7fb0e0" }));
    c.fillStyle = "#222"; c.beginPath(); c.arc(x + r * 0.35, y - r * 0.05, Math.max(1.5, r * 0.035), 0, 7); c.fill();
  },
  wave(c, x, y, r, rnd, o) { for (let k = -1; k <= 1; k++) { const p = []; for (let i = 0; i <= 20; i++) { const t = i / 20; p.push([x - r + t * 2 * r, y + k * r * 0.35 + Math.sin(t * Math.PI * 3) * r * 0.12]); } crayon(c, p, rnd, o); } },
  rain(c, x, y, r, rnd, o) { SHAPES.cloud(c, x, y - r * 0.3, r * 0.8, rnd, Object.assign({}, o, { color: "#9aa3b0" })); for (let i = 0; i < 6; i++) { const dx = (rnd() - 0.5) * r * 1.2; crayon(c, [[x + dx, y + r * 0.1], [x + dx - r * 0.08, y + r * 0.45]], rnd, o); } },
  snow(c, x, y, r, rnd, o) { for (let i = 0; i < 3; i++) { const a = (i / 3) * Math.PI; crayon(c, [[x + Math.cos(a) * r * 0.7, y + Math.sin(a) * r * 0.7], [x - Math.cos(a) * r * 0.7, y - Math.sin(a) * r * 0.7]], rnd, Object.assign({}, o, { color: "#7fb0e0" })); } },
  cloud(c, x, y, r, rnd, o) { const p = []; [[-0.5, 0.1, 0.35], [-0.1, -0.15, 0.45], [0.4, 0.05, 0.35]].forEach((b) => p.push(...circle(x + b[0] * r, y + b[1] * r, b[2] * r, 10, rnd, 1).slice(0, 8))); fillScribble(c, p, rnd, o.color, r); crayon(c, p, rnd, Object.assign({}, o, { close: true })); },
  bolt(c, x, y, r, rnd, o) { const p = poly(x, y, r, [[0.1, -1], [-0.4, 0.1], [0, 0.1], [-0.2, 1], [0.45, -0.2], [0.05, -0.2], [0.3, -1]]); fillScribble(c, p, rnd, o.color, r); crayon(c, p, rnd, Object.assign({}, o, { close: true })); },
  mountain(c, x, y, r, rnd, o) { const p = poly(x, y, r, [[-1, 0.7], [-0.3, -0.6], [0.05, -0.1], [0.35, -0.8], [1, 0.7]]); fillScribble(c, p, rnd, o.color, r); crayon(c, p, rnd, o); },
  dune(c, x, y, r, rnd, o) { const p = []; for (let i = 0; i <= 20; i++) { const t = i / 20; p.push([x - r + 2 * r * t, y + r * 0.4 - Math.sin(t * Math.PI) * r * 0.6]); } fillScribble(c, p, rnd, o.color, r); crayon(c, p, rnd, o); },
  house(c, x, y, r, rnd, o) { const b = poly(x, y, r, [[-0.6, 0.7], [-0.6, -0.1], [0.6, -0.1], [0.6, 0.7]]); fillScribble(c, b, rnd, o.color, r); crayon(c, b, rnd, Object.assign({}, o, { close: true })); crayon(c, poly(x, y, r, [[-0.75, -0.05], [0, -0.75], [0.75, -0.05]]), rnd, o); crayon(c, poly(x, y, r, [[-0.12, 0.7], [-0.12, 0.3], [0.12, 0.3], [0.12, 0.7]]), rnd, Object.assign({}, o, { color: "#5a3a1a" })); },
  tower(c, x, y, r, rnd, o) { const b = poly(x, y, r, [[-0.3, 0.9], [-0.22, -0.6], [0.22, -0.6], [0.3, 0.9]]); fillScribble(c, b, rnd, o.color, r); crayon(c, b, rnd, o); crayon(c, poly(x, y, r, [[-0.3, -0.6], [0, -1], [0.3, -0.6]]), rnd, o); },
  bridge(c, x, y, r, rnd, o) { const p = []; for (let i = 0; i <= 16; i++) { const t = i / 16; p.push([x - r + 2 * r * t, y + r * 0.2 - Math.sin(t * Math.PI) * r * 0.5]); } crayon(c, p, rnd, o); crayon(c, [[x - r, y + r * 0.2], [x + r, y + r * 0.2]], rnd, o); },
  flag(c, x, y, r, rnd, o) { crayon(c, [[x - r * 0.5, y + r], [x - r * 0.5, y - r]], rnd, Object.assign({}, o, { color: "#5a3a1a" })); const f = poly(x, y, r, [[-0.5, -1], [0.7, -0.8], [0.6, -0.2], [-0.5, -0.3]]); fillScribble(c, f, rnd, o.color, r); crayon(c, f, rnd, Object.assign({}, o, { close: true })); },
  crown(c, x, y, r, rnd, o) { const p = poly(x, y, r, [[-0.7, 0.4], [-0.7, -0.4], [-0.35, 0], [0, -0.6], [0.35, 0], [0.7, -0.4], [0.7, 0.4]]); fillScribble(c, p, rnd, o.color, r); crayon(c, p, rnd, Object.assign({}, o, { close: true })); },
  note(c, x, y, r, rnd, o) { [[-0.3, 0.5], [0.4, 0.3]].forEach((n) => { const h = circle(x + n[0] * r, y + n[1] * r, r * 0.18, 10, rnd, 1); fillScribble(c, h, rnd, o.color, r * 0.4, 2); crayon(c, h, rnd, o); }); crayon(c, poly(x, y, r, [[-0.12, 0.5], [-0.12, -0.6], [0.58, -0.8], [0.58, 0.3]]), rnd, o); },
  guitar(c, x, y, r, rnd, o) { const b = circle(x - r * 0.15, y + r * 0.3, r * 0.45, 16, rnd, 1.5); fillScribble(c, b, rnd, o.color, r); crayon(c, b, rnd, o); crayon(c, [[x, y], [x + r * 0.7, y - r * 0.9]], rnd, Object.assign({}, o, { width: Math.max(3, r * 0.08), color: "#5a3a1a" })); crayon(c, circle(x - r * 0.15, y + r * 0.3, r * 0.12, 8, rnd, 1), rnd, Object.assign({}, o, { color: "#222" })); },
  piano(c, x, y, r, rnd, o) { const b = poly(x, y, r, [[-0.9, -0.3], [0.9, -0.3], [0.9, 0.4], [-0.9, 0.4]]); crayon(c, b, rnd, Object.assign({}, o, { close: true })); for (let i = -3; i <= 3; i++) crayon(c, [[x + i * r * 0.24, y - r * 0.3], [x + i * r * 0.24, y + r * 0.1]], rnd, Object.assign({}, o, { width: Math.max(2, r * 0.06) })); },
  drum(c, x, y, r, rnd, o) { const p = poly(x, y, r, [[-0.6, -0.3], [0.6, -0.3], [0.6, 0.5], [-0.6, 0.5]]); fillScribble(c, p, rnd, o.color, r); crayon(c, p, rnd, Object.assign({}, o, { close: true })); crayon(c, [[x - r * 0.2, y - r * 0.9], [x + r * 0.1, y - r * 0.35]], rnd, Object.assign({}, o, { color: "#5a3a1a" })); },
  book(c, x, y, r, rnd, o) { const p = poly(x, y, r, [[-0.8, -0.5], [0, -0.35], [0.8, -0.5], [0.8, 0.5], [0, 0.65], [-0.8, 0.5]]); fillScribble(c, p, rnd, o.color, r); crayon(c, p, rnd, Object.assign({}, o, { close: true })); crayon(c, [[x, y - r * 0.35], [x, y + r * 0.65]], rnd, o); },
  car(c, x, y, r, rnd, o) { const b = poly(x, y, r, [[-0.9, 0.3], [-0.9, -0.05], [-0.4, -0.1], [-0.25, -0.45], [0.35, -0.45], [0.55, -0.1], [0.9, 0], [0.9, 0.3]]); fillScribble(c, b, rnd, o.color, r); crayon(c, b, rnd, Object.assign({}, o, { close: true })); [-0.5, 0.5].forEach((dx) => { const w = circle(x + dx * r, y + r * 0.35, r * 0.17, 10, rnd, 1); fillScribble(c, w, rnd, "#333", r * 0.4, 2); }); },
  boat(c, x, y, r, rnd, o) { const h = poly(x, y, r, [[-0.9, 0.1], [0.9, 0.1], [0.6, 0.5], [-0.6, 0.5]]); fillScribble(c, h, rnd, o.color, r); crayon(c, h, rnd, Object.assign({}, o, { close: true })); crayon(c, [[x, y + r * 0.1], [x, y - r * 0.9]], rnd, o); crayon(c, poly(x, y, r, [[0, -0.85], [0.6, 0], [0, 0]]), rnd, o); },
  robot(c, x, y, r, rnd, o) { const b = poly(x, y, r, [[-0.4, -0.1], [0.4, -0.1], [0.4, 0.7], [-0.4, 0.7]]); fillScribble(c, b, rnd, o.color, r); crayon(c, b, rnd, Object.assign({}, o, { close: true })); const h = poly(x, y, r, [[-0.3, -0.6], [0.3, -0.6], [0.3, -0.15], [-0.3, -0.15]]); crayon(c, h, rnd, Object.assign({}, o, { close: true })); crayon(c, [[x, y - r * 0.6], [x, y - r * 0.9]], rnd, o); },
  screen(c, x, y, r, rnd, o) { const p = poly(x, y, r, [[-0.8, -0.55], [0.8, -0.55], [0.8, 0.4], [-0.8, 0.4]]); fillScribble(c, p, rnd, o.color, r); crayon(c, p, rnd, Object.assign({}, o, { close: true })); crayon(c, [[x - r * 0.3, y + r * 0.7], [x + r * 0.3, y + r * 0.7]], rnd, o); },
  gear(c, x, y, r, rnd, o) { const p = []; for (let i = 0; i <= 32; i++) { const a = (i / 32) * Math.PI * 2, rr = (Math.floor(i / 2) % 2 ? 0.55 : 0.75) * r; p.push([x + Math.cos(a) * rr, y + Math.sin(a) * rr]); } fillScribble(c, p, rnd, o.color, r); crayon(c, p, rnd, o); crayon(c, circle(x, y, r * 0.2, 10, rnd, 1), rnd, o); },
  flame(c, x, y, r, rnd, o) { const p = poly(x, y, r, [[0, -1], [0.45, -0.1], [0.4, 0.5], [0, 0.75], [-0.4, 0.5], [-0.45, -0.1], [-0.1, -0.4]]); fillScribble(c, p, rnd, o.color, r); crayon(c, p, rnd, Object.assign({}, o, { close: true })); },
  bowl(c, x, y, r, rnd, o) { const p = []; for (let i = 0; i <= 16; i++) { const a = (i / 16) * Math.PI; p.push([x + Math.cos(a) * r * 0.8, y + Math.sin(a) * r * 0.6]); } fillScribble(c, p, rnd, o.color, r); crayon(c, p, rnd, Object.assign({}, o, { close: true })); for (let i = 0; i < 3; i++) crayon(c, [[x + (i - 1) * r * 0.3, y - r * 0.15], [x + (i - 1) * r * 0.3 + r * 0.1, y - r * 0.6]], rnd, Object.assign({}, o, { color: "#aaa" })); },
  heart(c, x, y, r, rnd, o) { const p = []; for (let i = 0; i <= 30; i++) { const t = (i / 30) * Math.PI * 2; p.push([x + r * 0.05 * 16 * Math.pow(Math.sin(t), 3) * 0.8, y - r * 0.05 * (13 * Math.cos(t) - 5 * Math.cos(2 * t) - 2 * Math.cos(3 * t) - Math.cos(4 * t)) * 0.8]); } fillScribble(c, p, rnd, o.color, r); crayon(c, p, rnd, o); },
  ball(c, x, y, r, rnd, o) { const p = circle(x, y, r * 0.55, 18, rnd, 1); crayon(c, p, rnd, Object.assign({}, o, { color: "#333" })); crayon(c, poly(x, y, r, [[-0.2, -0.1], [0, -0.3], [0.2, -0.1], [0.12, 0.15], [-0.12, 0.15], [-0.2, -0.1]]), rnd, Object.assign({}, o, { color: "#333" })); },
  brush(c, x, y, r, rnd, o) { crayon(c, [[x - r * 0.7, y + r * 0.7], [x + r * 0.3, y - r * 0.3]], rnd, Object.assign({}, o, { color: "#8a5a36", width: Math.max(3, r * 0.08) })); const t = circle(x + r * 0.45, y - r * 0.45, r * 0.18, 8, rnd, 2); fillScribble(c, t, rnd, o.color, r * 0.5); },
  person(c, x, y, r, rnd, o) {
    // always a crude symbolic stick figure, never a likeness: a pose and a prop, nothing more
    const pose = (o.f && o.f.pose) || "stand", w = Object.assign({}, o, { width: Math.max(3, r * 0.07) });
    const head = [x, y - r * 0.62], neck = [x, y - r * 0.42], hip = [x, y + r * 0.25];
    const lean = pose === "dance" || pose === "singdance" ? r * 0.08 : pose === "run" ? r * 0.12 : 0;
    const hd = circle(head[0] + lean, head[1], r * 0.17, 12, rnd, 1.5);
    fillScribble(c, hd, rnd, "#f1e6d2", r * 0.5); crayon(c, hd, rnd, w);
    crayon(c, [[neck[0] + lean, neck[1]], hip], rnd, w);
    const arms = {
      stand: [[-0.32, 0.05], [0.32, 0.05]], wave: [[-0.32, 0.05], [0.38, -0.45]],
      sing: [[-0.35, -0.1], [0.22, -0.32]], dance: [[-0.4, -0.45], [0.42, -0.05]],
      singdance: [[-0.45, -0.42], [0.22, -0.32]], run: [[-0.35, 0.1], [0.35, -0.25]],
    }[pose] || [[-0.32, 0.05], [0.32, 0.05]];
    const sh = [x + lean, y - r * 0.32];
    arms.forEach((a) => crayon(c, [sh, [sh[0] + a[0] * r * 0.5, sh[1] + (a[1] * 0.5 + 0.1) * r], [sh[0] + a[0] * r, sh[1] + a[1] * r]], rnd, w));
    const legs = pose === "dance" || pose === "singdance" ? [[-0.05, 0.75, -0.32, 0.6], [0.3, 0.4, 0.55, 0.42]] :
      pose === "run" ? [[-0.25, 0.55, -0.45, 0.6], [0.2, 0.5, 0.15, 0.75]] : [[-0.12, 0.55, -0.22, 0.75], [0.12, 0.55, 0.22, 0.75]];
    legs.forEach((l) => crayon(c, [hip, [x + l[0] * r, y + l[1] * r], [x + l[2] * r, y + l[3] * r]], rnd, w));
    if (o.f && o.f.mic) {   // a hand-held microphone
      const hx = sh[0] + arms[1][0] * r, hy = sh[1] + arms[1][1] * r;
      crayon(c, [[hx + r * 0.04, hy + r * 0.1], [hx - r * 0.1, hy - r * 0.2]], rnd, Object.assign({}, o, { color: "#444", width: Math.max(4, r * 0.08) }));
      const m = circle(hx - r * 0.13, hy - r * 0.27, r * 0.1, 10, rnd, 1); fillScribble(c, m, rnd, "#777", r * 0.3, 2); crayon(c, m, rnd, Object.assign({}, o, { color: "#333" }));
    }
  },
  mic(c, x, y, r, rnd, o) {
    crayon(c, [[x, y - r * 0.1], [x, y + r * 0.7]], rnd, Object.assign({}, o, { width: Math.max(3, r * 0.08) }));
    const m = circle(x, y - r * 0.3, r * 0.22, 12, rnd, 1); fillScribble(c, m, rnd, o.color, r); crayon(c, m, rnd, o);
  },
  pizza(c, x, y, r, rnd, o) {
    const p = circle(x, y, r * 0.6, 20, rnd, 1); fillScribble(c, p, rnd, o.color, r); crayon(c, p, rnd, Object.assign({}, o, { color: "#b0702a" }));
    for (let i = 0; i < 3; i++) { const a = (i / 3) * Math.PI * 2 + 0.3; crayon(c, [[x, y], [x + Math.cos(a) * r * 0.6, y + Math.sin(a) * r * 0.6]], rnd, Object.assign({}, o, { color: "#b0702a" })); }
    for (let i = 0; i < 6; i++) { const a = rnd() * 7, d = r * (0.15 + rnd() * 0.35); const s = circle(x + Math.cos(a) * d, y + Math.sin(a) * d, r * 0.07, 8, rnd, 1); fillScribble(c, s, rnd, "#c0392b", r * 0.3, 2); }
  },
  atom(c, x, y, r, rnd, o) { for (let i = 0; i < 3; i++) { const p = []; const rot = (i / 3) * Math.PI; for (let k = 0; k <= 24; k++) { const a = (k / 24) * Math.PI * 2; const px = Math.cos(a) * r * 0.8, py = Math.sin(a) * r * 0.28; p.push([x + px * Math.cos(rot) - py * Math.sin(rot), y + px * Math.sin(rot) + py * Math.cos(rot)]); } crayon(c, p, rnd, o); } const n = circle(x, y, r * 0.1, 8, rnd, 1); fillScribble(c, n, rnd, "#d8443a", r * 0.3, 2); },
  digits(c, x, y, r, rnd, o) { c.save(); c.fillStyle = o.color; c.font = Math.round(r * 0.7) + "px 'Comic Sans MS', 'Chalkboard SE', cursive"; c.textAlign = "center"; c.textBaseline = "middle"; c.rotate(0); c.fillText(o.txt || ["1 2 3", "π", "7+5", "∞"][Math.floor(rnd() * 4)], x, y); c.restore(); },
  clock(c, x, y, r, rnd, o) { const p = circle(x, y, r * 0.6, 20, rnd, 1); fillScribble(c, p, rnd, o.color, r, 0.6); crayon(c, p, rnd, Object.assign({}, o, { color: "#333" })); crayon(c, [[x, y], [x, y - r * 0.4]], rnd, Object.assign({}, o, { color: "#333" })); crayon(c, [[x, y], [x + r * 0.3, y + r * 0.1]], rnd, Object.assign({}, o, { color: "#333" })); },
  coin(c, x, y, r, rnd, o) { const p = circle(x, y, r * 0.5, 16, rnd, 1); fillScribble(c, p, rnd, o.color, r); crayon(c, p, rnd, o); crayon(c, circle(x, y, r * 0.3, 12, rnd, 1), rnd, o); },
  bug(c, x, y, r, rnd, o) { const b = circle(x, y, r * 0.35, 12, rnd, 1); fillScribble(c, b, rnd, o.color, r); crayon(c, b, rnd, o); for (let i = -1; i <= 1; i++) { crayon(c, [[x - r * 0.3, y + i * r * 0.2], [x - r * 0.7, y + i * r * 0.35]], rnd, o); crayon(c, [[x + r * 0.3, y + i * r * 0.2], [x + r * 0.7, y + i * r * 0.35]], rnd, o); } },
  snake(c, x, y, r, rnd, o) { const p = []; for (let i = 0; i <= 30; i++) { const t = i / 30; p.push([x - r + 2 * r * t, y + Math.sin(t * Math.PI * 3) * r * 0.3]); } crayon(c, p, rnd, Object.assign({}, o, { width: Math.max(4, r * 0.12) })); },
  frog(c, x, y, r, rnd, o) { const b = circle(x, y, r * 0.5, 14, rnd, 2); fillScribble(c, b, rnd, o.color, r); crayon(c, b, rnd, o); [-0.25, 0.25].forEach((d) => crayon(c, circle(x + d * r, y - r * 0.45, r * 0.12, 8, rnd, 1), rnd, o)); },
};

// ---------------------------------------------------------------- details
// The more he knows, the more little things he adds: windows, faces, scales,
// leaves. Each detail needs a minimum drawing skill (spec.skill, the skill he
// had when he drew it), so early pictures stay bare and later ones get busier.
// Details still go through the wobbly crayon, so he never draws "too well".
// They use their own random stream, so the base picture never moves.
function darker(hex, k) {
  const m = /^#?([0-9a-f]{6})$/i.exec(hex || ""); if (!m) return "#3b2f28";
  const n = parseInt(m[1], 16), f = 1 - (k || 0.35);
  const ch = (v) => Math.max(0, Math.min(255, Math.round(v * f))).toString(16).padStart(2, "0");
  return "#" + ch(n >> 16) + ch((n >> 8) & 255) + ch(n & 255);
}
function dot(c, x, y, r, color) { c.fillStyle = color; c.beginPath(); c.arc(x, y, Math.max(1.2, r), 0, 7); c.fill(); }
function arc(cx, cy, r, a0, a1, n) { const p = []; n = n || 8; for (let i = 0; i <= n; i++) { const a = a0 + (a1 - a0) * i / n; p.push([cx + Math.cos(a) * r, cy + Math.sin(a) * r]); } return p; }
function smile(c, x, y, r, rnd, o, color) { crayon(c, arc(x, y, r, 0.35, Math.PI - 0.35, 6), rnd, Object.assign({}, o, { color: color || "#3b2f28", passes: 1, width: Math.max(1.5, r * 0.25) })); }
function tuft(c, x, y, r, rnd, o) { for (let i = -2; i <= 2; i++) crayon(c, [[x + i * r * 0.18, y], [x + i * r * 0.3 + (rnd() - 0.5) * r * 0.2, y - r * (0.6 + rnd() * 0.4)]], rnd, Object.assign({}, o, { color: "#4e8a3e", passes: 1, width: Math.max(1.5, r * 0.08) })); }
function puff(c, x, y, r, rnd, o, color) { const p = circle(x, y, r, 10, rnd, 1.5); fillScribble(c, p, rnd, color || "#d6d3cc", r * 2); crayon(c, p, rnd, Object.assign({}, o, { color: "#9a958c", passes: 1 })); }

// each entry: [[minimum skill, fn(c, x, y, r, rnd, o)], ...]
const DETAILS = {
  sun: [[0.25, (c, x, y, r, rnd, o) => { dot(c, x - r * 0.14, y - r * 0.08, r * 0.04, "#7a4a1a"); dot(c, x + r * 0.14, y - r * 0.08, r * 0.04, "#7a4a1a"); smile(c, x, y + r * 0.02, r * 0.18, rnd, o, "#7a4a1a"); }],
        [0.55, (c, x, y, r, rnd, o) => { for (let i = 0; i < 9; i++) { const a = ((i + 0.5) / 9) * Math.PI * 2; crayon(c, [[x + Math.cos(a) * r * 0.58, y + Math.sin(a) * r * 0.58], [x + Math.cos(a) * r * 0.75, y + Math.sin(a) * r * 0.75]], rnd, Object.assign({}, o, { passes: 1 })); } }]],
  star: [[0.4, (c, x, y, r, rnd, o) => { [[-1, -1], [1, -1], [1, 1], [-1, 1]].forEach((d) => crayon(c, [[x + d[0] * r * 0.75, y + d[1] * r * 0.75], [x + d[0] * r * 0.95, y + d[1] * r * 0.95]], rnd, Object.assign({}, o, { passes: 1 }))); }]],
  moon: [[0.25, (c, x, y, r, rnd, o) => { [[-0.45, -0.25, 0.1], [-0.55, 0.25, 0.07]].forEach((k) => crayon(c, circle(x + k[0] * r, y + k[1] * r, k[2] * r, 8, rnd, 1), rnd, Object.assign({}, o, { color: darker(o.color, 0.3), passes: 1 }))); }],
         [0.55, (c, x, y, r, rnd, o) => { crayon(c, arc(x - r * 0.5, y - r * 0.02, r * 0.08, 0.2, Math.PI - 0.2, 5), rnd, Object.assign({}, o, { color: "#5a5040", passes: 1 })); }]],
  planet: [[0.25, (c, x, y, r, rnd, o) => { crayon(c, [[x - r * 0.55, y - r * 0.15], [x, y - r * 0.2], [x + r * 0.55, y - r * 0.12]], rnd, Object.assign({}, o, { color: darker(o.color, 0.3), passes: 1, width: Math.max(2, r * 0.06) })); }],
           [0.4, (c, x, y, r, rnd, o) => { [[-0.2, 0.25, 0.08], [0.25, 0.3, 0.06], [0.15, -0.38, 0.05]].forEach((k) => crayon(c, circle(x + k[0] * r, y + k[1] * r, k[2] * r, 8, rnd, 1), rnd, Object.assign({}, o, { color: darker(o.color, 0.4), passes: 1 }))); }]],
  rocket: [[0.25, (c, x, y, r, rnd, o) => { const w = circle(x, y - r * 0.35, r * 0.13, 10, rnd, 1); fillScribble(c, w, rnd, "#7fb0e0", r * 0.4, 2); crayon(c, w, rnd, Object.assign({}, o, { color: "#4a5866", passes: 1 })); }],
           [0.4, (c, x, y, r, rnd, o) => { crayon(c, [[x - r * 0.3, y + r * 0.05], [x + r * 0.3, y + r * 0.05]], rnd, Object.assign({}, o, { color: "#d8443a", passes: 1, width: Math.max(2, r * 0.07) })); }],
           [0.55, (c, x, y, r, rnd, o) => { puff(c, x - r * 0.15, y + r * 1.15, r * 0.14, rnd, o); puff(c, x + r * 0.15, y + r * 1.25, r * 0.11, rnd, o); }]],
  tree: [[0.25, (c, x, y, r, rnd, o) => { for (let i = 0; i < 4; i++) crayon(c, arc(x + (rnd() - 0.5) * r * 0.6, y - r * 0.2 + (rnd() - 0.5) * r * 0.5, r * 0.1, 0.3, Math.PI - 0.3, 5), rnd, Object.assign({}, o, { color: darker(o.color, 0.35), passes: 1 })); }],
         [0.4, (c, x, y, r, rnd, o) => { for (let i = 0; i < 3; i++) { const p = circle(x + (rnd() - 0.5) * r * 0.7, y - r * 0.2 + (rnd() - 0.5) * r * 0.55, r * 0.06, 8, rnd, 1); fillScribble(c, p, rnd, "#d8443a", r * 0.2, 2); } }],
         [0.55, (c, x, y, r, rnd, o) => { crayon(c, arc(x, y + r * 0.55, r * 0.04, 0, Math.PI * 2, 6), rnd, Object.assign({}, o, { color: "#4a2f1a", passes: 1 })); tuft(c, x - r * 0.25, y + r, r * 0.25, rnd, o); }]],
  flower: [[0.25, (c, x, y, r, rnd, o) => { const l = poly(x, y, r, [[0.03, 0.6], [0.25, 0.42], [0.3, 0.5], [0.03, 0.62]]); fillScribble(c, l, rnd, "#5aa64b", r * 0.4, 2); crayon(c, l, rnd, Object.assign({}, o, { color: "#3e7a34", passes: 1 })); }],
           [0.4, (c, x, y, r, rnd, o) => { const l = poly(x, y, r, [[0.02, 0.78], [-0.22, 0.6], [-0.28, 0.68], [0.02, 0.8]]); fillScribble(c, l, rnd, "#5aa64b", r * 0.4, 2); crayon(c, l, rnd, Object.assign({}, o, { color: "#3e7a34", passes: 1 })); for (let i = 0; i < 3; i++) dot(c, x + (rnd() - 0.5) * r * 0.12, y - r * 0.2 + (rnd() - 0.5) * r * 0.12, r * 0.02, "#8a5a1a"); }],
           [0.55, (c, x, y, r, rnd, o) => tuft(c, x, y + r, r * 0.25, rnd, o)]],
  grass: [[0.4, (c, x, y, r, rnd, o) => { for (let i = 0; i < 3; i++) dot(c, x + (rnd() - 0.5) * r * 1.4, y - r * 0.1 + rnd() * r * 0.3, r * 0.05, ["#f2c94c", "#ea7fb0", "#f4f1ea"][i]); }]],
  fruit: [[0.25, (c, x, y, r, rnd, o) => { const l = poly(x, y, r, [[0.06, -0.62], [0.35, -0.8], [0.3, -0.6], [0.06, -0.6]]); fillScribble(c, l, rnd, "#5aa64b", r * 0.4, 2); crayon(c, l, rnd, Object.assign({}, o, { color: "#3e7a34", passes: 1 })); }],
          [0.4, (c, x, y, r, rnd, o) => crayon(c, arc(x - r * 0.18, y - r * 0.18, r * 0.2, Math.PI * 1.05, Math.PI * 1.45, 4), rnd, Object.assign({}, o, { color: "#fff6e0", passes: 1, width: Math.max(2, r * 0.06) }))]],
  animal: [[0.25, (c, x, y, r, rnd, o) => { const h = animalHead(x, y, r, o.f); smile(c, h[0] + r * 0.12, h[1] + r * 0.06, r * 0.07, rnd, o); }],
           [0.4, (c, x, y, r, rnd, o) => { const h = animalHead(x, y, r, o.f); dot(c, h[0] + r * 0.09, h[1] - r * 0.065, r * 0.013, "#fff"); c.save(); c.globalAlpha = 0.35; dot(c, h[0] + r * 0.02, h[1] + r * 0.08, r * 0.05, "#e0455a"); c.restore();
             const legLen = o.f && o.f.legs === "long" ? 0.95 : 0.75; [-0.4, -0.15, 0.2, 0.45].forEach((dx) => crayon(c, [[x + dx * r - r * 0.04, y + r * legLen], [x + dx * r + r * 0.06, y + r * legLen]], rnd, Object.assign({}, o, { color: "#3b2f28", passes: 1, width: Math.max(2, r * 0.06) }))); }],
           [0.55, (c, x, y, r, rnd, o) => tuft(c, x + r * 0.05, y + r * ((o.f && o.f.legs === "long") ? 0.95 : 0.75), r * 0.22, rnd, o)]],
  bird: [[0.25, (c, x, y, r, rnd, o) => { for (let i = 0; i < 2; i++) crayon(c, [[x - r * 0.15 + i * r * 0.08, y - r * 0.05], [x - r * 0.05 + i * r * 0.08, y - r * 0.35]], rnd, Object.assign({}, o, { color: darker(o.color, 0.35), passes: 1 })); }],
         [0.4, (c, x, y, r, rnd, o) => { [-0.08, 0.1].forEach((d) => crayon(c, [[x + d * r, y + r * 0.42], [x + d * r, y + r * 0.62], [x + d * r + r * 0.1, y + r * 0.65]], rnd, Object.assign({}, o, { color: "#e0a030", passes: 1 }))); }],
         [0.55, (c, x, y, r, rnd, o) => { [-0.2, 0, 0.2].forEach((d) => crayon(c, [[x - r * 0.42, y], [x - r * 0.72, y + d * r]], rnd, Object.assign({}, o, { passes: 1 }))); }]],
  fish: [[0.25, (c, x, y, r, rnd, o) => crayon(c, arc(x + r * 0.15, y, r * 0.2, -Math.PI * 0.4, Math.PI * 0.4, 5), rnd, Object.assign({}, o, { color: darker(o.color, 0.35), passes: 1 }))],
         [0.4, (c, x, y, r, rnd, o) => { for (let i = 0; i < 3; i++) for (let k = -1; k <= 1; k += 2) crayon(c, arc(x - r * 0.15 - i * r * 0.13, y + k * r * 0.08, r * 0.06, Math.PI * 0.5, Math.PI * 1.5, 4), rnd, Object.assign({}, o, { color: darker(o.color, 0.3), passes: 1 })); }],
         [0.55, (c, x, y, r, rnd, o) => { [[0.7, -0.3, 0.05], [0.8, -0.5, 0.035], [0.75, -0.68, 0.025]].forEach((k) => crayon(c, circle(x + k[0] * r, y + k[1] * r, k[2] * r * 1.5, 8, rnd, 1), rnd, Object.assign({}, o, { color: "#7fb0e0", passes: 1 }))); }]],
  wave: [[0.4, (c, x, y, r, rnd, o) => { for (let i = 0; i < 3; i++) crayon(c, arc(x - r * 0.6 + i * r * 0.6, y - r * 0.42, r * 0.08, Math.PI, Math.PI * 2.2, 6), rnd, Object.assign({}, o, { color: "#e8f1fb", passes: 1 })); }]],
  rain: [[0.4, (c, x, y, r, rnd, o) => crayon(c, arc(x, y + r * 0.75, r * 0.5, 0, Math.PI * 2, 14).map((q) => [q[0], y + r * 0.75 + (q[1] - y - r * 0.75) * 0.2]), rnd, Object.assign({}, o, { passes: 1 }))]],
  snow: [[0.25, (c, x, y, r, rnd, o) => { for (let i = 0; i < 6; i++) { const a = (i / 6) * Math.PI * 2, px = x + Math.cos(a) * r * 0.45, py = y + Math.sin(a) * r * 0.45; crayon(c, [[px, py], [px + Math.cos(a + 0.7) * r * 0.15, py + Math.sin(a + 0.7) * r * 0.15]], rnd, Object.assign({}, o, { color: "#7fb0e0", passes: 1 })); crayon(c, [[px, py], [px + Math.cos(a - 0.7) * r * 0.15, py + Math.sin(a - 0.7) * r * 0.15]], rnd, Object.assign({}, o, { color: "#7fb0e0", passes: 1 })); } }]],
  cloud: [[0.4, (c, x, y, r, rnd, o) => crayon(c, arc(x - r * 0.1, y - r * 0.05, r * 0.2, Math.PI * 0.9, Math.PI * 1.9, 6), rnd, Object.assign({}, o, { color: darker(o.color, 0.2), passes: 1 }))]],
  bolt: [[0.4, (c, x, y, r, rnd, o) => { [[-0.6, -0.3], [0.6, 0.2], [-0.5, 0.5]].forEach((d) => crayon(c, [[x + d[0] * r, y + d[1] * r], [x + d[0] * r * 1.3, y + d[1] * r * 1.3]], rnd, Object.assign({}, o, { passes: 1 }))); }]],
  mountain: [[0.25, (c, x, y, r, rnd, o) => { const p = poly(x, y, r, [[0.35, -0.8], [0.18, -0.42], [0.3, -0.48], [0.38, -0.4], [0.5, -0.45]]); fillScribble(c, p, rnd, "#f4f1ea", r * 0.4, 2); crayon(c, p, rnd, Object.assign({}, o, { color: "#c8cdd6", passes: 1 })); }],
             [0.4, (c, x, y, r, rnd, o) => { [[-0.3, -0.6, -0.5, -0.2], [0.35, -0.8, 0.55, -0.3]].forEach((k) => crayon(c, [[x + k[0] * r, y + k[1] * r], [x + k[2] * r, y + k[3] * r]], rnd, Object.assign({}, o, { color: darker(o.color, 0.3), passes: 1 }))); }],
             [0.55, (c, x, y, r, rnd, o) => { [-0.75, 0.8].forEach((d) => { const t = poly(x + d * r, y + r * 0.55, r * 0.15, [[-0.6, 0.6], [0, -1], [0.6, 0.6]]); fillScribble(c, t, rnd, "#3e7a34", r * 0.3, 2); crayon(c, t, rnd, Object.assign({}, o, { color: "#2f5f2a", passes: 1, close: true })); }); }]],
  dune: [[0.25, (c, x, y, r, rnd, o) => { for (let i = 0; i < 3; i++) crayon(c, arc(x - r * 0.4 + i * r * 0.35, y + r * 0.1 + i * r * 0.04, r * 0.15, Math.PI * 1.1, Math.PI * 1.9, 5), rnd, Object.assign({}, o, { color: darker(o.color, 0.25), passes: 1 })); }]],
  house: [[0.25, (c, x, y, r, rnd, o) => { [-0.36, 0.36].forEach((d) => { const w = poly(x + d * r, y + r * 0.15, r * 0.12, [[-1, -1], [1, -1], [1, 1], [-1, 1]]); fillScribble(c, w, rnd, "#f2e6a0", r * 0.3, 2); crayon(c, w, rnd, Object.assign({}, o, { color: "#5a3a1a", passes: 1, close: true })); crayon(c, [[x + d * r, y + r * 0.03], [x + d * r, y + r * 0.27]], rnd, Object.assign({}, o, { color: "#5a3a1a", passes: 1 })); crayon(c, [[x + d * r - r * 0.12, y + r * 0.15], [x + d * r + r * 0.12, y + r * 0.15]], rnd, Object.assign({}, o, { color: "#5a3a1a", passes: 1 })); }); }],
          [0.4, (c, x, y, r, rnd, o) => { const ch = poly(x, y, r, [[0.32, -0.42], [0.32, -0.7], [0.46, -0.7], [0.46, -0.28]]); fillScribble(c, ch, rnd, darker(o.color, 0.25), r * 0.4, 2); crayon(c, ch, rnd, Object.assign({}, o, { passes: 1 })); puff(c, x + r * 0.42, y - r * 0.85, r * 0.08, rnd, o); puff(c, x + r * 0.5, y - r * 1.0, r * 0.06, rnd, o); dot(c, x + r * 0.07, y + r * 0.52, r * 0.025, "#f2c94c"); }],
          [0.55, (c, x, y, r, rnd, o) => { crayon(c, [[x - r * 0.12, y + r * 0.72], [x - r * 0.2, y + r * 0.95]], rnd, Object.assign({}, o, { color: "#8a7a6a", passes: 1 })); crayon(c, [[x + r * 0.12, y + r * 0.72], [x + r * 0.22, y + r * 0.95]], rnd, Object.assign({}, o, { color: "#8a7a6a", passes: 1 })); tuft(c, x - r * 0.6, y + r * 0.72, r * 0.18, rnd, o); tuft(c, x + r * 0.6, y + r * 0.72, r * 0.18, rnd, o); }],
          [0.7, (c, x, y, r, rnd, o) => { for (let i = 1; i < 3; i++) crayon(c, [[x - r * (0.75 - i * 0.22), y - r * (0.05 + i * 0.2)], [x + r * (0.75 - i * 0.22), y - r * (0.05 + i * 0.2)]], rnd, Object.assign({}, o, { color: darker(o.color, 0.3), passes: 1 })); }]],
  tower: [[0.25, (c, x, y, r, rnd, o) => { [-0.25, 0.2].forEach((d) => { const w = poly(x, y + d * r, r * 0.08, [[-1, -1.4], [1, -1.4], [1, 1], [-1, 1]]); fillScribble(c, w, rnd, "#3b3b3b", r * 0.2, 2); }); }],
          [0.4, (c, x, y, r, rnd, o) => { crayon(c, [[x, y - r], [x, y - r * 1.25]], rnd, Object.assign({}, o, { color: "#5a3a1a", passes: 1 })); const f = poly(x, y, r, [[0, -1.25], [0.25, -1.18], [0, -1.1]]); fillScribble(c, f, rnd, "#d8443a", r * 0.2, 2); }],
          [0.55, (c, x, y, r, rnd, o) => { for (let i = 0; i < 4; i++) crayon(c, [[x - r * 0.26, y + r * (0.45 + i * 0.12)], [x + r * 0.26, y + r * (0.45 + i * 0.12)]], rnd, Object.assign({}, o, { color: darker(o.color, 0.3), passes: 1 })); }]],
  bridge: [[0.25, (c, x, y, r, rnd, o) => { for (let i = 1; i < 6; i++) { const t = i / 6, yy = y + r * 0.2 - Math.sin(t * Math.PI) * r * 0.5; crayon(c, [[x - r + 2 * r * t, yy], [x - r + 2 * r * t, yy - r * 0.15]], rnd, Object.assign({}, o, { passes: 1 })); } }],
           [0.4, (c, x, y, r, rnd, o) => { for (let k = 0; k < 2; k++) crayon(c, arc(x, y + r * 0.35 + k * r * 0.12, r * 0.5, 0.2, Math.PI - 0.2, 8).map((q) => [q[0], y + r * 0.35 + k * r * 0.12 + Math.sin(q[0] / r * 6) * r * 0.03]), rnd, Object.assign({}, o, { color: "#3d7dd8", passes: 1 })); }]],
  flag: [[0.25, (c, x, y, r, rnd, o) => crayon(c, [[x - r * 0.48, y - r * 0.58], [x + r * 0.64, y - r * 0.52]], rnd, Object.assign({}, o, { color: darker(o.color, 0.35), passes: 1, width: Math.max(3, r * 0.1) }))],
         [0.4, (c, x, y, r, rnd, o) => { for (let i = 0; i < 2; i++) crayon(c, [[x + r * 0.8, y - r * (0.75 - i * 0.25)], [x + r * 1.0, y - r * (0.72 - i * 0.25)]], rnd, Object.assign({}, o, { color: "#9a8f80", passes: 1 })); }]],
  crown: [[0.25, (c, x, y, r, rnd, o) => { [[-0.4, "#d8443a"], [0, "#3d7dd8"], [0.4, "#5aa64b"]].forEach((k) => { const g = circle(x + k[0] * r, y + r * 0.15, r * 0.08, 8, rnd, 1); fillScribble(c, g, rnd, k[1], r * 0.2, 2); }); }],
          [0.4, (c, x, y, r, rnd, o) => { [-0.7, 0, 0.7].forEach((d) => dot(c, x + d * r, y - r * (d ? 0.45 : 0.65), r * 0.05, "#f2e6a0")); }]],
  note: [[0.4, (c, x, y, r, rnd, o) => { const h = circle(x + r * 0.85, y - r * 0.4, r * 0.09, 8, rnd, 1); fillScribble(c, h, rnd, o.color, r * 0.2, 2); crayon(c, [[x + r * 0.93, y - r * 0.4], [x + r * 0.93, y - r * 0.8], [x + r * 1.05, y - r * 0.7]], rnd, Object.assign({}, o, { passes: 1 })); }]],
  guitar: [[0.25, (c, x, y, r, rnd, o) => { for (let i = -1; i <= 1; i++) crayon(c, [[x - r * 0.15 + i * r * 0.04, y + r * 0.55], [x + r * 0.68 + i * r * 0.03, y - r * 0.88]], rnd, Object.assign({}, o, { color: "#e8e0d0", passes: 1, width: 1 })); }],
           [0.4, (c, x, y, r, rnd, o) => { [0, 1, 2].forEach((i) => dot(c, x + r * (0.62 + i * 0.05), y - r * (0.78 + i * 0.06), r * 0.03, "#3b2f28")); }]],
  piano: [[0.25, (c, x, y, r, rnd, o) => { for (let i = -3; i < 3; i++) { if (i === 0) continue; c.fillStyle = "#2b2b2b"; c.fillRect(x + (i + 0.35) * r * 0.24, y - r * 0.3, r * 0.1, r * 0.25); } }],
          [0.4, (c, x, y, r, rnd, o) => SHAPES.note(c, x + r * 0.7, y - r * 0.85, r * 0.3, rnd, Object.assign({}, o, { color: "#3b3b6b", passes: 1 }))]],
  drum: [[0.25, (c, x, y, r, rnd, o) => { const p = []; for (let i = 0; i <= 8; i++) p.push([x - r * 0.6 + i * r * 0.15, y + (i % 2 ? r * 0.4 : -r * 0.2)]); crayon(c, p, rnd, Object.assign({}, o, { color: "#f4f1ea", passes: 1 })); }],
         [0.4, (c, x, y, r, rnd, o) => crayon(c, [[x + r * 0.3, y - r * 0.9], [x + r * 0.05, y - r * 0.35]], rnd, Object.assign({}, o, { color: "#5a3a1a", passes: 1 }))]],
  book: [[0.25, (c, x, y, r, rnd, o) => { for (let i = 0; i < 3; i++) [-1, 1].forEach((s) => crayon(c, [[x + s * r * 0.15, y - r * (0.2 - i * 0.2)], [x + s * r * 0.65, y - r * (0.3 - i * 0.2)]], rnd, Object.assign({}, o, { color: "#f4f1ea", passes: 1 }))); }],
         [0.4, (c, x, y, r, rnd, o) => crayon(c, [[x + r * 0.05, y - r * 0.38], [x + r * 0.1, y + r * 0.85], [x + r * 0.15, y + r * 0.75]], rnd, Object.assign({}, o, { color: "#d8443a", passes: 1, width: Math.max(2, r * 0.05) }))]],
  car: [[0.25, (c, x, y, r, rnd, o) => { [[-0.2, 0.0], [0.1, 0.32]].forEach((k) => { const w = poly(x, y, r, [[k[0] - 0.01, -0.12], [k[0] + 0.02, -0.38], [k[1], -0.38], [k[1] + 0.12, -0.12]]); fillScribble(c, w, rnd, "#bfe0f5", r * 0.3, 2); }); }],
        [0.4, (c, x, y, r, rnd, o) => { dot(c, x + r * 0.84, y + r * 0.08, r * 0.06, "#f2c94c"); crayon(c, [[x + r * 0.05, y - r * 0.1], [x + r * 0.05, y + r * 0.25]], rnd, Object.assign({}, o, { color: darker(o.color, 0.4), passes: 1 })); }],
        [0.55, (c, x, y, r, rnd, o) => { puff(c, x - r * 1.0, y + r * 0.22, r * 0.08, rnd, o); for (let i = 0; i < 3; i++) crayon(c, [[x - r * 0.9 + i * r * 0.6, y + r * 0.62], [x - r * 0.7 + i * r * 0.6, y + r * 0.62]], rnd, Object.assign({}, o, { color: "#f4f1ea", passes: 1, width: Math.max(2, r * 0.05) })); }]],
  boat: [[0.25, (c, x, y, r, rnd, o) => { [-0.4, 0, 0.4].forEach((d) => crayon(c, circle(x + d * r, y + r * 0.28, r * 0.07, 8, rnd, 1), rnd, Object.assign({}, o, { color: "#4a5866", passes: 1 }))); }],
         [0.4, (c, x, y, r, rnd, o) => { crayon(c, [[x + r * 0.05, y - r * 0.45], [x + r * 0.35, y - r * 0.4]], rnd, Object.assign({}, o, { color: "#d8443a", passes: 1, width: Math.max(2, r * 0.06) })); const f = poly(x, y, r, [[0, -0.9], [-0.25, -0.82], [0, -0.75]]); fillScribble(c, f, rnd, "#d8443a", r * 0.2, 2); }],
         [0.55, (c, x, y, r, rnd, o) => { for (let i = 0; i < 2; i++) crayon(c, arc(x - r * 0.5 + i * r, y + r * 0.62, r * 0.18, Math.PI * 1.1, Math.PI * 1.9, 5), rnd, Object.assign({}, o, { color: "#3d7dd8", passes: 1 })); }]],
  robot: [[0.25, (c, x, y, r, rnd, o) => { dot(c, x - r * 0.12, y - r * 0.4, r * 0.05, "#2b9fd6"); dot(c, x + r * 0.12, y - r * 0.4, r * 0.05, "#2b9fd6"); }],
          [0.4, (c, x, y, r, rnd, o) => { ["#d8443a", "#f2c94c", "#5aa64b"].forEach((col, i) => dot(c, x - r * 0.15 + i * r * 0.15, y + r * 0.15, r * 0.045, col)); [-1, 1].forEach((s) => crayon(c, [[x + s * r * 0.4, y + r * 0.05], [x + s * r * 0.62, y + r * 0.3], [x + s * r * 0.6, y + r * 0.42]], rnd, Object.assign({}, o, { passes: 1 }))); }],
          [0.55, (c, x, y, r, rnd, o) => { smile(c, x, y - r * 0.3, r * 0.1, rnd, o); dot(c, x, y - r * 0.92, r * 0.05, "#e0455a"); }]],
  screen: [[0.25, (c, x, y, r, rnd, o) => { [0, 0.12].forEach((d) => crayon(c, [[x + r * (0.35 + d), y - r * 0.45], [x + r * (0.6 + d), y - r * 0.2]], rnd, Object.assign({}, o, { color: "#e8f1fb", passes: 1 }))); }],
           [0.4, (c, x, y, r, rnd, o) => { dot(c, x - r * 0.2, y - r * 0.15, r * 0.04, "#f4f1ea"); dot(c, x + r * 0.05, y - r * 0.15, r * 0.04, "#f4f1ea"); smile(c, x - r * 0.08, y - r * 0.05, r * 0.12, rnd, o, "#f4f1ea"); }]],
  gear: [[0.25, (c, x, y, r, rnd, o) => { for (let i = 0; i < 4; i++) { const a = (i / 4) * Math.PI * 2 + 0.4; crayon(c, circle(x + Math.cos(a) * r * 0.38, y + Math.sin(a) * r * 0.38, r * 0.06, 8, rnd, 1), rnd, Object.assign({}, o, { color: darker(o.color, 0.4), passes: 1 })); } }],
         [0.4, (c, x, y, r, rnd, o) => crayon(c, arc(x, y, r * 0.95, -0.6, 0.3, 6), rnd, Object.assign({}, o, { color: "#9a8f80", passes: 1 }))]],
  flame: [[0.25, (c, x, y, r, rnd, o) => { const p = poly(x, y, r, [[0, -0.4], [0.22, 0.15], [0, 0.5], [-0.22, 0.15]]); fillScribble(c, p, rnd, "#f2c94c", r * 0.4, 2); }],
          [0.4, (c, x, y, r, rnd, o) => { for (let i = 0; i < 3; i++) dot(c, x + (rnd() - 0.5) * r * 0.9, y - r * (0.9 + rnd() * 0.3), r * 0.03, "#ec8a2e"); }]],
  bowl: [[0.25, (c, x, y, r, rnd, o) => crayon(c, arc(x, y, r * 0.65, 0.25, Math.PI - 0.25, 10).map((q) => [q[0], y + (q[1] - y) * 0.55 + r * 0.05]), rnd, Object.assign({}, o, { color: darker(o.color, 0.35), passes: 1, width: Math.max(2, r * 0.05) }))],
         [0.4, (c, x, y, r, rnd, o) => { crayon(c, [[x + r * 0.35, y + r * 0.05], [x + r * 0.95, y - r * 0.55]], rnd, Object.assign({}, o, { color: "#8d8d8d", passes: 1, width: Math.max(2, r * 0.05) })); }]],
  heart: [[0.25, (c, x, y, r, rnd, o) => crayon(c, arc(x - r * 0.35, y - r * 0.25, r * 0.15, Math.PI * 1.0, Math.PI * 1.5, 4), rnd, Object.assign({}, o, { color: "#fff0f0", passes: 1, width: Math.max(2, r * 0.06) }))],
          [0.4, (c, x, y, r, rnd, o) => { SHAPES.heart(c, x + r * 0.8, y - r * 0.7, r * 0.18, rnd, Object.assign({}, o, { passes: 1 })); }]],
  ball: [[0.4, (c, x, y, r, rnd, o) => { for (let i = 0; i < 3; i++) crayon(c, [[x - r * 0.7, y - r * 0.2 + i * r * 0.2], [x - r * 0.95, y - r * 0.2 + i * r * 0.2]], rnd, Object.assign({}, o, { color: "#9a8f80", passes: 1 })); }]],
  brush: [[0.25, (c, x, y, r, rnd, o) => crayon(c, [[x + r * 0.18, y - r * 0.12], [x + r * 0.34, y - r * 0.28]], rnd, Object.assign({}, o, { color: "#b8bcc2", passes: 1, width: Math.max(4, r * 0.12) }))],
          [0.4, (c, x, y, r, rnd, o) => { for (let i = 0; i < 4; i++) dot(c, x + r * (0.3 + rnd() * 0.5), y + r * (rnd() * 0.5), r * 0.04, o.color); }]],
  person: [[0.25, (c, x, y, r, rnd, o) => { const pose = (o.f && o.f.pose) || "stand"; const lean = pose === "dance" || pose === "singdance" ? r * 0.08 : pose === "run" ? r * 0.12 : 0;
             dot(c, x + lean - r * 0.06, y - r * 0.65, r * 0.022, "#3b2f28"); dot(c, x + lean + r * 0.06, y - r * 0.65, r * 0.022, "#3b2f28"); smile(c, x + lean, y - r * 0.6, r * 0.06, rnd, o); }],
           [0.4, (c, x, y, r, rnd, o) => { const pose = (o.f && o.f.pose) || "stand"; const legs = pose === "dance" || pose === "singdance" ? [[-0.32, 0.6], [0.55, 0.42]] : pose === "run" ? [[-0.45, 0.6], [0.15, 0.75]] : [[-0.22, 0.75], [0.22, 0.75]];
             legs.forEach((l) => crayon(c, [[x + l[0] * r - r * 0.04, y + l[1] * r], [x + l[0] * r + r * 0.07, y + l[1] * r]], rnd, Object.assign({}, o, { color: "#3b2f28", passes: 1, width: Math.max(3, r * 0.07) }))); }]],
  mic: [[0.25, (c, x, y, r, rnd, o) => { crayon(c, [[x - r * 0.15, y - r * 0.3], [x + r * 0.15, y - r * 0.3]], rnd, Object.assign({}, o, { color: "#2b2b2b", passes: 1 })); crayon(c, [[x, y - r * 0.48], [x, y - r * 0.12]], rnd, Object.assign({}, o, { color: "#2b2b2b", passes: 1 })); }]],
  pizza: [[0.4, (c, x, y, r, rnd, o) => { for (let i = 0; i < 4; i++) { const a = rnd() * 7, d = r * (0.15 + rnd() * 0.35); dot(c, x + Math.cos(a) * d, y + Math.sin(a) * d, r * 0.035, "#4e9a46"); } }]],
  atom: [[0.4, (c, x, y, r, rnd, o) => { [0, 1, 2].forEach((i) => { const rot = (i / 3) * Math.PI, a = 0.8 + i; const px = Math.cos(a) * r * 0.8, py = Math.sin(a) * r * 0.28; dot(c, x + px * Math.cos(rot) - py * Math.sin(rot), y + px * Math.sin(rot) + py * Math.cos(rot), r * 0.05, "#3d7dd8"); }); }]],
  clock: [[0.25, (c, x, y, r, rnd, o) => { for (let i = 0; i < 12; i++) { const a = (i / 12) * Math.PI * 2; crayon(c, [[x + Math.cos(a) * r * 0.48, y + Math.sin(a) * r * 0.48], [x + Math.cos(a) * r * 0.55, y + Math.sin(a) * r * 0.55]], rnd, Object.assign({}, o, { color: "#333", passes: 1, width: 1.5 })); } dot(c, x, y, r * 0.04, "#333"); }]],
  coin: [[0.25, (c, x, y, r, rnd, o) => crayon(c, arc(x - r * 0.15, y - r * 0.15, r * 0.25, Math.PI * 1.05, Math.PI * 1.45, 4), rnd, Object.assign({}, o, { color: "#fff6d0", passes: 1, width: Math.max(2, r * 0.05) }))],
          [0.4, (c, x, y, r, rnd, o) => SHAPES.star(c, x, y, r * 0.18, rnd, Object.assign({}, o, { color: darker(o.color, 0.25), passes: 1 }))]],
  bug: [[0.25, (c, x, y, r, rnd, o) => { [-1, 1].forEach((s) => crayon(c, [[x + s * r * 0.1, y - r * 0.3], [x + s * r * 0.25, y - r * 0.6], [x + s * r * 0.32, y - r * 0.58]], rnd, Object.assign({}, o, { passes: 1 }))); }],
        [0.4, (c, x, y, r, rnd, o) => { for (let i = 0; i < 4; i++) dot(c, x + (rnd() - 0.5) * r * 0.4, y + (rnd() - 0.5) * r * 0.4, r * 0.045, "#f4f1ea"); }],
        [0.55, (c, x, y, r, rnd, o) => { [-1, 1].forEach((s) => crayon(c, circle(x + s * r * 0.25, y - r * 0.35, r * 0.15, 8, rnd, 1), rnd, Object.assign({}, o, { color: "#9fb8d0", passes: 1 }))); }]],
  snake: [[0.25, (c, x, y, r, rnd, o) => { dot(c, x + r * 0.92, y - r * 0.02, r * 0.035, "#222"); crayon(c, [[x + r * 1.0, y + r * 0.02], [x + r * 1.15, y + r * 0.02], [x + r * 1.2, y - r * 0.03]], rnd, Object.assign({}, o, { color: "#d8443a", passes: 1 })); }],
          [0.4, (c, x, y, r, rnd, o) => { for (let i = 1; i < 8; i++) { const t = i / 8; dot(c, x - r + 2 * r * t, y + Math.sin(t * Math.PI * 3) * r * 0.3, r * 0.03, darker(o.color, 0.4)); } }]],
  frog: [[0.25, (c, x, y, r, rnd, o) => { [-0.25, 0.25].forEach((d) => dot(c, x + d * r, y - r * 0.45, r * 0.045, "#222")); smile(c, x, y - r * 0.1, r * 0.22, rnd, o); }],
         [0.4, (c, x, y, r, rnd, o) => { for (let i = 0; i < 3; i++) dot(c, x + (rnd() - 0.5) * r * 0.5, y + r * 0.15 + (rnd() - 0.5) * r * 0.2, r * 0.05, darker(o.color, 0.3)); [-1, 1].forEach((s) => crayon(c, [[x + s * r * 0.35, y + r * 0.4], [x + s * r * 0.55, y + r * 0.5], [x + s * r * 0.45, y + r * 0.55]], rnd, Object.assign({}, o, { passes: 1 }))); }]],
  spiral: [[0.4, (c, x, y, r, rnd, o) => { for (let i = 0; i < 5; i++) dot(c, x + (rnd() - 0.5) * r * 1.8, y + (rnd() - 0.5) * r * 1.8, r * 0.025, "#f2d04c"); }]],
};
function animalHead(x, y, r, f) { f = f || {}; const neck = f.neck || 0; return [x + r * (neck ? 0.62 : 0.7), y - r * (0.3 + neck * 0.35)]; }

// unsure lessons stay a little sparser, like his object count
function detailLevel(spec) {
  const sk = spec.skill == null ? 0 : spec.skill;
  return sk - (spec.style === "scribbly" || spec.style === "messy" ? 0.15 : 0);
}

function addDetails(ctx, o, x, y, r, rnd, opt, level) {
  (DETAILS[o.s] || []).forEach((d) => { if (level >= d[0]) d[1](ctx, x, y, r, rnd, opt); });
}

// little extras in the backdrop: clouds, grass, pebbles, a sun, birds far away
function sceneDetails(ctx, w, h, rnd, sc, level, objects) {
  if (!sc || sc.stage || level < 0.4) return;
  const hz = sc.horizon * h, size = Math.min(w, h), o = { wobble: 1, size: size * 0.3, passes: 1 };
  const has = (s) => (objects || []).some((q) => q.s === s);
  const clear = (px, py, pad) => !(objects || []).some((q) => Math.abs(q.x * w - px) < (q.r * size + pad) && Math.abs(q.y * h - py) < (q.r * size + pad));
  if (!sc.night) for (let i = 0; i < 2; i++) {
    const px = w * (0.12 + i * 0.6 + rnd() * 0.15), py = hz * (0.18 + rnd() * 0.15);
    if (clear(px, py, size * 0.05)) SHAPES.cloud(ctx, px, py, size * 0.07, rnd, Object.assign({}, o, { color: "#f4f6fa", size: size * 0.07 }));
  }
  if (!sc.water) for (let i = 0; i < 5; i++) {
    const px = w * (0.05 + i * 0.22 + rnd() * 0.06), py = hz + h * (0.03 + rnd() * 0.12);
    if (clear(px, py, size * 0.02)) tuft(ctx, px, py, size * 0.035, rnd, o);
  }
  if (level < 0.55) return;
  if (!has("sun") && !has("moon") && !has("planet") && clear(w * 0.9, h * 0.1, size * 0.08))
    SHAPES[sc.night ? "moon" : "sun"](ctx, w * 0.9, h * 0.1, size * 0.07, rnd, Object.assign({}, o, { color: sc.night ? "#d9d6c8" : "#f2b632", size: size * 0.07, wobble: 1 }));
  if (!sc.water) for (let i = 0; i < 6; i++) {
    const px = rnd() * w, py = hz + h * (0.06 + rnd() * 0.2);
    if (clear(px, py, size * 0.01)) { const p = circle(px, py, size * 0.008 + rnd() * size * 0.006, 7, rnd, 2); fillScribble(ctx, p, rnd, "#8a7a6a", size * 0.05, 2); }
  }
  if (level < 0.7 || sc.night) return;
  for (let i = 0; i < 3; i++) {
    const px = w * (0.3 + rnd() * 0.4), py = hz * (0.1 + rnd() * 0.25), s = size * 0.018;
    if (clear(px, py, s)) crayon(ctx, [[px - s, py - s * 0.5], [px, py], [px + s, py - s * 0.5]], rnd, Object.assign({}, o, { color: "#3b2f28", size: s * 4 }));
  }
  if (!sc.water) for (let i = 0; i < 3; i++) {
    const px = w * (0.1 + rnd() * 0.8), py = hz + h * (0.12 + rnd() * 0.12);
    if (clear(px, py, size * 0.02)) SHAPES.flower(ctx, px, py, size * 0.03, rnd, Object.assign({}, o, { color: ["#ea7fb0", "#f2c94c", "#f4f1ea"][i], size: size * 0.03 }));
  }
}

// ---------------------------------------------------------------- whole picture
function paper(ctx, w, h, rnd, bg) {
  ctx.fillStyle = bg; ctx.fillRect(0, 0, w, h);
  for (let i = 0; i < (w * h) / 60; i++) {           // rough paper grain
    ctx.fillStyle = rnd() < 0.5 ? "rgba(0,0,0,0.035)" : "rgba(255,255,255,0.12)";
    ctx.fillRect(rnd() * w, rnd() * h, 1 + rnd() * 1.5, 1 + rnd() * 1.5);
  }
}

function wash(ctx, pts, rnd, color, alpha) {
  // a soft crayon wash: flat colour plus a few light strokes, so the picture stays in front
  ctx.save(); ctx.beginPath(); pts.forEach((q, i) => (i ? ctx.lineTo(q[0], q[1]) : ctx.moveTo(q[0], q[1]))); ctx.closePath(); ctx.clip();
  ctx.globalAlpha = alpha; ctx.fillStyle = color; ctx.fill();
  let minx = Infinity, maxx = -Infinity, miny = Infinity, maxy = -Infinity;
  pts.forEach((q) => { minx = Math.min(minx, q[0]); maxx = Math.max(maxx, q[0]); miny = Math.min(miny, q[1]); maxy = Math.max(maxy, q[1]); });
  ctx.globalAlpha = alpha * 0.6; ctx.strokeStyle = color; ctx.lineWidth = 2;
  for (let i = 0; i < 40; i++) {
    const yy = miny + rnd() * (maxy - miny), xx = minx + rnd() * (maxx - minx), len = 10 + rnd() * 30;
    ctx.beginPath(); ctx.moveTo(xx, yy); ctx.lineTo(xx + len, yy + (rnd() - 0.5) * 4); ctx.stroke();
  }
  ctx.restore();
}

function backdrop(ctx, w, h, rnd, sc, wobble) {
  // a crayon sky and ground (or water, or a little stage) behind the things he drew
  const hz = sc.horizon * h;
  wash(ctx, [[0, 0], [w, 0], [w, hz], [0, hz]], rnd, sc.sky, sc.stage ? 0.75 : 0.35);
  const g = [[0, hz]];
  for (let i = 0; i <= 12; i++) g.push([(i / 12) * w, hz + (sc.stage ? 0 : Math.sin(i * 1.3 + rnd()) * h * 0.012)]);
  g.push([w, h], [0, h]);
  wash(ctx, g, rnd, sc.ground, sc.stage ? 0.8 : 0.45);
  crayon(ctx, g.slice(1, 14), rnd, { color: sc.water ? "#2f5f9a" : "#7a4a26", wobble: wobble * 2, size: Math.min(w, h) * 0.6, passes: 1 });
  if (sc.stage) {
    for (let i = 1; i < 6; i++) crayon(ctx, [[(i / 6) * w, hz], [(i / 6) * w + (i - 3) * w * 0.04, h]], rnd, { color: "#7a4a26", wobble: 1, size: 30, passes: 1 });
    ctx.save(); ctx.globalAlpha = 0.22; ctx.fillStyle = "#fff6c8"; ctx.beginPath();   // spotlight
    ctx.moveTo(w * 0.36, 0); ctx.lineTo(w * 0.48, 0); ctx.lineTo(w * 0.66, hz + h * 0.06); ctx.lineTo(w * 0.18, hz + h * 0.06); ctx.closePath(); ctx.fill();
    ctx.globalAlpha = 0.35; ctx.beginPath(); ctx.ellipse(w * 0.42, hz + h * 0.06, w * 0.24, h * 0.05, 0, 0, 7); ctx.fill(); ctx.restore();
    [0, 1].forEach((side) => {   // curtains
      const x0 = side ? w : 0, d = side ? -1 : 1, p = [[x0, 0], [x0 + d * w * 0.12, 0], [x0 + d * w * 0.06, hz * 0.5], [x0 + d * w * 0.1, hz], [x0, hz]];
      wash(ctx, p, rnd, "#a3283a", 0.85); crayon(ctx, p.slice(1, 4), rnd, { color: "#6e1626", wobble: 1, size: 40, passes: 1 });
    });
    return;
  }
  if (sc.water) for (let k = 0; k < 3; k++) {
    const yy = hz + (k + 1) * (h - hz) / 4, p = [];
    for (let i = 0; i <= 10; i++) p.push([(i / 10) * w, yy + Math.sin(i * 1.7 + k) * h * 0.01]);
    crayon(ctx, p, rnd, { color: "#e8f1fb", wobble: 1, size: 40, passes: 1 });
  }
  if (sc.night) for (let i = 0; i < 12; i++) { ctx.fillStyle = "rgba(255,250,220,0.8)"; ctx.fillRect(rnd() * w, rnd() * hz * 0.8, 2, 2); }
}

function drawSpec(canvas, spec) {
  const ctx = canvas.getContext("2d");
  const w = canvas.width, h = canvas.height;
  const rnd = mulberry32(spec.seed || 1);
  paper(ctx, w, h, rnd, spec.bg || "#f6efdf");
  const size = Math.min(w, h);
  const wobble = spec.wobble == null ? 0.6 : spec.wobble;
  if (spec.scene) backdrop(ctx, w, h, rnd, spec.scene, wobble);
  const level = detailLevel(spec), drnd = mulberry32(((spec.seed || 1) ^ 0x5eed) >>> 0);
  if (spec.scene && spec.style !== "dream") sceneDetails(ctx, w, h, drnd, spec.scene, level, spec.objects);
  (spec.objects || []).forEach((o) => {
    const fn = SHAPES[o.s] || SHAPES.blob;
    ctx.save();
    ctx.translate(o.x * w, o.y * h); ctx.rotate(o.rot || 0); ctx.translate(-o.x * w, -o.y * h);
    if (spec.scene && !spec.scene.water && o.y > spec.scene.horizon - o.r * 1.2 && o.y < spec.scene.horizon) {   // a little shadow
      ctx.fillStyle = "rgba(60,40,30,0.18)"; ctx.beginPath();
      ctx.ellipse(o.x * w, spec.scene.horizon * h + 2, o.r * size * 0.7, o.r * size * 0.1, 0, 0, 7); ctx.fill();
    }
    const opt = { color: o.c, wobble: wobble * 3, size: o.r * size, passes: spec.style === "bright" ? 2 : 3, f: o.f, txt: o.txt };
    fn(ctx, o.x * w, o.y * h, o.r * size, rnd, opt);
    addDetails(ctx, o, o.x * w, o.y * h, o.r * size, drnd, opt, level);
    ctx.restore();
    const R = o.r * size;
    if (o.m === "x") {   // what he read says otherwise: crossed out
      crayon(ctx, [[o.x * w - R, o.y * h - R], [o.x * w + R, o.y * h + R]], rnd, { color: "#c0392b", wobble: 2, size: R * 0.5, passes: 2, width: Math.max(3, R * 0.09) });
      crayon(ctx, [[o.x * w + R, o.y * h - R], [o.x * w - R, o.y * h + R]], rnd, { color: "#c0392b", wobble: 2, size: R * 0.5, passes: 2, width: Math.max(3, R * 0.09) });
    } else if (o.m === "q") {   // he couldn't find this part: a little question mark
      ctx.save(); ctx.fillStyle = "rgba(183,134,42,0.9)"; ctx.font = "bold " + Math.round(R * 0.9) + "px 'Comic Sans MS', 'Chalkboard SE', cursive";
      ctx.fillText("?", o.x * w + R * 0.6, o.y * h - R * 0.5); ctx.restore();
    }
  });
  // confusion and uncertainty show up as scribbles over the picture
  for (let i = 0; i < (spec.scribbles || 0); i++) {
    const pts = []; let x = w * (0.72 + rnd() * 0.12), y = h * (0.1 + rnd() * 0.1);
    for (let k = 0; k < 9; k++) { x += (rnd() - 0.5) * w * 0.08; y += (rnd() - 0.5) * h * 0.08; pts.push([x, y]); }
    crayon(ctx, pts, rnd, { color: spec.style === "messy" ? "#5a4a4a" : "#9a8f80", wobble: 2, size: size * 0.5, passes: 1 });
  }
  if (spec.style === "scribbly" || spec.style === "messy") {   // a wobbly question mark
    ctx.save(); ctx.fillStyle = "rgba(90,74,74,0.55)"; ctx.font = Math.round(size * 0.18) + "px 'Comic Sans MS', 'Chalkboard SE', cursive";
    ctx.fillText("?", w * 0.86, h * 0.24); ctx.restore();
  }
  if (spec.label) {   // his handwritten label, a little crooked
    ctx.save(); ctx.translate(w * 0.06, h * 0.94); ctx.rotate((rnd() - 0.5) * 0.06);
    ctx.font = Math.round(size * 0.085) + "px 'Comic Sans MS', 'Chalkboard SE', 'Marker Felt', cursive";
    ctx.fillStyle = "rgba(255,250,240,0.75)"; const tw = ctx.measureText(spec.label).width;
    ctx.fillRect(-4, -size * 0.08, tw + 8, size * 0.1);
    ctx.fillStyle = "#3b2f28"; ctx.fillText(spec.label, 0, 0); ctx.restore();
  }
  for (let i = 0; i < (spec.sparkles || 0); i++) SHAPES.star(ctx, rnd() * w, rnd() * h * 0.4, size * 0.05, rnd, { color: "#f2c94c", wobble: 1, size: size * 0.05 });
}

// ---------------------------------------------------------------- the scene
function drawScene(canvas, st, t) {
  const ctx = canvas.getContext("2d");
  const w = canvas.width, h = canvas.height;
  const rnd = mulberry32(7);
  const night = st.night;
  const g = ctx.createLinearGradient(0, 0, 0, h);
  if (night) { g.addColorStop(0, "#14122a"); g.addColorStop(1, "#3a2335"); }
  else { g.addColorStop(0, "#e8b58a"); g.addColorStop(1, "#d9946a"); }
  ctx.fillStyle = g; ctx.fillRect(0, 0, w, h);
  if (night) {
    for (let i = 0; i < 70; i++) { ctx.fillStyle = "rgba(255,255,255," + (0.3 + rnd() * 0.6) + ")"; ctx.fillRect(rnd() * w, rnd() * h * 0.55, 1.5, 1.5); }
    ctx.fillStyle = "#7fb0ff"; ctx.beginPath(); ctx.arc(w * 0.82, h * 0.16, 3, 0, 7); ctx.fill();   // Earth, a blue dot
  } else {
    ctx.fillStyle = "rgba(255,240,210,0.8)"; ctx.beginPath(); ctx.arc(w * 0.8, h * 0.18, h * 0.05, 0, 7); ctx.fill();
  }
  // dunes
  ctx.fillStyle = night ? "#4a2a26" : "#b8643c";
  ctx.beginPath(); ctx.moveTo(0, h * 0.72);
  for (let x = 0; x <= w; x += 10) ctx.lineTo(x, h * 0.72 - Math.sin(x / w * 5 + 1) * h * 0.04);
  ctx.lineTo(w, h); ctx.lineTo(0, h); ctx.fill();
  // warehouse
  const wx = w * 0.06, wy = h * 0.34, ww = w * 0.42, wh = h * 0.42;
  ctx.fillStyle = night ? "#3b3640" : "#8d8479"; ctx.fillRect(wx, wy, ww, wh);
  ctx.fillStyle = night ? "#2a2630" : "#6f675e";
  ctx.beginPath(); ctx.moveTo(wx - 6, wy); ctx.lineTo(wx + ww / 2, wy - h * 0.1); ctx.lineTo(wx + ww + 6, wy); ctx.fill();
  ctx.fillStyle = night ? "#f2c94c" : "#2b2622"; ctx.fillRect(wx + ww * 0.36, wy + wh * 0.35, ww * 0.28, wh * 0.65);  // door
  // console lights (navigation) and structures
  const lights = Math.min(12, st.world.console_lights || 0);
  for (let i = 0; i < lights; i++) { ctx.fillStyle = ["#7fe08a", "#f2c94c", "#7fb0ff"][i % 3]; ctx.fillRect(wx + 8 + i * 8, wy + 8, 4, 4); }
  (st.structures || []).forEach((s, i) => { ctx.fillStyle = "#4a5866"; ctx.fillRect(wx + ww + 8 + i * 22, wy + wh * 0.4, 18, wh * 0.6); });
  // antenna: one segment per level of antenna knowledge
  const seg = Math.min(14, st.world.antenna_segments || 1);
  const ax = wx + ww * 0.8;
  ctx.strokeStyle = "#cfc8bd"; ctx.lineWidth = 2;
  ctx.beginPath(); ctx.moveTo(ax, wy - h * 0.02); ctx.lineTo(ax, wy - h * 0.02 - seg * h * 0.035); ctx.stroke();
  for (let i = 1; i <= seg; i++) { ctx.beginPath(); ctx.moveTo(ax - 5, wy - h * 0.02 - i * h * 0.035); ctx.lineTo(ax + 5, wy - h * 0.02 - i * h * 0.035); ctx.stroke(); }
  if (Math.sin(t / 400) > 0.6) { ctx.fillStyle = "#e0455a"; ctx.beginPath(); ctx.arc(ax, wy - h * 0.02 - seg * h * 0.035, 3, 0, 7); ctx.fill(); }
  // solar panel with patches
  const px = w * 0.56, py = h * 0.62;
  ctx.fillStyle = "#2a3a5a"; ctx.fillRect(px, py, w * 0.12, h * 0.06);
  for (let i = 0; i < Math.min(6, st.world.panel_patches || 0); i++) { ctx.fillStyle = "#c0a060"; ctx.fillRect(px + 4 + i * 8, py + 4, 6, 6); }
  // Bozo
  drawBozo(ctx, w * 0.74, h * 0.78, h * 0.16, st, t);
}

function drawBozo(ctx, x, y, s, st, t) {
  // the scrappy salvage rover (same look as web/models/bozo.glb, tools/bozo_model.py)
  const sleeping = st.action === "sleep";
  const bob = sleeping ? 0 : Math.sin(t / 300) * s * 0.03;
  const lean = st.mood === "lonely" || st.mood === "wistful" ? -0.08 : st.mood === "proud" ? 0.05 : 0;
  const rr = (x0, y0, w0, h0, r0) => { ctx.beginPath(); ctx.roundRect ? ctx.roundRect(x0, y0, w0, h0, r0) : ctx.rect(x0, y0, w0, h0); ctx.fill(); };
  ctx.save(); ctx.translate(x, y + bob); ctx.rotate(lean);
  // treads: a long rounded belt with road wheels, under a rust fender
  ctx.fillStyle = "#2a2826"; rr(-s * 0.55, -s * 0.2, s * 1.1, s * 0.24, s * 0.12);
  for (let i = 0; i < 5; i++) { ctx.fillStyle = "#7d858c"; ctx.beginPath(); ctx.arc(-s * 0.4 + i * s * 0.2, -s * 0.08, s * 0.07, 0, 7); ctx.fill();
    ctx.fillStyle = "#9a5a32"; ctx.beginPath(); ctx.arc(-s * 0.4 + i * s * 0.2, -s * 0.08, s * 0.025, 0, 7); ctx.fill(); }
  ctx.fillStyle = "#9a5a32"; rr(-s * 0.5, -s * 0.25, s * 1.0, s * 0.05, s * 0.02);
  // hull: an old show cabinet, wider than tall, with a red show stripe
  ctx.fillStyle = "#c9b79c"; rr(-s * 0.36, -s * 0.72, s * 0.72, s * 0.48, s * 0.05);
  ctx.fillStyle = "#9c3a3f"; ctx.fillRect(-s * 0.36, -s * 0.5, s * 0.06, s * 0.04); ctx.fillRect(s * 0.3, -s * 0.5, s * 0.06, s * 0.04);
  ctx.fillStyle = "#9a5a32"; rr(-s * 0.39, -s * 0.76, s * 0.78, s * 0.06, s * 0.02);
  // marquee bulbs on the collar, one burnt out
  for (let i = 0; i < 6; i++) { ctx.fillStyle = i === 4 ? "#6b6250" : "#f2d27a"; ctx.beginPath(); ctx.arc(-s * 0.3 + i * s * 0.12, -s * 0.73, s * 0.018, 0, 7); ctx.fill(); }
  // dashboard screen shows battery
  const b = (st.needs.battery || 0) / 100;
  ctx.fillStyle = "#1d2228"; rr(-s * 0.22, -s * 0.62, s * 0.44, s * 0.16, s * 0.02);
  ctx.fillStyle = b < 0.2 ? "#e0455a" : "#7fe08a"; ctx.fillRect(-s * 0.18, -s * 0.58, s * 0.36 * b, s * 0.08);
  // repairs show as bolts
  for (let i = 0; i < Math.min(5, st.world.repairs || 0); i++) { ctx.fillStyle = "#777"; ctx.beginPath(); ctx.arc(-s * 0.28 + i * s * 0.14, -s * 0.33, s * 0.025, 0, 7); ctx.fill(); }
  // bow tie
  ctx.fillStyle = "#b0414b"; ctx.beginPath(); ctx.moveTo(0, -s * 0.8); ctx.lineTo(-s * 0.09, -s * 0.85); ctx.lineTo(-s * 0.09, -s * 0.75); ctx.closePath();
  ctx.moveTo(0, -s * 0.8); ctx.lineTo(s * 0.09, -s * 0.85); ctx.lineTo(s * 0.09, -s * 0.75); ctx.closePath(); ctx.fill();
  // yoke and a wide projector-box head with a rust brow
  ctx.fillStyle = "#7d858c"; ctx.fillRect(-s * 0.3, -s * 0.98, s * 0.04, s * 0.18); ctx.fillRect(s * 0.26, -s * 0.98, s * 0.04, s * 0.18);
  ctx.fillStyle = "#d8c7ab"; rr(-s * 0.27, -s * 1.12, s * 0.54, s * 0.28, s * 0.06);
  ctx.fillStyle = "#9a5a32"; ctx.beginPath(); ctx.arc(-s * 0.29, -s * 0.98, s * 0.05, 0, 7); ctx.arc(s * 0.29, -s * 0.98, s * 0.05, 0, 7); ctx.fill();
  ctx.fillRect(-s * 0.26, -s * 1.15, s * 0.52, s * 0.03);
  ctx.fillStyle = "#1d2228"; rr(-s * 0.23, -s * 1.08, s * 0.46, s * 0.19, s * 0.03);
  // two lens eyes of different sizes
  const eye = sleeping ? "#33424d" : st.mood === "muddled" ? "#e0a030" : "#2b9fd6";
  [[s * 0.11, s * 0.085], [-s * 0.11, s * 0.065]].forEach(([ex, er]) => {
    ctx.fillStyle = "#7d858c"; ctx.beginPath(); ctx.arc(ex, -s * 0.985, er, 0, 7); ctx.fill();
    ctx.fillStyle = "#10161c"; ctx.beginPath(); ctx.arc(ex, -s * 0.985, er * 0.78, 0, 7); ctx.fill();
    ctx.fillStyle = eye;
    if (sleeping) ctx.fillRect(ex - er * 0.5, -s * 0.99, er, s * 0.015);
    else { ctx.beginPath(); ctx.arc(ex, -s * 0.985, er * (st.mood === "muddled" && ex < 0 ? 0.25 : 0.42), 0, 7); ctx.fill(); }
  });
  // antenna with its bulb, and the old film reel
  ctx.strokeStyle = "#3a3a3a"; ctx.lineWidth = Math.max(1.5, s * 0.02); ctx.beginPath(); ctx.moveTo(s * 0.14, -s * 1.12); ctx.lineTo(s * 0.14, -s * 1.32); ctx.stroke();
  ctx.fillStyle = st.mood === "proud" ? "#f2c94c" : "#e0455a"; ctx.beginPath(); ctx.arc(s * 0.14, -s * 1.34, s * 0.035, 0, 7); ctx.fill();
  ctx.fillStyle = "#7d858c"; ctx.beginPath(); ctx.arc(-s * 0.1, -s * 1.2, s * 0.07, 0, 7); ctx.fill();
  ctx.fillStyle = "#1d2228"; for (let k = 0; k < 5; k++) { const a = k * 1.2566 + t / 900; ctx.beginPath(); ctx.arc(-s * 0.1 + Math.cos(a) * s * 0.038, -s * 1.2 + Math.sin(a) * s * 0.038, s * 0.014, 0, 7); ctx.fill(); }
  // grabber arms
  ctx.strokeStyle = "#7d858c"; ctx.lineWidth = Math.max(2, s * 0.045); ctx.lineCap = "round";
  const wave = st.mood === "lonely" ? Math.sin(t / 200) * 0.6 : 0;
  [[-1, wave], [1, 0]].forEach(([d, w]) => {
    const hx = d * s * 0.56, hy = -s * 0.42 - w * s * 0.3;
    ctx.beginPath(); ctx.moveTo(d * s * 0.38, -s * 0.66); ctx.lineTo(d * s * 0.5, -s * 0.56); ctx.lineTo(hx, hy); ctx.stroke();
    ctx.beginPath(); ctx.moveTo(hx, hy); ctx.lineTo(hx - s * 0.04, hy + s * 0.06); ctx.moveTo(hx, hy); ctx.lineTo(hx + s * 0.04, hy + s * 0.06); ctx.stroke();
  });
  ctx.lineCap = "butt";
  if (sleeping) { ctx.fillStyle = "#fff"; ctx.font = Math.round(s * 0.2) + "px sans-serif"; ctx.fillText("z", s * 0.35, -s * 1.25 - ((t / 40) % 20)); }
  ctx.restore();
}

window.BozoDraw = { drawSpec, drawScene, DETAILS };
