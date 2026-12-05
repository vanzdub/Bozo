// Page layout helpers: tabbed modules and collapsible cards. Layout only:
// nothing here talks to the server or changes anything about Bozo.
(function () {
  "use strict";
  const store = {
    get(k) { try { return localStorage.getItem(k); } catch (e) { return null; } },
    set(k, v) { try { localStorage.setItem(k, v); } catch (e) { /* private mode */ } },
  };

  // ------------------------------------------------------------ tabs
  const tabs = Array.from(document.querySelectorAll('.tabs [role="tab"]'));
  const panels = new Map(tabs.map((t) => [t, document.getElementById(t.getAttribute("aria-controls"))]));
  let ready = false;

  function select(tab, focus) {
    for (const [t, p] of panels) {
      const on = t === tab;
      t.setAttribute("aria-selected", on ? "true" : "false");
      t.tabIndex = on ? 0 : -1;
      if (on) t.classList.remove("has-new");
      p.hidden = !on;
    }
    store.set("bozo-tab", tab.id);
    document.dispatchEvent(new CustomEvent("bozo-tab", { detail: tab.id }));
    if (focus) tab.focus();
    if (ready) tab.scrollIntoView({ block: "nearest", inline: "nearest" });
  }
  tabs.forEach((t, i) => {
    t.addEventListener("click", () => select(t));
    t.addEventListener("keydown", (e) => {
      let j = null;
      if (e.key === "ArrowRight") j = (i + 1) % tabs.length;
      else if (e.key === "ArrowLeft") j = (i - 1 + tabs.length) % tabs.length;
      else if (e.key === "Home") j = 0;
      else if (e.key === "End") j = tabs.length - 1;
      if (j !== null) { e.preventDefault(); select(tabs[j], true); }
    });
  });

  // a link to a section (#wall-sec) opens the tab it lives in
  function tabFor(el) {
    for (const [t, p] of panels) if (p.contains(el)) return t;
    return null;
  }
  function fromHash() {
    const id = location.hash.slice(1);
    const target = id && document.getElementById(id);
    const t = target && tabFor(target);
    if (t) { select(t); target.scrollIntoView({ block: "start" }); return true; }
    return false;
  }
  window.addEventListener("hashchange", fromHash);
  window.bozoUI = { select(id) { const t = document.getElementById(id); if (t && panels.has(t)) select(t); } };
  if (!fromHash()) {
    const saved = document.getElementById(store.get("bozo-tab") || "");
    select(panels.has(saved) ? saved : tabs[0]);
  }

  // a small dot on a tab when something new shows up in it while you're elsewhere.
  // Lists are redrawn whole on every refresh, so compare the newest entry, not the count.
  const watched = ["wall", "table", "racks", "letters", "diary", "on-now"];
  const seen = new Map();
  const head = (el) => (el.firstElementChild ? el.firstElementChild.textContent : el.textContent).slice(0, 200);
  function remember(tab) {
    for (const id of watched) { const el = document.getElementById(id); if (el && tabFor(el) === tab) seen.set(id, head(el)); }
  }
  tabs.forEach((t) => t.addEventListener("click", () => remember(t)));
  setTimeout(() => {
    ready = true;
    for (const id of watched) { const el = document.getElementById(id); if (el) seen.set(id, head(el)); }
    let pending = null;
    const check = () => {
      pending = null;
      for (const id of watched) {
        const el = document.getElementById(id); if (!el) continue;
        const t = tabFor(el), now = head(el);
        if (!t) continue;
        if (t.getAttribute("aria-selected") === "true") { seen.set(id, now); continue; }
        if (now && seen.get(id) !== now) t.classList.add("has-new");
      }
    };
    const mo = new MutationObserver(() => { if (!pending) pending = setTimeout(check, 300); });
    for (const id of watched) { const el = document.getElementById(id); if (el) mo.observe(el, { childList: true, characterData: true, subtree: true }); }
  }, 5000);

  // ------------------------------------------------------------ collapsible cards
  const folded = new Set(JSON.parse(store.get("bozo-folded") || "[]"));
  document.querySelectorAll(".module .card > h2").forEach((h) => {
    const card = h.parentElement;
    const key = card.id || h.textContent.trim();
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "fold";
    btn.innerHTML = '<span class="fold-label"></span><svg viewBox="0 0 16 16" aria-hidden="true"><path d="M4 6l4 4 4-4"/></svg>';
    btn.querySelector(".fold-label").textContent = h.textContent;
    h.textContent = "";
    h.appendChild(btn);
    const body = document.createElement("div");
    body.className = "card-body";
    body.id = "body-" + Math.random().toString(36).slice(2, 9);
    while (h.nextSibling) body.appendChild(h.nextSibling);
    card.appendChild(body);
    btn.setAttribute("aria-controls", body.id);
    const set = (closed) => {
      card.classList.toggle("folded", closed);
      btn.setAttribute("aria-expanded", closed ? "false" : "true");
      body.hidden = closed;
    };
    set(folded.has(key));
    btn.addEventListener("click", () => {
      const closed = !card.classList.contains("folded");
      set(closed);
      if (closed) folded.add(key); else folded.delete(key);
      store.set("bozo-folded", JSON.stringify(Array.from(folded)));
    });
  });
})();
