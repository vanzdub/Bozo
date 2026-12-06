// Website version (GitHub Pages): the password lock, and Bozo's brain running in this browser.
//
// On the Mac (python3 lostrobot.py) mode.js says BOZO_SERVER = true and this file does nothing.
// On the website there is no server: the same Python brain runs in a background worker
// (browser/worker.js, with Pyodide), and every fetch("/api/...") from the page is answered by it.
// Only one tab runs the brain at a time; other tabs ask that one.
(function () {
  "use strict";
  if (window.BOZO_SERVER) {
    window.BOZO = { server: true, ready: Promise.resolve(true) };
    return;
  }

  const LOCK = window.BOZO_LOCK || {};
  const UNLOCK_KEY = "bozo_unlocked";
  const ADMIN_TOKEN = "browser-admin";        // only checked inside this browser, behind the lock
  const here = document.currentScript ? document.currentScript.src : location.href;
  const WORKER_URL = new URL("worker.js", here).href;
  const store = {
    get(k) { try { return localStorage.getItem(k); } catch (e) { return null; } },
    set(k, v) { try { localStorage.setItem(k, v); } catch (e) { /* private mode */ } },
    del(k) { try { localStorage.removeItem(k); } catch (e) { /* private mode */ } },
  };
  const session = {
    get(k) { try { return sessionStorage.getItem(k); } catch (e) { return null; } },
    set(k, v) { try { sessionStorage.setItem(k, v); } catch (e) { /* private mode */ } },
    del(k) { try { sessionStorage.removeItem(k); } catch (e) { /* private mode */ } },
  };

  // ------------------------------------------------------------ the lock
  function isUnlocked() {
    const h = session.get(UNLOCK_KEY) || store.get(UNLOCK_KEY);
    return !!LOCK.hash && h === LOCK.hash;
  }

  async function hashOf(password) {
    const enc = new TextEncoder();
    const salt = new Uint8Array(LOCK.salt.match(/../g).map((b) => parseInt(b, 16)));
    const key = await crypto.subtle.importKey("raw", enc.encode(password), "PBKDF2", false, ["deriveBits"]);
    const bits = await crypto.subtle.deriveBits({ name: "PBKDF2", hash: "SHA-256", salt, iterations: LOCK.iterations }, key, 256);
    return Array.from(new Uint8Array(bits)).map((b) => b.toString(16).padStart(2, "0")).join("");
  }

  let unlocked;
  const unlockedP = new Promise((res) => { unlocked = res; });

  const css = document.createElement("style");
  css.textContent = `
html.bozo-locked body { visibility: hidden; }
.bozo-lock { position: fixed; inset: 0; z-index: 2147483000; display: grid; place-items: center; padding: 20px;
  background: radial-gradient(900px 520px at 15% 10%, rgba(192, 90, 50, 0.22), transparent 70%),
              radial-gradient(800px 600px at 90% 90%, rgba(109, 106, 168, 0.20), transparent 70%),
              radial-gradient(600px 400px at 70% 20%, rgba(60, 160, 150, 0.10), transparent 70%), #0d0b0a;
  color: #ece6de; font: 15px/1.55 -apple-system, BlinkMacSystemFont, "Inter", "Segoe UI", system-ui, Roboto, sans-serif; }
.bozo-lock form { width: min(380px, 100%); background: rgba(30, 27, 24, 0.72); border: 1px solid rgba(255, 255, 255, 0.08);
  border-radius: 18px; padding: 26px 22px; box-shadow: 0 20px 60px rgba(0, 0, 0, 0.45); backdrop-filter: blur(10px);
  -webkit-backdrop-filter: blur(10px); }
.bozo-lock h1 { margin: 0 0 4px; font-size: 1.25rem; letter-spacing: -0.015em; }
.bozo-lock p { margin: 0 0 16px; color: #a59b90; font-size: 0.88rem; }
.bozo-lock input[type=password] { width: 100%; box-sizing: border-box; font: inherit; font-size: 16px; color: inherit;
  background: #191714; border: 1px solid #3a332d; border-radius: 12px; padding: 12px 14px; }
.bozo-lock input[type=password]:focus { outline: 2px solid #e07a4c; outline-offset: 1px; }
.bozo-lock input[type=checkbox] { width: auto; flex: none; margin: 0; accent-color: #e07a4c; }
.bozo-lock label.keep { display: flex; gap: 8px; align-items: center; margin: 12px 0 16px; color: #a59b90; font-size: 0.86rem; }
.bozo-lock button { width: 100%; font: inherit; font-weight: 650; border: 0; border-radius: 12px; padding: 12px; background: #e07a4c;
  color: #fff; cursor: pointer; }
.bozo-lock button:disabled { opacity: 0.6; }
.bozo-lock .err { min-height: 1.4em; margin: 10px 0 0; color: #e57f74; }
.bozo-lock .bulb { width: 12px; height: 12px; border-radius: 50%; background: #f2c94c; box-shadow: 0 0 14px #f2c94c; display: inline-block;
  margin-right: 8px; vertical-align: 1px; animation: bozo-glow 2.4s ease-in-out infinite; }
@keyframes bozo-glow { 50% { opacity: 0.35; box-shadow: 0 0 4px #f2c94c; } }
.bozo-brain { position: fixed; left: 50%; bottom: 14px; transform: translateX(-50%); z-index: 2147482000; max-width: calc(100% - 28px);
  background: rgba(20, 18, 16, 0.9); color: #ece6de; border: 1px solid rgba(255, 255, 255, 0.1); border-radius: 999px;
  padding: 7px 16px; font: 13px/1.4 -apple-system, BlinkMacSystemFont, "Inter", "Segoe UI", system-ui, sans-serif;
  box-shadow: 0 6px 24px rgba(0, 0, 0, 0.35); pointer-events: none; transition: opacity 0.4s; }
.bozo-brain.bad { border-color: #e57f74; border-radius: 14px; pointer-events: auto; }
.bozo-brain[hidden] { display: none; }`;
  document.documentElement.appendChild(css);

  function showLock() {
    document.documentElement.classList.add("bozo-locked");
    const box = document.createElement("div");
    box.className = "bozo-lock";
    box.innerHTML =
      '<form autocomplete="off"><h1><span class="bulb" aria-hidden="true"></span>Bozo the Lost Robot</h1>' +
      "<p>This site is private. Enter the password to visit Bozo.</p>" +
      '<input type="password" name="pw" aria-label="Password" placeholder="password" autocomplete="current-password" required>' +
      '<label class="keep"><input type="checkbox" name="keep" checked> Keep me signed in on this device</label>' +
      '<button type="submit">Unlock</button><p class="err" role="alert"></p></form>';
    document.documentElement.appendChild(box);
    const form = box.querySelector("form");
    const input = form.pw;
    setTimeout(() => input.focus(), 50);
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const btn = form.querySelector("button");
      const err = form.querySelector(".err");
      btn.disabled = true;
      err.textContent = "";
      let h = "";
      try { h = await hashOf(input.value); } catch (x) { err.textContent = "This browser can't check the password (it needs https)."; }
      btn.disabled = false;
      if (h && h === LOCK.hash) {
        session.set(UNLOCK_KEY, h);
        if (form.keep.checked) store.set(UNLOCK_KEY, h); else store.del(UNLOCK_KEY);
        box.remove();
        document.documentElement.classList.remove("bozo-locked");
        unlocked();
      } else if (h) {
        err.textContent = "That's not it. Try again.";
        input.select();
      }
    });
  }

  if (isUnlocked()) unlocked();
  else showLock();

  // ------------------------------------------------------------ status pill
  let pill = null;
  function status(text, bad) {
    if (!document.body) { document.addEventListener("DOMContentLoaded", () => status(text, bad), { once: true }); return; }
    if (!pill) {
      pill = document.createElement("div");
      pill.className = "bozo-brain";
      pill.setAttribute("role", "status");
      document.body.appendChild(pill);
    }
    pill.hidden = !text;
    pill.textContent = text || "";
    pill.classList.toggle("bad", !!bad);
  }

  // ------------------------------------------------------------ the brain
  const pending = new Map();      // id -> {resolve, reject, msg}
  let nextId = 1;
  let worker = null;              // only in the tab that runs the brain
  let leader = false;
  let brainReady = false;
  const chan = "BroadcastChannel" in window ? new BroadcastChannel("bozo-brain") : null;
  const tabId = Math.random().toString(36).slice(2);
  let readyRes;
  const readyP = new Promise((res) => { readyRes = res; });

  function settings() {
    return { key: store.get("bozo_ai_key") || "", cap: parseInt(store.get("bozo_ai_cap") || "200", 10) };
  }

  function startWorker() {
    leader = true;
    status("waking up Bozo's brain…");
    worker = new Worker(WORKER_URL);
    worker.onmessage = (ev) => {
      const m = ev.data || {};
      if (m.type === "ready") {
        brainReady = true;
        status("");
        readyRes(true);
        if (chan) chan.postMessage({ type: "ready" });
        return;
      }
      if (m.type === "status") { status(m.text, m.bad); return; }
      if (m.type === "reply") {
        if (m.to && m.to !== tabId) { if (chan) chan.postMessage(m); return; }
        const p = pending.get(m.id);
        if (p) { pending.delete(m.id); m.error ? p.reject(new Error(m.error)) : p.resolve(m.result); }
      }
    };
    worker.onerror = (e) => status("Bozo's brain stopped: " + (e.message || "unknown error") + ". Reload the page.", true);
    worker.postMessage({ type: "start", settings: settings() });
    // requests other tabs had waiting go to our own brain now
    for (const [id, p] of pending) worker.postMessage(Object.assign({}, p.msg, { id, to: tabId }));
  }

  if (chan) {
    chan.onmessage = (ev) => {
      const m = ev.data || {};
      if (leader && m.type === "request" && worker) worker.postMessage(m.msg);
      else if (!leader && m.type === "reply" && m.to === tabId) {
        const p = pending.get(m.id);
        if (p) { pending.delete(m.id); m.error ? p.reject(new Error(m.error)) : p.resolve(m.result); }
      } else if (!leader && m.type === "ready") { status(""); readyRes(true); }
      else if (leader && m.type === "hello" && brainReady) chan.postMessage({ type: "ready" });
    };
  }

  function send(msg, transfer) {
    return unlockedP.then(() => new Promise((resolve, reject) => {
      const id = tabId + ":" + nextId++;
      const full = Object.assign({}, msg, { id, to: tabId });
      pending.set(id, { resolve, reject, msg });
      if (leader && worker) worker.postMessage(full, transfer || []);
      else if (chan) chan.postMessage({ type: "request", msg: full });
    }));
  }

  unlockedP.then(() => {
    if (navigator.locks && chan) {
      // the first tab to ask runs the brain; the others wait their turn and ask it meanwhile
      navigator.locks.request("bozo-brain-v1", { ifAvailable: true }, (lock) => {
        if (!lock) {
          status("connecting to Bozo in your other tab…");
          chan.postMessage({ type: "hello" });
          navigator.locks.request("bozo-brain-v1", () => { startWorker(); return new Promise(() => {}); });
          return null;
        }
        startWorker();
        return new Promise(() => {});   // hold the lock while this tab is open
      });
    } else {
      startWorker();
    }
  });

  // ------------------------------------------------------------ fetch("/api/...")
  const realFetch = window.fetch.bind(window);
  const COOKIE_KEY = "bozo_cookies";
  function cookieHeader() {
    try {
      const jar = JSON.parse(store.get(COOKIE_KEY) || "{}");
      return Object.keys(jar).map((k) => k + "=" + jar[k]).join("; ");
    } catch (e) { return ""; }
  }
  function keepCookies(list) {
    if (!list || !list.length) return;
    let jar = {};
    try { jar = JSON.parse(store.get(COOKIE_KEY) || "{}"); } catch (e) { jar = {}; }
    list.forEach((c) => {
      const first = c.split(";")[0];
      const i = first.indexOf("=");
      const name = first.slice(0, i).trim();
      const value = first.slice(i + 1).trim();
      if (/max-age=0/i.test(c) || !value) delete jar[name]; else jar[name] = value;
    });
    store.set(COOKIE_KEY, JSON.stringify(jar));
  }

  window.fetch = function (input, init) {
    const url = typeof input === "string" ? input : (input && input.url) || "";
    let u;
    try { u = new URL(url, location.href); } catch (e) { return realFetch(input, init); }
    const at = u.pathname.indexOf("/api/");
    if (u.origin !== location.origin || at < 0) return realFetch(input, init);
    const opts = init || {};
    const method = (opts.method || "GET").toUpperCase();
    const headers = {};
    const given = opts.headers || {};
    if (typeof given.forEach === "function" && !(given instanceof Array)) given.forEach((v, k) => { headers[k] = v; });
    else Object.assign(headers, given);
    const path = u.pathname.slice(at) + u.search;
    if (path.startsWith("/api/admin/")) headers["X-Admin-Token"] = ADMIN_TOKEN;
    const ck = cookieHeader();
    if (ck) headers.Cookie = ck;
    const body = typeof opts.body === "string" ? opts.body : "";
    return send({ type: "api", method, path, headers, body }).then((r) => {
      keepCookies(r.cookies);
      return new Response(r.body, { status: r.status, headers: { "Content-Type": r.type + "; charset=utf-8" } });
    });
  };

  // a phone puts the page to sleep; when it comes back he catches up at once
  document.addEventListener("visibilitychange", () => {
    if (document.visibilityState === "visible" && leader && worker) worker.postMessage({ type: "tick" });
  });

  window.BOZO = {
    server: false,
    ready: readyP,
    unlocked: unlockedP,
    command: (type, data, transfer) => send(Object.assign({ type }, data || {}), transfer),
    settings,
    saveSettings(key, cap) {
      if (key) store.set("bozo_ai_key", key); else store.del("bozo_ai_key");
      store.set("bozo_ai_cap", String(cap));
      return send({ type: "settings", settings: settings() });
    },
    signOut() {
      session.del(UNLOCK_KEY);
      store.del(UNLOCK_KEY);
    },
  };
})();
