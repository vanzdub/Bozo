// Admin page: review, hide and wipe memories, override verdicts, ban, back up and restore.
"use strict";
const $ = (id) => document.getElementById(id);
let token = sessionStorage.getItem("bozo_admin") || "";
$("token").value = token;

function el(tag, text) { const e = document.createElement(tag); if (text != null) e.textContent = text; return e; }
function btn(label, fn) { const b = el("button", label); b.className = "ghost"; b.type = "button"; b.addEventListener("click", fn); return b; }

async function api(path, body) {
  const opt = { headers: { "X-Admin-Token": token } };
  if (body) { opt.method = "POST"; opt.headers["Content-Type"] = "application/json"; opt.body = JSON.stringify(body); }
  const r = await fetch(path, opt);
  if (r.status === 403) throw new Error("wrong token");
  return r.json();
}

async function refresh() {
  try {
    $("stats").textContent = JSON.stringify(await api("/api/admin/stats"), null, 2);
  } catch (e) { $("stats").textContent = e.message; return; }
  const bl = $("backups"); bl.textContent = "";
  (await api("/api/admin/backups")).slice(0, 15).forEach((n) => {
    const li = el("li", n + " ");
    li.appendChild(btn("restore", async () => { if (confirm("Restore " + n + "? A safety copy is made first.")) { await api("/api/admin/restore", { name: n }); refresh(); } }));
    bl.appendChild(li);
  });
  await loadWants();
  await search();
  const ll = $("lessons"); ll.textContent = "";
  (await (await fetch("/api/wall")).json()).forEach((l) => {
    const li = el("li", "#" + l.id + " [" + l.status + "] " + l.text + " — " + l.name + " ");
    li.appendChild(btn("hide", async () => { await api("/api/admin/hide_lesson", { id: l.id }); refresh(); }));
    li.appendChild(btn("ban this visitor", async () => { if (confirm("Ban whoever wrote this and hide their lessons?")) { await api("/api/admin/ban", { id: l.id }); refresh(); } }));
    ll.appendChild(li);
  });
}

async function search() {
  const ul = $("mems"); ul.textContent = "";
  const rows = await api("/api/admin/memories?q=" + encodeURIComponent($("q").value));
  rows.forEach((m) => {
    const li = el("li");
    li.appendChild(el("div", "#" + m.id + " " + m.kind + " / " + m.verdict + (m.hidden ? " (hidden)" : "") +
      (m.forgotten ? " (forgotten)" : "") + " · fuel " + m.fuel + " · strength " + m.strength + " · teachers " + m.teachers));
    li.appendChild(el("div", m.text));
    (m.sources || []).forEach((s) => { const a = el("a", s.title); if (/^https:\/\/(en\.wikipedia\.org|www\.wikidata\.org)\//.test(s.url)) { a.href = s.url; a.target = "_blank"; a.rel = "noopener noreferrer"; } li.appendChild(a); li.appendChild(el("span", " ")); });
    if (m.note) li.appendChild(el("div", "note: " + m.note));
    li.appendChild(btn(m.hidden ? "unhide" : "hide", async () => { await api("/api/admin/hide", { id: m.id, hidden: !m.hidden }); search(); }));
    ["confirmed", "partly", "unclear", "uncheckable", "contradicted"].forEach((v) =>
      li.appendChild(btn("→ " + v, async () => { await api("/api/admin/verdict", { id: m.id, verdict: v }); search(); })));
    li.appendChild(btn("wipe", async () => { if (confirm("Wipe this memory for good (and its fuel)?")) { await api("/api/admin/wipe", { id: m.id }); search(); } }));
    ul.appendChild(li);
  });
}

$("tok").addEventListener("submit", (e) => { e.preventDefault(); token = $("token").value; sessionStorage.setItem("bozo_admin", token); refresh(); });
$("search").addEventListener("submit", (e) => { e.preventDefault(); search(); });
$("backup").addEventListener("click", async () => { await api("/api/admin/backup", {}); refresh(); });
if (token) refresh();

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

async function loadWants() {
  const ul = $("wants"); ul.textContent = "";
  const rows = await api("/api/admin/wants");
  if (!rows.length) ul.appendChild(el("li", "he hasn't wished for anything yet."));
  rows.forEach((w) => {
    const li = el("li");
    li.appendChild(el("div", "#" + w.id + " [" + w.status + "] " + w.text));
    li.appendChild(el("div", "because " + w.why + (w.note ? " · " + w.note : "")));
    if (w.where) li.appendChild(el("div", (w.status === "open" ? "if you grant it, it appears " : "it's ") + w.where + " (" + w.does + ")"));
    if (w.status === "open") {
      const note = el("input"); note.placeholder = "what you did (optional)"; note.maxLength = 140;
      li.appendChild(note);
      li.appendChild(btn("grant", async () => { await api("/api/admin/want", { id: w.id, grant: true, note: note.value }); refresh(); }));
      li.appendChild(btn("let it go", async () => { await api("/api/admin/want", { id: w.id, grant: false }); refresh(); }));
    }
    ul.appendChild(li);
  });
}
$("tell").addEventListener("submit", async (e) => {
  e.preventDefault();
  try {
    const r = await api("/api/admin/tell", { text: $("tell-text").value.slice(0, 140) });
    $("tell-msg").textContent = r.ok ? "told him." : "he couldn't take that in (" + (r.error || "?") + ").";
    if (r.ok) $("tell-text").value = "";
  } catch (err) { $("tell-msg").textContent = err.message; }
});
