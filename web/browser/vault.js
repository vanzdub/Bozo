// Opens Bozo's locked files in the owner's browser (same format as robot/vault.py):
// b"BZV1" + 16-byte nonce + ciphertext + 32-byte HMAC-SHA256 tag, with an HMAC-SHA256
// counter-mode stream. Also signs admin mail. The key never leaves this browser.
(function () {
  "use strict";
  const enc = new TextEncoder();
  const MAGIC = [66, 90, 86, 49];      // "BZV1"

  async function rawKey(secret) {
    const s = (secret || "").trim();
    if (!s) throw new Error("no vault key");
    if (/^[0-9a-fA-F]{64}$/.test(s)) return new Uint8Array(s.match(/../g).map((h) => parseInt(h, 16)));
    return new Uint8Array(await crypto.subtle.digest("SHA-256", enc.encode(s)));
  }
  function hmacKey(bytes) {
    return crypto.subtle.importKey("raw", bytes, { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  }
  async function hmac(keyBytes, data) {
    return new Uint8Array(await crypto.subtle.sign("HMAC", await hmacKey(keyBytes), data));
  }
  async function sub(secret, label) { return hmac(await rawKey(secret), enc.encode(label)); }
  function hex(b) { return Array.from(b).map((x) => x.toString(16).padStart(2, "0")).join(""); }

  async function decrypt(buf, secret) {
    const b = new Uint8Array(buf);
    if (b.length < 52 || MAGIC.some((m, i) => b[i] !== m)) throw new Error("that isn't a locked Bozo file");
    const nonce = b.slice(4, 20), ct = b.slice(20, b.length - 32), tag = b.slice(b.length - 32);
    const macData = b.slice(0, b.length - 32);
    const want = await hmac(await sub(secret, "mac"), macData);
    let diff = 0;
    for (let i = 0; i < 32; i++) diff |= want[i] ^ tag[i];
    if (diff) throw new Error("wrong key, or the file was damaged");
    const ek = await hmacKey(await sub(secret, "enc"));
    const blocks = Math.ceil(ct.length / 32);
    const out = new Uint8Array(ct.length);
    const jobs = [];
    for (let i = 0; i < blocks; i++) {
      const msg = new Uint8Array(24); msg.set(nonce, 0);
      new DataView(msg.buffer).setUint32(16, Math.floor(i / 4294967296)); new DataView(msg.buffer).setUint32(20, i >>> 0);
      jobs.push(crypto.subtle.sign("HMAC", ek, msg).then((ks) => {
        const k = new Uint8Array(ks), o = i * 32;
        for (let j = 0; j < 32 && o + j < ct.length; j++) out[o + j] = ct[o + j] ^ k[j];
      }));
      if (jobs.length >= 512) { await Promise.all(jobs); jobs.length = 0; }
    }
    await Promise.all(jobs);
    return out;
  }

  async function sign(text, secret) { return hex(await hmac(await sub(secret, "admin"), enc.encode(text))); }

  window.BozoVault = { decrypt, sign };
})();
