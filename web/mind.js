// "His mind": everything here is inserted with textContent, never innerHTML.
"use strict";
const $ = (id) => document.getElementById(id);
function el(tag, cls, text) { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }
function ago(ts) {
  const s = Math.max(0, Date.now() / 1000 - ts);
  if (s < 60) return "just now";
  if (s < 3600) return Math.floor(s / 60) + " min ago";
  if (s < 86400) return Math.floor(s / 3600) + " h ago";
  return Math.floor(s / 86400) + " days ago";
}
function list(id, items, make, empty) {
  const ul = $(id); ul.textContent = "";
  if (!items.length) { ul.appendChild(el("li", "muted", empty)); return; }
  items.forEach((x) => ul.appendChild(make(x)));
}

async function load() {
  let d;
  try { d = await (await fetch("/api/mind")).json(); } catch (e) { return; }
  const now = $("now"); now.textContent = "He's going to " + d.place + " to " + d.verb + ", because " + d.why + ". He feels " + d.mood + ".";
  if (d.chosen_by === "AI") now.appendChild(el("span", "badge b-uncheckable", "AI chose this from his rules' options"));
  $("plan").hidden = !d.plan.length;
  $("plan").textContent = d.plan.length ? "After that he plans to " + d.plan.join(", then ") + " (if the world still allows it)." : "";
  $("question").hidden = !d.question;
  $("question").textContent = d.question ? "He keeps wondering: " + d.question : "";

  const unsure = d.unsure.map((u) => ({ text: u.text, sub: u.how_sure + (u.by && u.how_sure !== "just my own guess" ? " · taught by " + u.by : "") }))
    .concat(d.puzzles.map((p) => ({ text: p.text, sub: "doesn't add up" })));
  list("unsure", unsure, (u) => { const li = el("li", null, u.text); li.appendChild(el("div", "muted", u.sub)); return li; },
    "nothing right now. he's fairly sure of what he knows.");

  list("wants", d.wants, (w) => {
    const li = el("li", w.status === "open" ? "want-open" : "want-done", w.text);
    const sub = w.status === "open" ? "because " + w.why + " · " + ago(w.at)
      : w.status === "granted" ? "he got it! " + ago(w.done_at) + (w.note ? " · " + w.note : "")
      : "he let this wish go";
    li.appendChild(el("div", "muted", sub));
    return li;
  }, "he doesn't wish for anything yet.");

  const arc = $("arc"); arc.textContent = "";
  if (d.mood_today.length) {
    arc.appendChild(el("span", "muted", "the last day:"));
    d.mood_today.forEach((m, i) => { if (i) arc.appendChild(el("span", "muted", "→")); arc.appendChild(el("span", "pill", m)); });
  } else arc.appendChild(el("span", "muted", "he has felt " + d.mood + " all day."));
  list("shifts", d.shifts, (s) => { const li = el("li", null, s.text); li.appendChild(el("div", "muted", ago(s.at))); return li; },
    "no big changes this week.");

  list("who", d.who, (w) => el("li", null, w), "");
  list("habits", d.habits, (h) => { const li = el("li", null, "he " + h.line); li.appendChild(el("div", "muted", "noticed " + ago(h.since))); return li; },
    "none yet. he's still finding his routine.");

  const hoard = $("hoard"); hoard.textContent = "";
  if (!d.salvage.hoard.length) hoard.appendChild(el("span", "muted", "his shelf is empty. leave him something on the main page!"));
  d.salvage.hoard.forEach((h) => { const p = el("span", "pill", h.thing); p.title = "from " + h.from + " · " + (h.note || ""); hoard.appendChild(p); });
  list("told", d.told, (t) => { const li = el("li", null, t.text); li.appendChild(el("div", "muted", ago(t.at))); return li; }, "");
  if (!d.told.length) $("told").textContent = "";
  $("reading-today").textContent = d.reading_today ? "Pages he read today: " + d.reading_today + "." : "";
  list("reading", d.reading || [], (r) => {
    const li = el("li");
    const href = typeof r.url === "string" && /^https:\/\/en\.wikipedia\.org\/wiki\//.test(r.url) ? r.url : null;
    if (href) { const a = el("a", null, r.title); a.href = href; a.rel = "noopener noreferrer"; a.target = "_blank"; li.appendChild(a); }
    else li.appendChild(el("span", null, r.title));
    li.appendChild(el("span", "badge b-confirmed", r.badge));
    if (r.text) li.appendChild(el("div", null, r.text));
    li.appendChild(el("div", "muted", (r.came_from ? "he clicked a link on the " + r.came_from + " page" : "because " + r.why)
      + (r.reminded ? " · it reminded him of something he was taught" : "") + " · " + ago(r.at)));
    if (r.drawing && window.BozoDraw) {
      const c = el("canvas", "wall-pic"); c.width = 240; c.height = 200; c.setAttribute("aria-hidden", "true");
      window.BozoDraw.drawSpec(c, r.drawing); li.appendChild(c);
    }
    return li;
  }, "nothing yet. he hasn't felt like browsing.");
  $("honesty").textContent = d.honesty;
}
load();
setInterval(load, 20000);
