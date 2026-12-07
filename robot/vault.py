"""His memory file, locked, so it can live in a public GitHub repo.

The shared Bozo (DESIGN.md section 39) keeps his whole memory in the repo between
wake-ups. The repo is public, and his memory holds hidden things (fuel and progress,
visitor hashes), so the file is encrypted before it is saved there and only the
wake-up runner (with the BOZO_VAULT_KEY secret) and the owner's admin page (with the
same key pasted in) can open it.

Standard library only: a stream cipher made from HMAC-SHA256 in counter mode, then
an HMAC-SHA256 tag over everything (encrypt-then-MAC). web/browser/vault.js does the
same with the browser's WebCrypto, so the admin page can open an export.

Format: b"BZV1" + 16-byte nonce + ciphertext + 32-byte tag.
"""
import hashlib
import hmac
import os
import struct

MAGIC = b"BZV1"


class VaultError(ValueError):
    pass


def make_key():
    """A new random key, as 64 hex characters (what goes in the BOZO_VAULT_KEY secret)."""
    return os.urandom(32).hex()


def _key(secret):
    secret = (secret or "").strip()
    if not secret:
        raise VaultError("no vault key")
    try:
        k = bytes.fromhex(secret)
        if len(k) == 32:
            return k
    except ValueError:
        pass
    return hashlib.sha256(secret.encode("utf-8")).digest()


def _sub(k, label):
    return hmac.new(k, label, hashlib.sha256).digest()


def _stream(enc_key, nonce, n):
    out = bytearray()
    i = 0
    while len(out) < n:
        out += hmac.new(enc_key, nonce + struct.pack(">Q", i), hashlib.sha256).digest()
        i += 1
    return bytes(out[:n])


def _xor(a, b):
    return (int.from_bytes(a, "big") ^ int.from_bytes(b, "big")).to_bytes(len(a), "big") if a else b""


def encrypt(data, secret, nonce=None):
    k = _key(secret)
    nonce = nonce or os.urandom(16)
    ct = _xor(data, _stream(_sub(k, b"enc"), nonce, len(data)))
    tag = hmac.new(_sub(k, b"mac"), MAGIC + nonce + ct, hashlib.sha256).digest()
    return MAGIC + nonce + ct + tag


def decrypt(blob, secret):
    if len(blob) < 4 + 16 + 32 or blob[:4] != MAGIC:
        raise VaultError("that isn't a locked Bozo file")
    k = _key(secret)
    nonce, ct, tag = blob[4:20], blob[20:-32], blob[-32:]
    want = hmac.new(_sub(k, b"mac"), MAGIC + nonce + ct, hashlib.sha256).digest()
    if not hmac.compare_digest(want, tag):
        raise VaultError("wrong key, or the file was damaged")
    return _xor(ct, _stream(_sub(k, b"enc"), nonce, len(ct)))


def sign(text, secret):
    """A short signature the owner's admin page puts on admin requests in the mailbox."""
    return hmac.new(_sub(_key(secret), b"admin"), text.encode("utf-8"), hashlib.sha256).hexdigest()


def check_sign(text, sig, secret):
    return bool(sig) and hmac.compare_digest(sign(text, secret), str(sig))
