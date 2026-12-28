import base64, os, zlib
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
# AES-256-GCM. The key never enters the repo: it is a repo secret here and an environment variable for the sender.
def _k(): return AESGCM(base64.b64decode(os.environ["BOX_KEY"], validate=True))
def lock(b, what):
    n = os.urandom(12)
    return n + _k().encrypt(n, zlib.compress(b), what.encode())
def unlock(b, what): return zlib.decompress(_k().decrypt(b[:12], b[12:], what.encode()))
