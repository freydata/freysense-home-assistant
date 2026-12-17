"""Single-use HPKE messages. Never pre-share a global application credential."""

from __future__ import annotations

import json
import secrets
import struct
import time
from dataclasses import dataclass

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec, ed25519, x25519
from cryptography.hazmat.primitives.hpke import AEAD, KDF, KEM, Suite

from . import wire as w
from .permissions import requires_confirmation

SUITE = Suite(KEM.X25519, KDF.HKDF_SHA256, AEAD.AES_128_GCM)
Signer = ed25519.Ed25519PrivateKey
Receiver = x25519.X25519PrivateKey


def encode(obj: dict) -> bytes:
    return json.dumps(obj, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode()


def decode(raw: bytes) -> dict:
    def unique(items):
        result = dict(items)
        w.require(len(items) == len(result))
        return result

    obj = json.loads(raw.decode("utf8"), object_pairs_hook=unique)
    w.require(isinstance(obj, dict) and isinstance(obj.get("t"), str))
    return obj


def public(key: Signer | Receiver) -> bytes:
    return key.public_key().public_bytes_raw()


def signed(key: Signer, body: bytes) -> bytes:
    return body + key.sign(body)


def seal(key: Signer, recipient: bytes, info: bytes, obj: dict) -> bytes:
    box = SUITE.encrypt(encode(obj), x25519.X25519PublicKey.from_public_bytes(recipient), info=info)
    return signed(key, info + box)


def open_packet(key: Receiver, sender: bytes, info: bytes, packet: bytes) -> dict:
    w.require(packet.startswith(info))
    w.verify(sender, packet)
    return decode(SUITE.decrypt(packet[len(info) : -64], key, info=info))


def code(expiry: int, home: Signer, invitation: Signer) -> str:
    return "FS1." + w.enc(struct.pack("!Q", expiry) + public(home) + invitation.private_bytes_raw())


def parse_code(text: str) -> tuple[bytes, Signer]:
    w.require(text.startswith("FS1."))
    raw = w.dec(text[4:], 72)
    now = int(time.time())
    w.require(now < int.from_bytes(raw[:8], "big") <= now + 122)
    return raw[8:40], Signer.from_private_bytes(raw[40:])


def comparison(session: bytes, phone: bytes, push: bytes, action: bytes) -> str:
    material = b"FS1V" + session + phone + push + action
    return f"{int.from_bytes(w.digest(material)[:4], 'big') % 1000000:06d}"


def control_key(raw: bytes):
    w.require(len(raw) == 65 and raw[0] == 4)
    return ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), raw)


def verify_enrollment(obj: dict, session: bytes, pub: bytes) -> str:
    """Bind the additional signing key of an existing pairing to this live session."""
    w.require(set(obj) == {"t", "presence", "sig"} and obj["t"] == "presence")
    key = w.dec(obj["presence"], 65)
    control_key(key)
    w.require(key != pub)
    control_key(pub).verify(w.dec(obj["sig"]), b"FS1K" + session + key, ec.ECDSA(hashes.SHA256()))
    return w.enc(key)


def verify_command(obj: dict, session: bytes, pub: bytes, until: int, approval=None) -> dict:
    w.require(obj["t"] == "command")
    raw = w.dec(obj["body"])
    w.require(len(raw) <= 2048)
    control_key(pub).verify(w.dec(obj["sig"]), b"FS1C" + session + raw, ec.ECDSA(hashes.SHA256()))
    command = decode(raw)
    now = int(time.time())
    w.require(command["t"] == "action" and command["until"] == until and now < until)
    w.dec(command["id"], 16)
    w.require(isinstance(command["action"], str))
    if requires_confirmation(command["action"]):
        w.require(
            set(obj) == {"t", "body", "sig", "proof"} and approval and approval != pub and until <= now + 15
        )
        control_key(approval).verify(
            w.dec(obj["proof"]), b"FS1P" + session + raw, ec.ECDSA(hashes.SHA256())
        )
    else:
        w.require(set(obj) == {"t", "body", "sig"})
    return command


@dataclass(frozen=True)
class Message:
    payload: dict
    kind: int
    expires: int
    token: bytes


class Session:
    def __init__(self, role: int, key: Signer, peer: bytes, nonce: bytes):
        w.require(len(peer) == len(nonce) == 32 and role in (w.H, w.P))
        self.role, self.key, self.peer = role, key, peer
        self.inbox = Receiver.generate()
        self.pair = public(key) + peer if role == w.H else peer + public(key)
        self.hello = signed(key, b"FS1L" + bytes([role]) + self.pair + nonce + public(self.inbox))
        self.sid = b""
        self.outbox = b""
        self.tx = self.rx = 0

    def join(self, remote: bytes):
        role, pair = w.login(remote)
        w.require(not self.sid and role != self.role and pair == self.pair)
        self.outbox = remote[101:133]
        self.sid = w.digest(self.hello + remote if self.role == w.H else remote + self.hello)

    def wrap(self, obj: dict, kind: int = w.DATA, until: int | None = None) -> bytes:
        w.require(self.sid and (kind == w.DATA or (kind == w.CONTROL and self.role == w.P)))
        info = w.HEADER.pack(
            b"FS1D", self.role, kind, self.sid, self.tx + 1, until or int(time.time()) + w.TTL[kind]
        )
        msg = seal(self.key, self.outbox, info, obj)
        w.require(len(msg) <= w.LIMIT)
        self.tx += 1
        return msg

    def read(self, packet: bytes) -> Message:
        w.require(self.sid)
        kind, until = w.header(packet, 1 - self.role, self.sid, self.rx + 1)
        payload = open_packet(self.inbox, self.peer, packet[: w.HEADER.size], packet)
        w.require((payload["t"] == "command") == (kind == w.CONTROL))
        self.rx += 1
        return Message(payload, kind, until, w.digest(packet))

    def ack(self, msg: Message) -> bytes:
        return signed(self.key, b"FS1A" + bytes([self.role]) + self.sid + msg.token)

    def check_ack(self, packet: bytes) -> bytes:
        return w.ack_id(packet, 1 - self.role, self.sid, self.peer)


def new_id() -> str:
    return w.enc(secrets.token_bytes(16))
