// Admin page: overview, AI key and cap, his memory file (export/import on the website, backups on the Mac),
// creator, wants, memories, lessons and logs. Works with the Mac server and with the website version.
"use strict";
const $ = (id) => document.getElementById(id);
const B = window.BOZO || { server: true, ready: Promise.resolve(true) };
const SERVER = !!B.server;
let token = SERVER ? sessionStorage.getItem("bozo_admin") || "" : "browser";

const SHARED = !!B.shared;
const MODE = SERVER ? "server" : SHARED ? "shared" : "browser";
document.querySelectorAll("[data-mode]").forEach((e) => { e.hidden = !e.dataset.mode.split(" ").includes(MODE); });
if (SHARED) {
  $("where").textContent = "The one shared Bozo that everyone visits. GitHub wakes him about every half hour; what you do here reaches him then.";
  $("vault-key").value = B.vaultKey();
  $("vault-form").addEventListener("submit", (e) => {
    e.preventDefault();
    B.setVaultKey($("vault-key").value.trim());
    $("vault-msg").textContent = "Saved in this browser only.";
    refresh();
  });
  $("vault-show").addEventListener("click", () => {
    const i = $("vault-key"); i.type = i.type === "password" ? "text" : "password";
    $("vault-show").textContent = i.type === "password" ? "show" : "hide";
  });
} else if (SERVER) {
  $("token-sec").hidden = false;
  $("token").value = token;
  $("where").textContent = "Bozo on this computer (python3 lostrobot.py).";
} else {
  $("where").textContent = "Bozo in this browser. Settings, his memory file, and everything he's been up to.";
}

function el(tag, text, cls) { const e = document.createElement(tag); if (text != null) e.textContent = text; if (cls) e.className = cls; return e; }
function btn(label, fn, cls) { const b = el("button", label); b.className = cls || "ghost"; b.type = "button"; b.addEventListener("click", fn); return b; }
function when(ts) {
  if (!ts) return "";
  const d = new Date(ts * 1000);
  return d.toLocaleDateString(undefined, { month: "short", day: "numeric" }) + " " + d.toLocaleTimeString(undefined, { hour: "2-digit", minute: "2-digit" });
}
function ago(ts) {
  const s = Date.now() / 1000 - ts;
  if (s < 3600) return Math.max(1, Math.round(s / 60)) + " min";
  if (s < 86400 * 2) return Math.round(s / 3600) + " h";
  return Math.round(s / 86400) + " days";
}

async function api(path, body) {
  const opt = { headers: { "X-Admin-Token": token } };
  if (body) { opt.method = "POST"; opt.headers["Content-Type"] = "application/json"; opt.body = JSON.stringify(body); }
  const r = await fetch(path, opt);
  if (r.status === 403) throw new Error("wrong token");
  return r.json();
}

// ------------------------------------------------------------ overview
function kpi(label, value, note) {
  const d = el("div", null, "kpi");
  d.appendChild(el("span", label, "k-label"));
  d.appendChild(el("strong", String(value)));
  if (note) d.appendChild(el("span", note, "k-note"));
  return d;
}

async function overview() {
  let st, state;
  try { st = await api("/api/admin/stats"); state = await (await fetch("/api/state")).json(); } catch (e) {
    $("kpis").textContent = SERVER ? "Paste the admin token above." : e.message;
    return false;
  }
  const k = $("kpis"); k.textContent = "";
  const extra = SERVER ? null : await B.command("stats").catch(() => null);
  k.appendChild(kpi("Mood", state.mood, state.action ? "doing: " + state.action.replace(/_/g, " ") : ""));
  k.appendChild(kpi("Memories", st.memories, st.active_racks + " on his racks"));
  k.appendChild(kpi("Waiting to check", st.queue, "lessons in the research line"));
  k.appendChild(kpi("Teachers today", st.teachers_today));
  const c = st.counters || {};
  k.appendChild(kpi("AI calls today", (c.llm_calls || 0) + (extra ? " / " + extra.ai_cap : ""), state.brain === "rules" ? "AI off: rules only" : "AI on"));
  k.appendChild(kpi("Lookups today", c.lookups || 0, (c.cache_hits || 0) + " from memory"));
  if (extra && extra.born_at) k.appendChild(kpi("Alive for", ago(extra.born_at), "since " + new Date(extra.born_at * 1000).toLocaleDateString()));
  if (extra) k.appendChild(kpi("Lessons", extra.lessons, extra.events + " events logged"));
  const n = $("adm-needs"); n.textContent = "";
  Object.entries(st.needs || {}).forEach(([name, v]) => {
    const d = el("div", null, "need");
    d.appendChild(el("span", name + " " + Math.round(v)));
    const bar = el("div", null, "bar"); const s = el("span"); s.style.width = Math.max(0, Math.min(100, v)) + "%";
    bar.appendChild(s); d.appendChild(bar); n.appendChild(d);
  });
  $("brain-line").textContent = "Brain: " + state.brain + ". " + (SERVER ? "" : SHARED ? "Lives on GitHub; this page shows his last save" + (extra && extra.last_ts ? " (" + ago(extra.last_ts) + " ago)" : "") + "." : "Runs in this browser and keeps living (catching up) while the page is closed.");
  $("stats").textContent = JSON.stringify(st, null, 2);
  return true;
}

// ------------------------------------------------------------ AI settings (website)
function loadAI() {
  if (SERVER || SHARED) return;
  const s = B.settings();
  $("ai-key").value = s.key;
  $("ai-cap").value = isNaN(s.cap) ? 200 : s.cap;
}
if (!SERVER) {
  loadAI();
  $("ai-show").addEventListener("click", () => {
    const i = $("ai-key"); i.type = i.type === "password" ? "text" : "password";
    $("ai-show").textContent = i.type === "password" ? "show" : "hide";
  });
  $("ai-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const key = $("ai-key").value.trim();
    const cap = Math.max(0, Math.min(5000, parseInt($("ai-cap").value, 10) || 0));
    if (key && !/^[A-Za-z0-9_.\-]{20,200}$/.test(key)) { $("ai-msg").textContent = "That doesn't look like an API key."; return; }
    try {
      const r = await B.saveSettings(key, cap);
      $("ai-msg").textContent = r.enabled ? "Saved. He can use the AI up to " + r.cap + " times a day." : "Saved. He runs on rules only.";
      overview();
    } catch (err) { $("ai-msg").textContent = err.message; }
  });
  $("ai-clear").addEventListener("click", async () => {
    $("ai-key").value = "";
    const r = await B.saveSettings("", parseInt($("ai-cap").value, 10) || 0).catch((e) => ({ error: e.message }));
    $("ai-msg").textContent = r.error || "Key removed from this browser. He runs on rules only.";
    overview();
  });

  // his memory file
  $("export").addEventListener("click", async () => {
    $("data-msg").textContent = "packing his memories…";
    try {
      const buf = await B.command("export");
      const a = el("a");
      a.href = URL.createObjectURL(new Blob([buf], { type: "application/octet-stream" }));
      a.download = "bozo-memory-" + new Date().toISOString().slice(0, 10) + ".db";
      document.body.appendChild(a); a.click(); a.remove();
      setTimeout(() => URL.revokeObjectURL(a.href), 5000);
      $("data-msg").textContent = "Saved " + a.download + " (" + Math.round(buf.byteLength / 1024) + " KB). Keep it somewhere safe.";
    } catch (err) { $("data-msg").textContent = "Export failed: " + err.message; }
  });
  $("import-file").addEventListener("change", async () => {
    const f = $("import-file").files[0];
    $("import-file").value = "";
    if (!f) return;
    if (!confirm("Replace the Bozo in this browser with " + f.name + "? Export first if you want to keep this one.")) return;
    $("data-msg").textContent = "moving him in…";
    try {
      const buf = await f.arrayBuffer();
      await B.command("import", { data: buf }, [buf]);
      $("data-msg").textContent = "Done. This is the Bozo from " + f.name + ", caught up to now.";
      refresh();
    } catch (err) { $("data-msg").textContent = "Couldn't import: " + err.message; }
  });
  $("reset").addEventListener("click", async () => {
    if (!confirm("Wipe Bozo in this browser and start a new one who knows nothing?")) return;
    if (!confirm("Really? This can't be undone unless you exported him.")) return;
    try { await B.command("reset"); $("data-msg").textContent = "A brand-new Bozo is waking up."; refresh(); } catch (err) { $("data-msg").textContent = err.message; }
  });
  if ($("export-shared")) $("export-shared").addEventListener("click", async () => {
    $("data-msg-shared").textContent = "fetching his memory from GitHub…";
    try {
      const buf = await B.command("export");
      const a = el("a");
      a.href = URL.createObjectURL(new Blob([buf], { type: "application/octet-stream" }));
      a.download = "bozo-memory-" + new Date().toISOString().slice(0, 10) + ".db";
      document.body.appendChild(a); a.click(); a.remove();
      setTimeout(() => URL.revokeObjectURL(a.href), 5000);
      $("data-msg-shared").textContent = "Saved " + a.download + " (" + Math.round(buf.byteLength / 1024) + " KB).";
    } catch (err) { $("data-msg-shared").textContent = "Couldn't download: " + err.message; }
  });
  $("sign-out").addEventListener("click", () => { B.signOut(); location.href = "index.html"; });
}

// ------------------------------------------------------------ backups (Mac)
async function backups() {
  if (!SERVER) return;
  const bl = $("backups"); bl.textContent = "";
  (await api("/api/admin/backups")).slice(0, 15).forEach((n) => {
    const li = el("li", n + " ");
    li.appendChild(btn("restore", async () => { if (confirm("Restore " + n + "? A safety copy is made first.")) { await api("/api/admin/restore", { name: n }); refresh(); } }));
    bl.appendChild(li);
  });
}
$("backup").addEventListener("click", async () => { await api("/api/admin/backup", {}); refresh(); });

// ------------------------------------------------------------ lessons, memories, wants
async function lessons() {
  const ll = $("lessons"); ll.textContent = "";
  const rows = await (await fetch("/api/wall")).json();
  if (!rows.length) ll.appendChild(el("li", "nobody has taught him anything yet."));
  rows.forEach((l) => {
    const li = el("li"); li.dataset.status = l.status;
    li.appendChild(el("div", "#" + l.id + " · " + l.name + " · " + when(l.at), "who"));
    const said = el("div", l.text, "said"); said.appendChild(el("span", l.badge, "badge b-" + l.status)); li.appendChild(said);
    if (l.reply) li.appendChild(el("div", l.reply, "bozo"));
    li.appendChild(btn("hide", async () => { await api("/api/admin/hide_lesson", { id: l.id }); refresh(); }));
    li.appendChild(btn("ban this visitor", async () => { if (confirm("Ban whoever wrote this and hide their lessons?")) { await api("/api/admin/ban", { id: l.id }); refresh(); } }));
    ll.appendChild(li);
  });
}

async function search() {
  const ul = $("mems"); ul.textContent = "";
  const rows = await api("/api/admin/memories?q=" + encodeURIComponent($("q").value));
  if (!rows.length) ul.appendChild(el("li", "no memories" + ($("q").value ? " match that." : " yet.")));
  rows.forEach((m) => {
    const li = el("li");
    li.appendChild(el("div", "#" + m.id + " " + m.kind + " / " + m.verdict + (m.hidden ? " (hidden)" : "") +
      (m.forgotten ? " (forgotten)" : "") + " · fuel " + m.fuel + " · strength " + m.strength + " · teachers " + m.teachers, "who"));
    li.appendChild(el("div", m.text, "said"));
    (m.sources || []).forEach((s) => { const a = el("a", s.title); if (/^https:\/\/(en\.wikipedia\.org|www\.wikidata\.org)\//.test(s.url)) { a.href = s.url; a.target = "_blank"; a.rel = "noopener noreferrer"; } li.appendChild(a); li.appendChild(el("span", " ")); });
    if (m.note) li.appendChild(el("div", "note: " + m.note, "bozo"));
    const tools = el("div", null, "tools");
    tools.appendChild(btn(m.hidden ? "unhide" : "hide", async () => { await api("/api/admin/hide", { id: m.id, hidden: !m.hidden }); search(); }));
    ["confirmed", "partly", "unclear", "uncheckable", "contradicted"].forEach((v) =>
      tools.appendChild(btn("→ " + v, async () => { await api("/api/admin/verdict", { id: m.id, verdict: v }); search(); })));
    tools.appendChild(btn("wipe", async () => { if (confirm("Wipe this memory for good (and its fuel)?")) { await api("/api/admin/wipe", { id: m.id }); search(); } }));
    li.appendChild(tools);
    ul.appendChild(li);
  });
}

async function loadWants() {
  const ul = $("wants"); ul.textContent = "";
  const rows = await api("/api/admin/wants");
  if (!rows.length) ul.appendChild(el("li", "he hasn't wished for anything yet."));
  rows.forEach((w) => {
    const li = el("li");
    li.appendChild(el("div", "#" + w.id + " [" + w.status + "] " + w.text, "said"));
    li.appendChild(el("div", "because " + w.why + (w.note ? " · " + w.note : ""), "who"));
    if (w.where) li.appendChild(el("div", (w.status === "open" ? "if you grant it, it appears " : "it's ") + w.where + " (" + w.does + ")", "who"));
    if (w.status === "open") {
      const note = el("input"); note.placeholder = "what you did (optional)"; note.maxLength = 140;
      li.appendChild(note);
      li.appendChild(btn("grant", async () => { await api("/api/admin/want", { id: w.id, grant: true, note: note.value }); refresh(); }));
      li.appendChild(btn("let it go", async () => { await api("/api/admin/want", { id: w.id, grant: false }); refresh(); }));
    }
    ul.appendChild(li);
  });
}

// ------------------------------------------------------------ logs
let logKind = "events";
let logOldest = null;
async function loadLog(more) {
  const ul = $("log");
  $("stats").hidden = logKind !== "counters";
  ul.hidden = logKind === "counters";
  $("log-more").hidden = logKind !== "events";
  if (logKind === "counters") return;
  if (!more) { ul.textContent = ""; logOldest = null; }
  const d = await api("/api/admin/events" + (more && logOldest ? "?before=" + logOldest : ""));
  const rows = logKind === "events" ? d.events : d.admin.map((a) => ({ at: a.at, type: a.action, text: a.target }));
  if (!rows.length && !more) ul.appendChild(el("li", "nothing yet."));
  rows.forEach((r) => {
    const li = el("li");
    li.appendChild(el("span", when(r.at), "t"));
    li.appendChild(el("span", r.type, "tag"));
    li.appendChild(el("span", r.text));
    ul.appendChild(li);
  });
  if (logKind === "events" && d.events.length) logOldest = d.events[d.events.length - 1].id;
  $("log-more").hidden = logKind !== "events" || d.events.length < 100;
}
document.querySelectorAll("[data-log]").forEach((b) => b.addEventListener("click", () => {
  document.querySelectorAll("[data-log]").forEach((x) => x.classList.toggle("on", x === b));
  logKind = b.dataset.log;
  loadLog(false);
}));
$("log-more").addEventListener("click", () => loadLog(true));

// ------------------------------------------------------------ creator, tell
$("creator").addEventListener("submit", async (e) => {
  e.preventDefault();
  try {
    await api("/api/admin/creator", { on: true, name: $("creator-name").value.slice(0, 24) });
    $("creator-msg").textContent = "done. open Bozo's page in this browser and he'll know you.";
  } catch (err) { $("creator-msg").textContent = err.message; }
});
$("creator-off").addEventListener("click", async () => {
  try {
    await api("/api/admin/creator", { on: false });
    $("creator-msg").textContent = "he won't recognise any browser as his creator now.";
  } catch (err) { $("creator-msg").textContent = err.message; }
});
$("tell").addEventListener("submit", async (e) => {
  e.preventDefault();
  try {
    const r = await api("/api/admin/tell", { text: $("tell-text").value.slice(0, 140) });
    $("tell-msg").textContent = r.ok ? "told him." : "he couldn't take that in (" + (r.error || "?") + ").";
    if (r.ok) { $("tell-text").value = ""; loadLog(false); }
  } catch (err) { $("tell-msg").textContent = err.message; }
});
$("search").addEventListener("submit", (e) => { e.preventDefault(); search(); });

async function refresh() {
  if (!(await overview())) return;
  await Promise.all([backups(), loadWants(), search(), lessons(), loadLog(false)]).catch((e) => console.error(e));
}

if (SERVER) {
  $("tok").addEventListener("submit", (e) => { e.preventDefault(); token = $("token").value; sessionStorage.setItem("bozo_admin", token); refresh(); });
  if (token) refresh();
} else {
  B.ready.then(refresh);
  setInterval(overview, 30000);
}
