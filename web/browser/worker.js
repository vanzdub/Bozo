// Bozo's brain in the browser: the same Python code as the Mac version (robot/), run by Pyodide.
// His memory is an SQLite file kept in this browser's IndexedDB. Nothing is sent to any server
// except the fixed research lookups (Wikipedia, Wikidata) and, only if you added a key, Google's AI.
/* global importScripts, loadPyodide */
"use strict";

const PYODIDE = "https://cdn.jsdelivr.net/pyodide/v0.27.8/full/";
const ROOT = new URL("../../", self.location.href).href;    // the repository root on GitHub Pages
const DB = "/home/pyodide/robot.db";
const TICK_MS = 20000;                                       // like config.LOOP_SECONDS

let py = null;
let started = null;
let settings = { key: "", cap: 200 };

function say(text, bad) { postMessage({ type: "status", text, bad: !!bad }); }

// ------------------------------------------------------------ IndexedDB (his memory on this device)
function idb() {
  return new Promise((res, rej) => {
    const r = indexedDB.open("bozo", 1);
    r.onupgradeneeded = () => r.result.createObjectStore("files");
    r.onsuccess = () => res(r.result);
    r.onerror = () => rej(r.error);
  });
}
async function idbGet(key) {
  const db = await idb();
  return new Promise((res, rej) => {
    const r = db.transaction("files").objectStore("files").get(key);
    r.onsuccess = () => res(r.result);
    r.onerror = () => rej(r.error);
  });
}
async function idbPut(key, value) {
  const db = await idb();
  return new Promise((res, rej) => {
    const tx = db.transaction("files", "readwrite");
    tx.objectStore("files").put(value, key);
    tx.oncomplete = () => res();
    tx.onerror = () => rej(tx.error);
  });
}
function randomHex(n) {
  const a = new Uint8Array(n);
  crypto.getRandomValues(a);
  return Array.from(a).map((b) => b.toString(16).padStart(2, "0")).join("");
}

// ------------------------------------------------------------ start up
async function start() {
  say("loading Bozo's brain (the first visit downloads about 15 MB)…");
  importScripts(PYODIDE + "pyodide.js");
  py = await loadPyodide({ indexURL: PYODIDE });
  await py.loadPackage("sqlite3");
  say("unpacking his memories…");
  const list = await (await fetch(ROOT + "web/browser/files.json", { cache: "no-cache" })).json();
  py.FS.mkdirTree("/home/pyodide/app/robot");
  await Promise.all(list.files.map(async (name) => {
    const r = await fetch(ROOT + "robot/" + name, { cache: "no-cache" });
    if (!r.ok) throw new Error("couldn't load robot/" + name);
    py.FS.writeFile("/home/pyodide/app/robot/" + name, await r.text());
  }));
  let salt = await idbGet("salt");
  if (!salt) { salt = randomHex(16); await idbPut("salt", salt); }
  const saved = await idbGet("robot.db");
  py.globals.set("SALT", salt);
  py.globals.set("SAVED", saved ? new Uint8Array(saved) : null);
  py.globals.set("AI_KEY", settings.key || "");
  py.globals.set("AI_CAP", settings.cap);
  say("he's catching up on the time you were away…");
  await py.runPythonAsync(`
import json, os, sys, time
os.environ["BOZO_SALT"] = SALT
os.chdir("/home/pyodide")
sys.path.insert(0, "/home/pyodide/app")
from robot import browser
browser.install_browser_http()
_saved = SAVED.to_py() if SAVED is not None else None
app = browser.BrowserApp("${DB}", key=AI_KEY, cap=AI_CAP, db_bytes=_saved)
app.tick()

def bridge_handle(method, path, headers_json, body):
    return json.dumps(browser.handle(app, method, path, json.loads(headers_json), body))

def bridge_tick():
    app.tick()
`);
  await save(true);
  setInterval(() => run({ type: "tick" }), TICK_MS);
  postMessage({ type: "ready" });
}

async function save(force) {
  const app = py.globals.get("app");
  try {
    if (!force && !app.changed()) return;
    const snap = app.snapshot();
    try { await idbPut("robot.db", snap.toJs().slice().buffer); } finally { snap.destroy(); }
  } finally { app.destroy(); }
}

// ------------------------------------------------------------ requests, one at a time
let chain = Promise.resolve();
function run(m) {
  chain = chain.then(() => handle(m)).catch((e) => console.error(e));
  return chain;
}

async function handle(m) {
  let result = null;
  let error = null;
  try {
    await started;
    if (m.type === "api") {
      const fn = py.globals.get("bridge_handle");
      result = JSON.parse(fn(m.method, m.path, JSON.stringify(m.headers || {}), m.body || ""));
      fn.destroy();
      if (m.method === "POST" || m.path.startsWith("/api/hello") || m.path.startsWith("/api/chat")) await save();
    } else if (m.type === "tick") {
      py.globals.get("bridge_tick")();
      await save();
    } else if (m.type === "settings") {
      settings = m.settings || settings;
      py.globals.set("AI_KEY", settings.key || "");
      py.globals.set("AI_CAP", parseInt(settings.cap, 10) || 0);
      result = JSON.parse(py.runPython("import json; json.dumps(app.set_ai(key=AI_KEY, cap=AI_CAP))"));
    } else if (m.type === "stats") {
      result = JSON.parse(py.runPython("import json; json.dumps(app.stats())"));
    } else if (m.type === "export") {
      const app = py.globals.get("app");
      const snap = app.snapshot();
      result = snap.toJs().slice().buffer;
      snap.destroy(); app.destroy();
    } else if (m.type === "import") {
      py.globals.set("IMPORT", new Uint8Array(m.data));
      py.runPython("app.restore(IMPORT.to_py())");
      await save(true);
      result = { ok: true };
    } else if (m.type === "reset") {
      py.runPython(`
app.store.db.close()
os.remove("${DB}")
app = browser.BrowserApp("${DB}", key=app.llm.key, cap=app.llm.cap)
app.tick()
`);
      await save(true);
      result = { ok: true };
    }
  } catch (e) {
    error = String((e && e.message) || e).split("\n").filter(Boolean).slice(-1)[0] || "error";
  }
  if (m.id) postMessage({ type: "reply", id: m.id, to: m.to, result, error });
}

onmessage = (ev) => {
  const m = ev.data || {};
  if (m.type === "start") {
    if (!started) {
      settings = m.settings || settings;
      started = start().catch((e) => {
        say("Bozo's brain couldn't start: " + String((e && e.message) || e).slice(0, 160) +
            ". Check your internet connection and reload.", true);
        throw e;
      });
    }
    return;
  }
  run(m);
};

