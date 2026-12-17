"""FreySense v1 binary envelope checks. No application secrets needed by the relay."""

from __future__ import annotations

import base64
import hashlib
import re
import struct
import time

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

H, P = 0, 1
DATA, CONTROL = 1, 2
HEADER = struct.Struct("!4sBB32sQQ")
LIMIT = 65536
LOGIN_LEN = 197
TTL = {DATA: 30, CONTROL: 10}


def require(ok: object) -> None:
    if not ok:
        raise ValueError("Invalid FreySense packet")


def enc(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def dec(value: str, size: int | None = None) -> bytes:
    require(isinstance(value, str) and 0 < len(value) <= LIMIT)
    require(re.fullmatch(r"[a-zA-Z0-9_-]+", value))
    raw = base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))
    require(enc(raw) == value and (size is None or len(raw) == size))
    return raw


def digest(blob: bytes) -> bytes:
    return hashlib.sha256(blob).digest()


def verify(key: bytes, msg: bytes) -> None:
    require(len(msg) > 64)
    Ed25519PublicKey.from_public_bytes(key).verify(msg[-64:], msg[:-64])


def login(packet: bytes, challenge: bytes | None = None) -> tuple[int, bytes]:
    require(len(packet) == LOGIN_LEN and packet[:4] == b"FS1L")
    role = packet[4]
    pair = packet[5:69]
    require(role in (H, P) and pair[:32] != pair[32:])
    require(challenge is None or packet[69:101] == challenge)
    require(packet[101:133] != bytes(32))
    verify(pair[32 * role : 32 * role + 32], packet)
    return role, pair


def header(packet: bytes, role: int, session: bytes, expected: int) -> tuple[int, int]:
    require(HEADER.size + 32 + 16 + 64 < len(packet) <= LIMIT)
    magic, sender, kind, sid, seq, until = HEADER.unpack_from(packet)
    require(magic == b"FS1D" and sender == role and sid == session and seq == expected)
    require(kind == DATA or (kind == CONTROL and role == P))
    now = int(time.time())
    require(now < until <= now + TTL[kind] + 2)
    return kind, until


def ack_id(packet: bytes, role: int, session: bytes, key: bytes) -> bytes:
    require(len(packet) == 133 and packet[:5] == b"FS1A" + bytes([role]))
    require(packet[5:37] == session)
    verify(key, packet)
    return packet[37:69]
