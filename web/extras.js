// Explore modules for the main page (2026-12-05): lighting that follows his Mars day,
// a live strip of what he just did, search, a welcome for first visits, optional sound,
// his memory map and his question board. All read-only: nothing here changes Bozo.
(function () {
  "use strict";
  const $ = (id) => document.getElementById(id);
  const store = {
    get(k) { try { return localStorage.getItem(k); } catch (e) { return null; } },
    set(k, v) { try { localStorage.setItem(k, v); } catch (e) { /* private mode */ } },
  };
  function el(tag, cls, text) {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }
  function ago(ts) {
    const s = Math.max(0, Date.now() / 1000 - ts);
    if (s < 60) return "just now";
    if (s < 3600) return Math.round(s / 60) + " min ago";
    if (s < 86400) return Math.round(s / 3600) + " h ago";
    return Math.round(s / 86400) + " d ago";
  }
  async function getJSON(url) {
    const r = await fetch(url);
    if (!r.ok) throw new Error(r.status);
    return r.json();
  }
  const isOpen = (tabId) => { const t = $(tabId); return t && t.getAttribute("aria-selected") === "true"; };

  // ------------------------------------------------------------ 1. lighting that follows his day
  // Mars sunsets really are blue, so dusk leans blue; Mars daytime sky is butterscotch.
  const LIGHT = {
    dawn:  { a: "rgba(236, 120, 70, 0.38)", b: "rgba(150, 90, 200, 0.22)", c: "rgba(255, 190, 120, 0.12)" },
    day:   { a: "rgba(214, 140, 70, 0.32)", b: "rgba(120, 100, 200, 0.14)", c: "rgba(70, 180, 180, 0.16)" },
    dusk:  { a: "rgba(200, 90, 50, 0.26)", b: "rgba(70, 120, 230, 0.34)", c: "rgba(90, 160, 230, 0.14)" },
    night: { a: "rgba(150, 60, 40, 0.16)", b: "rgba(70, 60, 190, 0.26)", c: "rgba(40, 110, 150, 0.10)" },
  };
  function phase(hhmm, night) {
    const h = parseInt(String(hhmm || "").split(":")[0], 10);
    if (isNaN(h)) return night ? "night" : "day";
    if (h >= 5 && h < 8) return "dawn";
    if (h >= 8 && h < 17) return "day";
    if (h >= 17 && h < 20) return "dusk";
    return "night";
  }
  function light(st) {
    const p = phase(st.mars && st.mars.time, st.night);
    const L = LIGHT[p], root = document.documentElement;
    root.style.setProperty("--glow-a", L.a);
    root.style.setProperty("--glow-b", L.b);
    root.style.setProperty("--glow-c", L.c);
    root.dataset.phase = p;
    root.dataset.asleep = st.action === "sleep" ? "1" : "0";
  }

  // ------------------------------------------------------------ 2. live strip
  let lastTop = "";
  function strip(st) {
    const ol = $("live-strip");
    const ev = (st.events || []).slice(0, 3);
    const key = ev.map((e) => e.t + e.text).join("|");
    if (key === lastTop) { refreshTimes(); return; }
    const fresh = lastTop !== "";
    lastTop = key;
    ol.textContent = "";
    ev.forEach((e, i) => {
      const li = el("li", i === 0 && fresh ? "new" : "");
      li.append(el("span", "ls-dot"), el("span", "ls-text", e.text));
      const t = el("time", "ls-time", ago(e.t)); t.dataset.t = e.t;
      li.append(t);
      ol.append(li);
    });
  }
  function refreshTimes() { document.querySelectorAll("#live-strip time").forEach((t) => { t.textContent = ago(+t.dataset.t); }); }

  // ------------------------------------------------------------ 5. sound (off until you turn it on)
  const sound = { on: false, ctx: null, hum: null, lastThought: "" };
  function startAudio() {
    if (sound.ctx) { sound.ctx.resume(); return; }
    const AC = window.AudioContext || window.webkitAudioContext;
    if (!AC) return;
    const ctx = new AC(), master = ctx.createGain();
    master.gain.value = 0; master.connect(ctx.destination);
    const lp = ctx.createBiquadFilter(); lp.type = "lowpass"; lp.frequency.value = 220; lp.connect(master);
    [55, 55.4, 110.3].forEach((f, i) => {
      const o = ctx.createOscillator(), g = ctx.createGain();
      o.type = i === 2 ? "triangle" : "sine"; o.frequency.value = f; g.gain.value = i === 2 ? 0.12 : 0.5;
      o.connect(g); g.connect(lp); o.start();
    });
    // a slow breath in the hum
    const lfo = ctx.createOscillator(), lg = ctx.createGain();
    lfo.frequency.value = 0.07; lg.gain.value = 60; lfo.connect(lg); lg.connect(lp.frequency); lfo.start();
    sound.ctx = ctx; sound.hum = master;
  }
  function setSound(on) {
    sound.on = on;
    const b = $("sound-toggle");
    b.setAttribute("aria-pressed", on ? "true" : "false");
    b.title = on ? "Sound is on. Click to turn it off." : "Sound is off. Turn on a quiet room hum and his beeps.";
    store.set("bozo-sound", on ? "1" : "0");
    if (on) startAudio();
    if (sound.ctx) sound.hum.gain.setTargetAtTime(on ? 0.035 : 0, sound.ctx.currentTime, 0.6);
  }
  function beep() {
    if (!sound.on || !sound.ctx) return;
    const ctx = sound.ctx, t0 = ctx.currentTime;
    const notes = [660, 880, 990, 740, 1175];
    const n = 2 + Math.floor(Math.random() * 2);
    for (let i = 0; i < n; i++) {
      const o = ctx.createOscillator(), g = ctx.createGain(), t = t0 + i * 0.11;
      o.type = "square"; o.frequency.value = notes[Math.floor(Math.random() * notes.length)];
      g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(0.025, t + 0.01); g.gain.exponentialRampToValueAtTime(0.0001, t + 0.09);
      o.connect(g); g.connect(ctx.destination); o.start(t); o.stop(t + 0.1);
    }
  }
  $("sound-toggle").addEventListener("click", () => setSound(!sound.on));
  window.addEventListener("bozo-talk", (e) => { if (e.detail && !e.detail.typing) beep(); });   // he beeps as he speaks
  if (store.get("bozo-sound") === "1") {
    // browsers only allow sound after a click: switch it back on with the first one
    $("sound-toggle").setAttribute("aria-pressed", "true");
    const once = () => { setSound(true); window.removeEventListener("pointerdown", once); window.removeEventListener("keydown", once); };
    window.addEventListener("pointerdown", once); window.addEventListener("keydown", once);
  }

  // one shared poll for lighting, the strip and beeps
  async function tick() {
    let st;
    try { st = await getJSON("/api/state"); } catch (e) { return; }
    light(st);
    strip(st);
    if (sound.lastThought && st.thought !== sound.lastThought) beep();
    sound.lastThought = st.thought;
  }
  tick();
  setInterval(tick, 15000);
  setInterval(refreshTimes, 30000);

  // ------------------------------------------------------------ 3. search
  const sOut = $("search-out"), sQ = $("search-q"), sClear = $("search-clear");
  const TYPE = { memory: "memory", lesson: "lesson", diary: "diary", dream: "dream" };
  let sTimer = null, sSeq = 0;
  function mark(text, terms) {
    const frag = document.createDocumentFragment();
    if (!terms.length) { frag.append(text); return frag; }
    const re = new RegExp("(" + terms.map((t) => t.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("|") + ")", "ig");
    let last = 0;
    text.replace(re, (m, _g, i) => { frag.append(text.slice(last, i), el("mark", null, m)); last = i + m.length; return m; });
    frag.append(text.slice(last));
    return frag;
  }
  async function runSearch() {
    const q = sQ.value.trim();
    sClear.hidden = !q;
    if (q.length < 2) { sOut.hidden = true; sOut.textContent = ""; return; }
    const seq = ++sSeq;
    let d;
    try { d = await getJSON("/api/search?q=" + encodeURIComponent(q)); } catch (e) { return; }
    if (seq !== sSeq) return;
    sOut.hidden = false; sOut.textContent = "";
    const terms = q.toLowerCase().split(/\s+/).filter((w) => w.length > 2);
    if (!d.results.length) { sOut.append(el("p", "muted", "He doesn't remember anything about “" + d.q + "” yet. Teach him?")); return; }
    sOut.append(el("p", "search-count", d.results.length + (d.results.length === 1 ? " thing" : " things") + " he remembers"));
    const ul = el("ul", "search-list");
    for (const r of d.results) {
      const li = el("li", "sr sr-" + r.type + (r.forgotten ? " forgotten" : ""));
      const top = el("div", "sr-top");
      top.append(el("span", "sr-type", TYPE[r.type] || r.type));
      if (r.verdict && r.type !== "diary") top.append(el("span", "badge b-" + r.verdict, r.verdict));
      if (r.forgotten) top.append(el("span", "sr-faded", "forgotten"));
      li.append(top);
      const p = el("p", "sr-text"); p.append(mark(r.text.length > 240 ? r.text.slice(0, 240) + "…" : r.text, terms));
      li.append(p);
      li.append(el("div", "sr-meta", (r.type === "diary" ? "sol " + r.sol : (r.by ? "from " + r.by : "")) + " · " + ago(r.at)));
      ul.append(li);
    }
    sOut.append(ul);
  }
  sQ.addEventListener("input", () => { clearTimeout(sTimer); sTimer = setTimeout(runSearch, 250); });
  $("search-form").addEventListener("submit", (e) => { e.preventDefault(); runSearch(); });
  sClear.addEventListener("click", () => { sQ.value = ""; runSearch(); sQ.focus(); });
  sQ.addEventListener("keydown", (e) => { if (e.key === "Escape") { sQ.value = ""; runSearch(); } });

  // ------------------------------------------------------------ 4. welcome
  if (store.get("bozo-welcomed") !== "1") $("welcome").hidden = false;
  $("welcome-ok").addEventListener("click", () => {
    store.set("bozo-welcomed", "1");
    $("welcome").hidden = true;
    if (window.bozoUI) window.bozoUI.select("tab-teach");
  });

  // ------------------------------------------------------------ 6. memory map
  const map = { nodes: [], edges: [], pos: new Map(), sel: null, loaded: 0, w: 800, h: 560 };
  const cv = $("map"), cx = cv.getContext("2d");
  const COLOR = { ok: "#7fd3a0", warn: "#e8c06a", soft: "#b4b0f0", dream: "#f09ac0" };
  function colorOf(n) {
    if (n.kind === "dream" || n.kind === "belief") return COLOR.dream;
    if (["confirmed", "correction", "remembered"].includes(n.verdict)) return COLOR.ok;
    if (["partly", "unclear", "unverified", "checking", "pending"].includes(n.verdict)) return COLOR.warn;
    return COLOR.soft;
  }
  function hash(n) { let h = 2166136261; const s = String(n); for (let i = 0; i < s.length; i++) { h ^= s.charCodeAt(i); h = Math.imul(h, 16777619); } return (h >>> 0) / 4294967295; }
  function layout() {
    const W = map.w, H = map.h, N = map.nodes.length;
    const P = map.nodes.map((n) => {
      const old = map.pos.get(n.id);
      return old ? { ...old } : { x: W * (0.1 + 0.8 * hash(n.id)), y: H * (0.1 + 0.8 * hash(n.id + "y")) };
    });
    const idx = new Map(map.nodes.map((n, i) => [n.id, i]));
    const E = map.edges.map((e) => [idx.get(e.a), idx.get(e.b)]).filter(([a, b]) => a != null && b != null);
    const k = Math.sqrt((W * H) / Math.max(N, 1)) * 0.6;
    for (let it = 0; it < 220; it++) {
      const D = P.map(() => ({ x: 0, y: 0 }));
      for (let i = 0; i < N; i++) for (let j = i + 1; j < N; j++) {
        let dx = P[i].x - P[j].x, dy = P[i].y - P[j].y; const d2 = dx * dx + dy * dy + 0.01, d = Math.sqrt(d2);
        const f = (k * k) / d2; dx /= d; dy /= d;
        D[i].x += dx * f; D[i].y += dy * f; D[j].x -= dx * f; D[j].y -= dy * f;
      }
      for (const [a, b] of E) {
        let dx = P[a].x - P[b].x, dy = P[a].y - P[b].y; const d = Math.sqrt(dx * dx + dy * dy) + 0.01;
        const f = (d * d) / k / 8; dx /= d; dy /= d;
        D[a].x -= dx * f; D[a].y -= dy * f; D[b].x += dx * f; D[b].y += dy * f;
      }
      const temp = 20 * (1 - it / 220) + 0.5;
      for (let i = 0; i < N; i++) {
        D[i].x += (W / 2 - P[i].x) * 0.02; D[i].y += (H / 2 - P[i].y) * 0.02;   // gentle pull to the middle
        const d = Math.sqrt(D[i].x * D[i].x + D[i].y * D[i].y) + 0.01, m = Math.min(d, temp);
        P[i].x = Math.min(W - 24, Math.max(24, P[i].x + (D[i].x / d) * m));
        P[i].y = Math.min(H - 24, Math.max(24, P[i].y + (D[i].y / d) * m));
      }
    }
    map.pos = new Map(map.nodes.map((n, i) => [n.id, P[i]]));
  }
  function sizeCanvas() {
    const r = cv.getBoundingClientRect(), dpr = Math.min(2, window.devicePixelRatio || 1);
    if (!r.width) return false;
    map.w = r.width; map.h = r.width * 0.7;
    cv.width = Math.round(map.w * dpr); cv.height = Math.round(map.h * dpr);
    cv.style.height = map.h + "px";
    cx.setTransform(dpr, 0, 0, dpr, 0, 0);
    return true;
  }
  let twinkle = 0;
  function draw() {
    const W = map.w, H = map.h;
    cx.clearRect(0, 0, W, H);
    // faint background stars
    for (let i = 0; i < 70; i++) {
      cx.fillStyle = "rgba(255,255,255," + (0.08 + 0.1 * hash(i + "s")) + ")";
      cx.fillRect(hash(i + "a") * W, hash(i + "b") * H, 1, 1);
    }
    const sel = map.sel, near = new Set();
    for (const e of map.edges) {
      const a = map.pos.get(e.a), b = map.pos.get(e.b);
      if (!a || !b) continue;
      const hot = sel && (e.a === sel.id || e.b === sel.id);
      if (hot) { near.add(e.a); near.add(e.b); }
      cx.strokeStyle = hot ? "rgba(255,220,180,0.55)" : "rgba(255,255,255," + Math.min(0.06 + e.w * 0.04, 0.2) + ")";
      cx.lineWidth = hot ? 1.4 : 1;
      cx.beginPath(); cx.moveTo(a.x, a.y); cx.lineTo(b.x, b.y); cx.stroke();
    }
    for (const n of map.nodes) {
      const p = map.pos.get(n.id); if (!p) continue;
      const r = 2.2 + 4.5 * Math.max(0.15, n.strength), col = colorOf(n);
      const tw = 0.85 + 0.15 * Math.sin(twinkle / 30 + hash(n.id) * 6.28);
      const dim = sel && n.id !== sel.id && !near.has(n.id) ? 0.35 : 1;
      cx.globalAlpha = dim * tw;
      const g = cx.createRadialGradient(p.x, p.y, 0, p.x, p.y, r * 4);
      g.addColorStop(0, col); g.addColorStop(1, "rgba(0,0,0,0)");
      cx.fillStyle = g; cx.beginPath(); cx.arc(p.x, p.y, r * 4, 0, 6.29); cx.fill();
      cx.fillStyle = "#fff"; cx.beginPath(); cx.arc(p.x, p.y, r * 0.55, 0, 6.29); cx.fill();
      cx.globalAlpha = 1;
      if ((sel && (n.id === sel.id || near.has(n.id))) || map.nodes.length <= 24) {
        cx.fillStyle = "rgba(236,231,225," + (dim < 1 ? 0.4 : 0.85) + ")";
        cx.font = "11px -apple-system, system-ui, sans-serif";
        cx.fillText(n.topic || "", p.x + r + 5, p.y + 4);
      }
    }
    if (sel) { const p = map.pos.get(sel.id); if (p) { cx.strokeStyle = "#fff"; cx.lineWidth = 1.5; cx.beginPath(); cx.arc(p.x, p.y, 11, 0, 6.29); cx.stroke(); } }
  }
  function animate() {
    if (!isOpen("tab-map") || document.hidden) { map.anim = null; return; }
    twinkle++;
    if (!window.matchMedia("(prefers-reduced-motion: reduce)").matches || twinkle < 2) draw();
    map.anim = requestAnimationFrame(animate);
  }
  function pickAt(x, y) {
    let best = null, bd = 22 * 22;
    for (const n of map.nodes) { const p = map.pos.get(n.id); if (!p) continue; const d = (p.x - x) ** 2 + (p.y - y) ** 2; if (d < bd) { bd = d; best = n; } }
    return best;
  }
  function showInfo(n) {
    const box = $("map-info"); box.textContent = "";
    if (!n) { box.append(el("span", "muted", "Tap a star.")); return; }
    box.append(el("b", null, n.topic || "a memory"), el("p", null, n.text));
    const links = map.edges.filter((e) => e.a === n.id || e.b === n.id)
      .map((e) => { const o = map.nodes.find((x) => x.id === (e.a === n.id ? e.b : e.a)); return o ? o.topic : null; }).filter(Boolean);
    box.append(el("div", "muted", "from " + n.by + " · " + ago(n.at) + (links.length ? " · linked to " + [...new Set(links)].slice(0, 5).join(", ") : "")));
  }
  cv.addEventListener("click", (e) => {
    const r = cv.getBoundingClientRect();
    map.sel = pickAt(e.clientX - r.left, e.clientY - r.top);
    showInfo(map.sel); draw();
  });
  cv.addEventListener("mousemove", (e) => {
    const r = cv.getBoundingClientRect();
    cv.style.cursor = pickAt(e.clientX - r.left, e.clientY - r.top) ? "pointer" : "default";
  });
  async function loadMap(force) {
    if (!force && Date.now() - map.loaded < 120000 && map.nodes.length) { if (sizeCanvas()) draw(); return; }
    let d;
    try { d = await getJSON("/api/map"); } catch (e) { return; }
    map.loaded = Date.now();
    map.nodes = d.nodes; map.edges = d.edges;
    $("map-empty").hidden = d.nodes.length > 0;
    if (!sizeCanvas()) return;
    layout(); draw();
    if (map.sel) map.sel = map.nodes.find((n) => n.id === map.sel.id) || null;
  }
  window.addEventListener("resize", () => { if (isOpen("tab-map") && sizeCanvas()) { layout(); draw(); } });

  // ------------------------------------------------------------ 7. question board
  function answer(topic) {
    if (window.bozoUI) window.bozoUI.select("tab-teach");
    const box = $("lesson");
    const art = /^[aeiou]/i.test(topic) ? "An " : "A ";
    box.value = art + topic + " is ";
    box.focus();
    box.setSelectionRange(box.value.length, box.value.length);
    box.scrollIntoView({ block: "center", behavior: "smooth" });
  }
  async function loadQuestions() {
    let d;
    try { d = await getJSON("/api/questions"); } catch (e) { return; }
    const now = $("q-now"); now.textContent = "";
    now.hidden = !d.now;
    if (d.now) {
      now.append(el("span", "q-label", "Asking right now"), el("q", "q-big", d.now.text));
      const b = el("button", null, "Answer him"); b.type = "button";
      b.addEventListener("click", () => answer(d.now.topic));
      now.append(b);
    }
    const ul = $("q-still"); ul.textContent = "";
    if (!d.wondering.length) ul.append(el("li", "muted", "Nothing else right now."));
    for (const w of d.wondering) {
      const li = el("li");
      li.append(el("span", null, w.text));
      const b = el("button", "ghost", "answer"); b.type = "button";
      b.addEventListener("click", () => answer(w.topic));
      li.append(b); ul.append(li);
    }
    const done = $("q-answered"); done.textContent = "";
    if (!d.answered.length) done.append(el("li", "muted", "Nobody has answered one yet."));
    for (const a of d.answered) {
      const li = el("li"); li.append(el("span", null, a.text), el("span", "muted", " · " + ago(a.at))); done.append(li);
    }
  }

  // load a module's data when its tab opens
  function onTab(id) {
    if (id === "tab-map") { requestAnimationFrame(() => { loadMap(); if (!map.anim) animate(); }); }
    if (id === "tab-questions") loadQuestions();
  }
  document.addEventListener("bozo-tab", (e) => onTab(e.detail));
  const open = document.querySelector('.tabs [aria-selected="true"]');
  if (open) onTab(open.id);
  setInterval(() => { if (isOpen("tab-questions")) loadQuestions(); if (isOpen("tab-map")) loadMap(true); }, 120000);
})();
