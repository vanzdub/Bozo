// Twenty more things on the main page (added 2026-12-06): the "Him" and "His world" tabs from GET /api/more
// (robot/life.py), a vote for his next upgrade (POST /api/upgrade, fixed choices only), a few status pills,
// and his voice: the browser's own speech reads his lines aloud, its pitch following his mood. No paid
// services, nothing downloaded; off until you turn it on. Everything shown uses textContent.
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
  const isOpen = (id) => { const t = $(id); return t && t.getAttribute("aria-selected") === "true"; };
  const row = (id, text) => { const r = $(id); if (!r) return; r.hidden = !text; const sp = r.querySelector("span"); if (sp) sp.textContent = text || ""; };

  // ------------------------------------------------------------ 2. his voice (browser speech)
  const voice = { on: false, mood: "content", last: "", lastAt: 0, pick: null };
  const canSpeak = "speechSynthesis" in window;
  // pitch and rate by mood: higher and quicker when he's happy or scared, low and slow when he's tired or sad
  const TONE = { proud: [1.5, 1.05], restless: [1.4, 1.1], content: [1.1, 0.95], scared: [1.7, 1.15], lonely: [0.8, 0.88],
    wistful: [0.75, 0.85], muddled: [0.95, 0.8], drained: [0.55, 0.75], sleepy: [0.5, 0.7], grumpy: [0.6, 0.9] };
  function robotVoice() {
    if (voice.pick !== null) return voice.pick;
    const all = speechSynthesis.getVoices() || [];
    const en = all.filter((v) => /^en/i.test(v.lang));
    voice.pick = en.find((v) => /zarvox|trinoids|robot|fred|ralph/i.test(v.name)) || en[0] || null;
    return voice.pick;
  }
  if (canSpeak) speechSynthesis.addEventListener && speechSynthesis.addEventListener("voiceschanged", () => { voice.pick = null; });
  function speak(text) {
    if (!voice.on || !canSpeak || document.hidden) return;
    text = String(text || "").replace(/\*[^*]*\*/g, "").trim().slice(0, 220);   // *happy beeps* are beeps, not words
    if (!text) return;
    const u = new SpeechSynthesisUtterance(text);
    const [p, r] = TONE[voice.mood] || TONE.content;
    u.pitch = p; u.rate = r;
    const v = robotVoice(); if (v) u.voice = v;
    speechSynthesis.speak(u);
  }
  function setVoice(on) {
    voice.on = on && canSpeak;
    const b = $("voice-toggle");
    b.setAttribute("aria-pressed", voice.on ? "true" : "false");
    b.title = voice.on ? "His voice is on: he reads his lines aloud. Click to turn it off."
      : "His voice is off. Turn it on to hear him read his lines aloud (your browser's own speech).";
    store.set("bozo-voice", voice.on ? "1" : "0");
    if (!voice.on && canSpeak) speechSynthesis.cancel();
    else speak("hello! it's me, Bozo.");
  }
  if (!canSpeak) $("voice-toggle").hidden = true;
  $("voice-toggle").addEventListener("click", () => setVoice(!voice.on));
  if (store.get("bozo-voice") === "1" && canSpeak) {      // browsers only speak after a click: wait for the first one
    $("voice-toggle").setAttribute("aria-pressed", "true");
    const once = () => { voice.on = true; window.removeEventListener("pointerdown", once); window.removeEventListener("keydown", once); };
    window.addEventListener("pointerdown", once); window.addEventListener("keydown", once);
  }
  window.addEventListener("bozo-talk", (e) => { const d = e.detail || {}; if (!d.typing && d.text) speak(d.text); });   // his chat lines
  window.addEventListener("bozo-state", (e) => {
    const st = e.detail || {};
    voice.mood = st.mood || "content";
    // his thoughts too, now and then (not every refresh), and never while asleep
    if (st.thought && st.thought !== voice.last && st.action !== "sleep" && Date.now() - voice.lastAt > 45000) {
      if (voice.last) speak(st.thought);
      voice.last = st.thought; voice.lastAt = Date.now();
    }
    pills(st);
  });

  // ------------------------------------------------------------ status pills: market day, mail, his found day, a grumpy day
  function pills(st) {
    const lf = st.life || {};
    let box = $("life-pills");
    if (!box) {
      const status = document.querySelector(".status.mars-strip");
      if (!status) return;
      box = el("span", "life-pills"); box.id = "life-pills"; status.appendChild(box);
    }
    box.replaceChildren();
    const add = (t, title) => { const p = el("span", "pill pill-life", t); if (title) p.title = title; box.appendChild(p); };
    if (lf.party) add("it's his found day!", "The day he first woke up here. He made a cake.");
    if (lf.market) add("market day", "Travelling robots have set up stalls by his base.");
    if (lf.mail_rocket) add("mail came!", "A little rocket landed with something from far away.");
    if (lf.grumpy) add("grumpy day", "He woke up grumpy. Kind words in the chat cheer him up.");
    if (lf.scared) add("scared of " + (lf.scared === "storms" ? "the storm" : "the dark"));
  }

  // ------------------------------------------------------------ the "Him" and "His world" tabs
  let more = null;
  async function load() {
    try { const r = await fetch("/api/more"); if (!r.ok) return; more = await r.json(); } catch (e) { return; }
    if (isOpen("tab-him")) showHim(more.him);
    if (isOpen("tab-world")) showWorld(more.world);
  }

  function showHim(h) {
    // shelf
    const shelf = $("shelf"); shelf.replaceChildren();
    $("shelf-empty").hidden = !!(h.shelf.groups || []).length;
    (h.shelf.groups || []).forEach((g) => {
      const box = el("div", "shelf-row");
      box.appendChild(el("h3", "small-h", g.title));
      const ul = el("ul", "shelf-items");
      g.items.forEach((it) => {
        const li = el("li", "shelf-item" + (it.fav ? " fav" : ""));
        li.appendChild(el("span", "shelf-ico shelf-" + g.kind));
        const t = el("span", null, it.nick ? "“" + it.nick + "”" : it.name);
        li.appendChild(t);
        li.title = it.name + " · found " + it.where + ", " + ago(it.at) + (it.fav ? " · his favourite" : "");
        ul.appendChild(li);
      });
      box.appendChild(ul); shelf.appendChild(box);
    });
    // how he is
    const b = h.badday || {};
    row("him-bad", b.grumpy ? "a grumpy day. kind words in the chat cheer him up (" + b.cheers + " of " + b.needed + ")" :
      b.lifted ? "he had a grumpy morning, but he's fine now" : "");
    $("him-reading").textContent = (h.reading || {}).words || "";
    const f = h.fears || {};
    $("him-fears").textContent = (f.fears || []).join(", ") + (f.scared ? ". right now he's scared of " + f.scared_of : "");
    $("him-comfort").textContent = "when he's scared he holds " + (f.comfort || "something");
    const bd = h.birthdays || {};
    $("him-bday").textContent = (bd.party ? "today is his found day! " + bd.party.years + " year" + (bd.party.years > 1 ? "s" : "") + ". " : "") +
      "found day: " + bd.found_day + " · sol " + bd.sol + (bd.next_milestone ? " · next big day: sol " + bd.next_milestone : "");
    row("him-you", h.your_nickname ? "he calls you " + h.your_nickname : "");
    row("him-nicks", (h.nicknames || []).slice(0, 6).map((n) => n.who + ": “" + n.nick + "”").join(" · "));
    const nb = $("notebook"); nb.replaceChildren();
    ((h.reading || {}).notebook || []).forEach((n) => { const li = el("li"); li.append(el("span", "nb-line", n.text), el("span", "muted", " · " + ago(n.at))); nb.appendChild(li); });
    if (!nb.children.length) nb.appendChild(el("li", "muted", "nothing yet. he writes after dark."));
    // upgrades
    const u = h.upgrades || {}, vote = $("upg-vote"); vote.replaceChildren();
    if (u.vote) {
      vote.appendChild(el("p", null, u.vote.voted ? "You chose already. The vote closes " + until(u.vote.closes) + "." :
        "Which upgrade should he get? The vote closes " + until(u.vote.closes) + "."));
      const opts = el("div", "upg-opts");
      u.vote.options.forEach((o) => {
        const btn = el("button", "upg-opt"); btn.type = "button"; btn.disabled = !!u.vote.voted;
        btn.append(el("b", null, o.name), el("span", "muted", o.does));
        btn.addEventListener("click", () => castVote(o.key));
        opts.appendChild(btn);
      });
      vote.appendChild(opts);
    } else vote.appendChild(el("p", "muted", "No vote open right now. The next one comes in a few weeks."));
    const have = $("upg-have"); have.replaceChildren();
    (u.have || []).forEach((x) => have.appendChild(el("li", null, x.name + ": " + x.does + " (" + (x.by === "visitors" ? "visitors chose it" : "he picked it") + ", " + ago(x.at) + ")")));
    if (!have.children.length) have.appendChild(el("li", "muted", "nothing yet"));
    // asked
    const asked = $("asked"); asked.replaceChildren();
    (h.asked || []).forEach((a) => {
      const li = el("li");
      li.append(el("span", null, "“" + a.text + "”"), el("span", "muted", " · yes " + a.yes + ", no " + a.no + ", not sure " + a.unsure));
      asked.appendChild(li);
    });
    if (!asked.children.length) asked.appendChild(el("li", "muted", "nobody has answered one yet"));
  }
  function until(ts) {
    const s = ts - Date.now() / 1000;
    if (s < 3600) return "soon";
    if (s < 86400) return "in about " + Math.round(s / 3600) + " hours";
    return "in about " + Math.round(s / 86400) + " day" + (Math.round(s / 86400) > 1 ? "s" : "");
  }
  async function castVote(key) {
    const msg = $("upg-msg");
    try {
      const r = await fetch("/api/upgrade", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ key }) });
      const d = await r.json();
      msg.textContent = d.message || "";
    } catch (e) { msg.textContent = "couldn't reach him. try again in a bit."; }
    load();
  }

  function showWorld(w) {
    // workshop
    const ws = w.workshop || {}, box = $("ws"); box.replaceChildren();
    const line = (b, t) => { const d = el("div", "life-row"); d.append(el("b", null, b), document.createTextNode(" "), el("span", null, t)); box.appendChild(d); };
    if (!ws.found) line("not yet", "he hasn't found it yet. it's somewhere behind the dunes.");
    else {
      line("now", ws.current ? "building " + ws.current.name + ": " + ws.current.how_far + (ws.working ? ". he's at it right now!" : "")
        : ws.next ? "next he wants to build " + ws.next.name + ", once he has " + ws.next.scrap + " bits of scrap" : "everything is built. for now.");
      line("scrap", ws.scrap + " bits, gathered on wanders and trips");
      line("open", ws.hours + (ws.open ? " (open now)" : " (closed now)"));
    }
    const bl = $("ws-built"); bl.replaceChildren();
    (ws.built || []).forEach((x) => bl.appendChild(el("li", null, x.name + ": " + x.does)));
    // places
    const pl = $("places"); pl.replaceChildren();
    ((w.places || {}).places || []).forEach((p) => {
      const c = el("div", "place");
      c.appendChild(el("h3", "small-h", p.name === "???" ? "somewhere he hasn't been yet" : p.name + (p.visits ? " · " + p.visits + " trip" + (p.visits > 1 ? "s" : "") : "")));
      const ol = el("ol", "place-found");
      (p.found || []).forEach((f) => ol.appendChild(el("li", null, f)));
      if (p.found && p.found.length) c.appendChild(ol);
      if (p.stuck) c.appendChild(el("p", "muted", p.stuck));
      else if (p.more && p.found && p.found.length) c.appendChild(el("p", "muted", "there's more to figure out here."));
      if ((w.places || {}).going === p.key) c.appendChild(el("p", "on-now", "he's there right now"));
      pl.appendChild(c);
    });
    // sky
    sky.data = w.sky || { stars: [], groups: [] };
    drawSky();
    // signals
    const sg = $("signals"); sg.replaceChildren();
    ((w.signals || {}).heard || []).forEach((x) => { const li = el("li"); li.append(el("b", null, "#" + x.n + " "), el("span", null, x.text), el("span", "muted", " · " + ago(x.at))); sg.appendChild(li); });
    if (!sg.children.length) sg.appendChild(el("li", "muted", "only static so far."));
    // mail
    const mb = $("mailbox"); mb.replaceChildren();
    ((w.mail || {}).box || []).forEach((m) => {
      const li = el("li", "mail mail-" + m.kind);
      if (m.kind === "postcard") { const c = document.createElement("canvas"); c.width = 160; c.height = 100; c.className = "postcard"; postcard(c, m.pic); li.appendChild(c); }
      const txt = el("div");
      txt.append(el("b", null, m.title), el("span", "muted", " · " + m.stamp + " · " + ago(m.at)), el("p", null, m.text));
      li.appendChild(txt); mb.appendChild(li);
    });
    if (!mb.children.length) mb.appendChild(el("li", "muted", "no mail yet."));
    // market
    const mk = w.market || {}, mbx = $("market"); mbx.replaceChildren();
    const mline = (b, t) => { const d = el("div", "life-row"); d.append(el("b", null, b), document.createTextNode(" "), el("span", null, t)); mbx.appendChild(d); };
    mline("when", mk.today ? "today! stalls are up " + mk.hours + (mk.open ? " (open now)" : "") : "next market day: " + (mk.next || "soon"));
    mline("traders", (mk.traders || []).map((t) => t.name + " (" + t.what + ")").join(" · "));
    const tr = mk.trades && mk.trades.length ? mk.trades : mk.last || [];
    if (tr.length) mline(mk.trades && mk.trades.length ? "he traded" : "last time", tr.map((t) => t.paid + " for " + t.got + " with " + t.from).join("; "));
    // beetle
    const bt = w.beetle, bb = $("beetle"); bb.replaceChildren();
    if (!bt) bb.appendChild(el("p", "muted", "he hasn't found a pet yet. maybe under a rock somewhere..."));
    else {
      const d = el("div", "life-row"); d.append(el("b", null, bt.name), document.createTextNode(" "), el("span", null, bt.doing + " · " + bt.fed + " · " + bt.happy));
      bb.appendChild(d);
    }
    // nimbus
    const sc = $("scenes"); sc.replaceChildren();
    (w.nimbus || []).slice(0, 4).forEach((s) => {
      const d = el("div", "scene");
      d.appendChild(el("p", "muted", s.where + " · " + ago(s.at)));
      s.lines.forEach(([who, text]) => {
        const p = el("p", who ? "say say-" + (who === "Bozo" ? "bozo" : "nimbus") : "say say-narr");
        if (who) p.appendChild(el("b", null, who + ": "));
        p.appendChild(document.createTextNode(text)); d.appendChild(p);
      });
      sc.appendChild(d);
    });
    if (!sc.children.length) sc.appendChild(el("p", "muted", "they haven't met yet."));
    // buried
    const bu = w.buried || {};
    $("buried").textContent = (bu.under && bu.under.length ? "still under the sand: " + bu.under.join(", ") + "." : "nothing lost right now.") +
      (bu.mystery ? " a storm uncovered something old out there, too." : "");
  }

  // ------------------------------------------------------------ his night sky
  const sky = { data: null, pts: [] };
  function drawSky() {
    const c = $("sky"), g = c.getContext("2d"), d = sky.data || { stars: [] };
    const w = c.width, h = c.height;
    g.clearRect(0, 0, w, h);
    $("sky-empty").hidden = (d.stars || []).length > 0;
    const pos = {};
    sky.pts = (d.stars || []).map((s) => { const p = { x: 20 + s.x * (w - 40), y: 16 + s.y * (h - 32), s }; pos[s.id] = p; return p; });
    g.strokeStyle = "rgba(150, 190, 255, 0.45)"; g.lineWidth = 1.5;
    (d.groups || []).forEach((gr) => {
      const ps = gr.stars.map((id) => pos[id]).filter(Boolean);
      g.beginPath(); ps.forEach((p, i) => (i ? g.lineTo(p.x, p.y) : g.moveTo(p.x, p.y))); g.stroke();
      if (ps.length) { g.fillStyle = "rgba(170, 200, 255, 0.75)"; g.font = "13px system-ui, sans-serif"; g.fillText(gr.name, ps[0].x + 6, ps[0].y - 8); }
    });
    sky.pts.forEach((p) => {
      const r = 1.5 + p.s.mag * 2.5;
      const grd = g.createRadialGradient(p.x, p.y, 0, p.x, p.y, r * 3);
      grd.addColorStop(0, "rgba(255, 250, 230, 1)"); grd.addColorStop(1, "rgba(255, 250, 230, 0)");
      g.fillStyle = grd; g.beginPath(); g.arc(p.x, p.y, r * 3, 0, 7); g.fill();
    });
  }
  $("sky").addEventListener("click", (e) => {
    const c = $("sky"), b = c.getBoundingClientRect();
    const x = (e.clientX - b.left) * c.width / b.width, y = (e.clientY - b.top) * c.height / b.height;
    let best = null, bd = 900;
    sky.pts.forEach((p) => { const dd = (p.x - x) ** 2 + (p.y - y) ** 2; if (dd < bd) { bd = dd; best = p; } });
    const info = $("sky-info"); info.replaceChildren();
    if (!best) { info.appendChild(el("span", "muted", "Tap a star.")); return; }
    const grp = ((sky.data || {}).groups || []).find((g) => g.stars.includes(best.s.id));
    info.append(el("b", null, "“" + best.s.name + "”"), el("span", "muted", grp ? " · part of " + grp.name : " · not in a constellation yet"));
  });

  // ------------------------------------------------------------ postcards, drawn by code
  function postcard(c, pic) {
    const g = c.getContext("2d"), w = c.width, h = c.height;
    const sky_ = { beach: "#8fd3ff", city: "#1b2240", mountains: "#bfe3ff", flowers: "#a8e0ff", boat: "#9fd8ff", balloon: "#ffd9a8" }[pic] || "#9fd8ff";
    g.fillStyle = sky_; g.fillRect(0, 0, w, h);
    if (pic === "beach") { g.fillStyle = "#2f8fd0"; g.fillRect(0, 55, w, 20); g.fillStyle = "#f3d9a0"; g.fillRect(0, 75, w, 25); g.fillStyle = "#ffd84a"; g.beginPath(); g.arc(130, 22, 12, 0, 7); g.fill(); }
    else if (pic === "city") { g.fillStyle = "#2c3560"; for (let i = 0; i < 9; i++) g.fillRect(i * 18, 40 + (i * 37) % 30, 15, 60); g.fillStyle = "#ffe08a"; for (let i = 0; i < 25; i++) g.fillRect((i * 29) % 155 + 3, 50 + (i * 13) % 40, 3, 3); }
    else if (pic === "mountains") { g.fillStyle = "#6b7a8f"; g.beginPath(); g.moveTo(0, 100); g.lineTo(50, 25); g.lineTo(95, 100); g.moveTo(60, 100); g.lineTo(115, 35); g.lineTo(165, 100); g.fill(); g.fillStyle = "#fff"; g.beginPath(); g.moveTo(42, 37); g.lineTo(50, 25); g.lineTo(58, 37); g.fill(); g.beginPath(); g.moveTo(107, 46); g.lineTo(115, 35); g.lineTo(123, 46); g.fill(); }
    else if (pic === "flowers") { g.fillStyle = "#5fae55"; g.fillRect(0, 60, w, 40); for (let i = 0; i < 18; i++) { g.fillStyle = ["#e0455a", "#f2c94c", "#ffffff", "#c77dff"][i % 4]; g.beginPath(); g.arc((i * 37) % 155 + 4, 66 + (i * 11) % 30, 4, 0, 7); g.fill(); } }
    else if (pic === "boat") { g.fillStyle = "#2f6fb0"; g.fillRect(0, 65, w, 35); g.fillStyle = "#7a4a2a"; g.fillRect(55, 58, 50, 9); g.fillStyle = "#fff"; g.beginPath(); g.moveTo(80, 56); g.lineTo(80, 18); g.lineTo(104, 56); g.fill(); }
    else { g.fillStyle = "#e0455a"; g.beginPath(); g.arc(80, 40, 22, 0, 7); g.fill(); g.strokeStyle = "#7a4a2a"; g.beginPath(); g.moveTo(66, 56); g.lineTo(74, 74); g.moveTo(94, 56); g.lineTo(86, 74); g.stroke(); g.fillStyle = "#7a4a2a"; g.fillRect(72, 74, 16, 10); }
    g.strokeStyle = "rgba(255,255,255,0.8)"; g.lineWidth = 4; g.strokeRect(2, 2, w - 4, h - 4);
  }

  // ------------------------------------------------------------ load when the tabs open, refresh now and then
  document.addEventListener("bozo-tab", (e) => { if (e.detail === "tab-him" || e.detail === "tab-world") load(); });
  if (isOpen("tab-him") || isOpen("tab-world")) load();
  setInterval(() => { if (!document.hidden && (isOpen("tab-him") || isOpen("tab-world"))) load(); }, 60000);
})();
