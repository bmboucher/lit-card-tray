"""
Request signing: HMAC-SHA256 with the key that tools/deploy.py puts on the Pico, over nonces that this boot issued.
MicroPython has no hmac module, so it is built from hashlib.sha256. Nothing here prints or returns the key.
"""

import binascii
import hashlib
import os

from jig_firmware import limits

KEY_FILE = "jig_key.txt"
"""File on the Pico that holds the key as 64 hex characters."""

_KEY_CHARS = 64
_BLOCK = 64
_SALT_BYTES = 8
_NONCE_CHARS = 32
_DIGEST_CHARS = 64
_HEX_DIGITS = "0123456789abcdef"
_REQUEST_DOMAIN = "LCTJIG1"
_RESPONSE_DOMAIN = "LCTJIG1-RESPONSE"


def load_key(path: str = KEY_FILE) -> bytes | None:
    """The 32 key bytes; None unless the file holds exactly 64 hex characters."""
    try:
        with open(path, "rb") as key_file:
            content = key_file.read(_KEY_CHARS * 2).strip()
        text = content.decode()
    except (OSError, UnicodeError):
        return None
    if not _is_hex(text.lower(), _KEY_CHARS):
        return None
    return binascii.unhexlify(text)


class Authenticator:
    """Issues nonces and verifies and signs messages. Times are uptime in seconds."""

    def __init__(self, key: bytes, salt: bytes | None = None) -> None:
        padded = key + b"\x00" * (_BLOCK - len(key))
        self._inner_pad = bytes(value ^ 0x36 for value in padded)
        self._outer_pad = bytes(value ^ 0x5C for value in padded)
        self._salt = binascii.hexlify(salt if salt is not None else os.urandom(_SALT_BYTES)).decode()
        self._counter = 0
        self._used: dict[str, int] = {}

    def issue(self, now_s: int) -> str:
        """A new nonce: the salt of this boot, the time and a counter. Nothing is stored."""
        self._counter = (self._counter + 1) & 0xFFFFFFFF
        return "{}{:08x}{:08x}".format(self._salt, int(now_s) & 0xFFFFFFFF, self._counter)

    def verify(self, method: str, path: str, headers: "dict[str, str]", now_s: int) -> bool:
        """
        True when the request carries a valid, unused nonce of this boot and a correct signature. The nonce is then
        used up, unless the set of used nonces is full (ask ``is_full`` first).
        """
        nonce = headers.get("x-jig-nonce", "")
        body_hash = headers.get("x-jig-body-sha256", "")
        signature = headers.get("x-jig-auth", "")
        if not _is_hex(nonce, _NONCE_CHARS) or not _is_hex(body_hash, _DIGEST_CHARS):
            return False
        issued = int(nonce[2 * _SALT_BYTES:2 * _SALT_BYTES + 8], 16)
        age = int(now_s) - issued
        if nonce[:2 * _SALT_BYTES] != self._salt or not 0 <= age <= limits.NONCE_LIFETIME_S or nonce in self._used:
            return False
        expected = self._sign((_REQUEST_DOMAIN, method, path, nonce, body_hash))
        if not _equal(expected, signature):
            return False
        if not self.is_full(now_s):
            self._used[nonce] = issued
        return True

    def sign_response(self, request_nonce: str, status: int, body_sha256: str, next_nonce: str) -> str:
        """Signature of the answer to a signed request."""
        return self._sign((_RESPONSE_DOMAIN, request_nonce, str(status), body_sha256, next_nonce))

    def is_full(self, now_s: int) -> bool:
        """True when no further used nonce can be remembered. Expired ones are dropped first."""
        oldest = int(now_s) - limits.NONCE_LIFETIME_S
        for nonce in [nonce for nonce, issued in self._used.items() if issued < oldest]:
            del self._used[nonce]
        return len(self._used) >= limits.NONCE_MAX_USED

    ###### PRIVATE #######

    def _sign(self, fields: "tuple[str, ...]") -> str:
        message = "".join(field + "\n" for field in fields).encode()
        inner = hashlib.sha256(self._inner_pad)
        inner.update(message)
        outer = hashlib.sha256(self._outer_pad)
        outer.update(inner.digest())
        return binascii.hexlify(outer.digest()).decode()


###### PRIVATE #######

def _is_hex(text: str, length: int) -> bool:
    return len(text) == length and all(char in _HEX_DIGITS for char in text)


def _equal(expected: str, given: str) -> bool:
    """Comparison that takes the same time wherever the strings differ."""
    if len(expected) != len(given):
        return False
    difference = 0
    for first, second in zip(expected, given):
        difference |= ord(first) ^ ord(second)
    return difference == 0
