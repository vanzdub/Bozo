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
  (spec.objects || []).forEach((o) => {
    const fn = SHAPES[o.s] || SHAPES.blob;
    ctx.save();
    ctx.translate(o.x * w, o.y * h); ctx.rotate(o.rot || 0); ctx.translate(-o.x * w, -o.y * h);
    if (spec.scene && !spec.scene.water && o.y > spec.scene.horizon - o.r * 1.2 && o.y < spec.scene.horizon) {   // a little shadow
      ctx.fillStyle = "rgba(60,40,30,0.18)"; ctx.beginPath();
      ctx.ellipse(o.x * w, spec.scene.horizon * h + 2, o.r * size * 0.7, o.r * size * 0.1, 0, 0, 7); ctx.fill();
    }
    fn(ctx, o.x * w, o.y * h, o.r * size, rnd, { color: o.c, wobble: wobble * 3, size: o.r * size, passes: spec.style === "bright" ? 2 : 3, f: o.f, txt: o.txt });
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
  const sleeping = st.action === "sleep";
  const bob = sleeping ? 0 : Math.sin(t / 300) * s * 0.03;
  const lean = st.mood === "lonely" || st.mood === "wistful" ? -0.08 : st.mood === "proud" ? 0.05 : 0;
  ctx.save(); ctx.translate(x, y + bob); ctx.rotate(lean);
  // treads
  ctx.fillStyle = "#3b3b3b"; ctx.fillRect(-s * 0.45, -s * 0.12, s * 0.9, s * 0.16);
  // body
  ctx.fillStyle = "#c9b79c"; ctx.fillRect(-s * 0.35, -s * 0.7, s * 0.7, s * 0.58);
  ctx.fillStyle = "#a8957a"; ctx.fillRect(-s * 0.35, -s * 0.7, s * 0.7, s * 0.06);
  // chest screen shows battery
  const b = (st.needs.battery || 0) / 100;
  ctx.fillStyle = "#222"; ctx.fillRect(-s * 0.2, -s * 0.55, s * 0.4, s * 0.12);
  ctx.fillStyle = b < 0.2 ? "#e0455a" : "#7fe08a"; ctx.fillRect(-s * 0.18, -s * 0.53, s * 0.36 * b, s * 0.08);
  // repairs show as bolts
  for (let i = 0; i < Math.min(5, st.world.repairs || 0); i++) { ctx.fillStyle = "#777"; ctx.beginPath(); ctx.arc(-s * 0.28 + i * s * 0.14, -s * 0.22, s * 0.025, 0, 7); ctx.fill(); }
  // head
  ctx.fillStyle = "#d8c7ab"; ctx.fillRect(-s * 0.28, -s * 1.05, s * 0.56, s * 0.34);
  ctx.strokeStyle = "#6b5b4b"; ctx.lineWidth = 2; ctx.strokeRect(-s * 0.28, -s * 1.05, s * 0.56, s * 0.34);
  // eyes
  ctx.fillStyle = sleeping ? "#6b5b4b" : st.mood === "muddled" ? "#e0a030" : "#2b9fd6";
  if (sleeping) { ctx.fillRect(-s * 0.18, -s * 0.9, s * 0.12, s * 0.02); ctx.fillRect(s * 0.06, -s * 0.9, s * 0.12, s * 0.02); }
  else { ctx.beginPath(); ctx.arc(-s * 0.12, -s * 0.9, s * 0.06, 0, 7); ctx.arc(s * 0.12, -s * 0.9, s * (st.mood === "muddled" ? 0.035 : 0.06), 0, 7); ctx.fill(); }
  // little antenna on his head
  ctx.strokeStyle = "#6b5b4b"; ctx.beginPath(); ctx.moveTo(0, -s * 1.05); ctx.lineTo(s * 0.05, -s * 1.2); ctx.stroke();
  ctx.fillStyle = st.mood === "proud" ? "#f2c94c" : "#e0455a"; ctx.beginPath(); ctx.arc(s * 0.05, -s * 1.22, s * 0.035, 0, 7); ctx.fill();
  // arms
  ctx.strokeStyle = "#8d7d66"; ctx.lineWidth = Math.max(2, s * 0.05);
  const wave = st.mood === "lonely" ? Math.sin(t / 200) * 0.6 : 0;
  ctx.beginPath(); ctx.moveTo(-s * 0.35, -s * 0.5); ctx.lineTo(-s * 0.55, -s * 0.3 - wave * s * 0.3); ctx.stroke();
  ctx.beginPath(); ctx.moveTo(s * 0.35, -s * 0.5); ctx.lineTo(s * 0.55, -s * 0.3); ctx.stroke();
  if (sleeping) { ctx.fillStyle = "#fff"; ctx.font = Math.round(s * 0.2) + "px sans-serif"; ctx.fillText("z", s * 0.35, -s * 1.15 - ((t / 40) % 20)); }
  ctx.restore();
}

window.BozoDraw = { drawSpec, drawScene };
