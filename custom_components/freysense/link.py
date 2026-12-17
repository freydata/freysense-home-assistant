"""Outbound-only transport. One channel, no unbounded offline work queues."""

from __future__ import annotations

import asyncio
import contextlib
import json
import time
from collections.abc import Awaitable, Callable
from typing import Any

from aiohttp import ClientSession, WSMsgType

from . import wire as w
from .crypto import Message, Session, Signer, encode, signed

RELAY = "wss://relay.freysense.com/v1"


class Link:
    def __init__(
        self, http: ClientSession, key: Signer, phone: bytes, *, url: str = RELAY, role: int = w.H
    ):
        self.http, self.key, self.phone, self.role = http, key, phone, role
        pub = key.public_key().public_bytes_raw()
        pair = pub + phone if role == w.H else phone + pub
        self.url = url + "/" + w.digest(pair)[:1].hex()
        self.ws = self.channel = None
        self.window: dict[bytes, asyncio.Future] = {}
        self.aux_pending: dict[int, asyncio.Future] = {}
        self.lock = asyncio.Lock()
        self.connected = asyncio.Event()
        self.ready = asyncio.Event()
        self.verified_receipt = False
        # Session-only hint from the paired phone. A background snapshot
        # can't present a local Live Activity. No user policy is changed.
        self.presentation_known = asyncio.Event()
        self.background_only = False
        self.aux_seq = 0
        self.credit = 1024 * 1024
        self.replenished = time.monotonic()

    async def close(self):
        self.ready.clear()
        if self.ws and not self.ws.closed:
            await self.ws.close()

    async def send(self, payload: dict, *, kind=w.DATA, until=None, wait=False, permitted=None):
        async with asyncio.timeout(8):
            async with self.lock:
                w.require(self.ready.is_set())
                if len(self.window) >= 24:
                    await asyncio.shield(next(iter(self.window.values())))
                # Pace bulk state on this link only. Control/confirmation packets
                # use the remaining per-device allowance. A fresh grant check is
                # necessary after waiting for any earlier receipt.
                if payload.get("t") in ("snapshot", "delta"):
                    now = time.monotonic()
                    pace = 350 * 1024
                    self.credit = min(1024 * 1024, self.credit + (now - self.replenished) * pace)
                    cost = len(encode(payload)) + 192
                    if cost > self.credit:
                        await asyncio.sleep((cost - self.credit) / pace)
                    self.credit = max(0, self.credit - cost)
                    self.replenished = time.monotonic()
                w.require(self.ready.is_set() and (permitted is None or permitted()))
                packet = self.channel.wrap(payload, kind, until)
                future = asyncio.get_running_loop().create_future()
                self.window[w.digest(packet)] = future
                await self.ws.send_bytes(packet)
            if wait:
                await future
            return future

    async def aux(self, body: dict, permitted=None) -> dict:
        if not self.connected.is_set() or len(self.aux_pending) >= 8:
            return {"ok": False}
        async with asyncio.timeout(7):
            async with self.lock:
                if not self.connected.is_set() or (permitted is not None and not permitted()):
                    return {"ok": False}
                self.aux_seq += 1
                idx = self.aux_seq
                header = (
                    (b"FS1P" if self.role == w.H else b"FS1R")
                    + w.digest(self.channel.hello)
                    + idx.to_bytes(8, "big")
                )
                future = asyncio.get_running_loop().create_future()
                self.aux_pending[idx] = future
                await self.ws.send_bytes(signed(self.key, header + encode(body)))
            try:
                return await future
            finally:
                self.aux_pending.pop(idx, None)

    async def run(self, on_message: Callable[[Message], Awaitable[Any]], on_ready=None):
        """One session. A disconnect destroys the channel. The owner decides if it can reconnect."""
        queue = asyncio.Queue(maxsize=32)
        async with self.http.ws_connect(
            self.url, max_msg_size=w.LIMIT, heartbeat=25, compress=0, autoclose=True
        ) as self.ws:
            async with asyncio.timeout(10):
                data = await self.ws.receive_bytes()
                w.require(len(data) == 36 and data[:4] == b"FS1N")
                self.channel = Session(self.role, self.key, self.phone, data[4:])
                await self.ws.send_bytes(self.channel.hello)
            self.connected.set()

            async def consumer():
                try:
                    while True:
                        msg = await queue.get()
                        if msg is None:
                            if on_ready:
                                await on_ready()
                        else:
                            await on_message(msg)
                            await self.ws.send_bytes(self.channel.ack(msg))
                finally:
                    if not self.ws.closed:
                        await self.ws.close()

            task = asyncio.create_task(consumer())
            try:
                async for frame in self.ws:
                    w.require(frame.type == WSMsgType.BINARY)
                    data = frame.data
                    if data[:4] == b"FS1L":
                        self.channel.join(data)
                        self.ready.set()
                        queue.put_nowait(None)
                    elif data[:4] == b"FS1A":
                        token = self.channel.check_ack(data)
                        w.require(token in self.window)
                        # Only a valid receipt for one of this channel's actual
                        # frames proves that a short phone visit was successful.
                        self.verified_receipt = True
                        future = self.window.pop(token)
                        if not future.done():
                            future.set_result(True)
                    elif data[:4] == b"FS1Y":
                        idx = int.from_bytes(data[4:12], "big")
                        future = self.aux_pending.get(idx)
                        if future and not future.done():
                            future.set_result(json.loads(data[12:]))
                    else:
                        queue.put_nowait(self.channel.read(data))
            finally:
                self.connected.clear()
                self.ready.clear()
                for future in [*self.window.values(), *self.aux_pending.values()]:
                    if not future.done():
                        future.cancel()
                self.window.clear()
                self.aux_pending.clear()
                task.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await task
                self.channel = None
