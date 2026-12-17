"""Device grants and short-lived invitations live only on this Home Assistant."""

from __future__ import annotations

import asyncio
import copy
import random
import time
from dataclasses import dataclass, field

from . import wire as w
from .catalog import valid_user
from .crypto import (
    Signer,
    code,
    comparison,
    control_key,
    encode,
    new_id,
    public,
    verify_command,
    verify_enrollment,
)
from .link import RELAY, Link
from .permissions import label


@dataclass
class Invitation:
    id: str
    admin: str
    user: str
    grants: dict
    title: str
    home: Signer = field(default_factory=Signer.generate)
    temporary: Signer = field(default_factory=Signer.generate)
    expiry: int = field(default_factory=lambda: int(time.time()) + 120)
    link: Link | None = None
    task: asyncio.Task | None = None
    candidate: dict | None = None
    confirmed: bool = False
    consumed: bool = False
    compare: str | None = None
    read_only: bool = False

    def valid(self):
        return not self.consumed and int(time.time()) < self.expiry


class Manager:
    def __init__(self, http, catalog, store, home_name, *, url=RELAY):
        self.http, self.catalog, self.store, self.home_name = http, catalog, store, home_name
        self.url = url
        self.devices = {}
        self.pending = {}
        self.persist = asyncio.Lock()
        self.closed = False
        self.backing_up = False
        self.restore_notice = False

    async def load(self):
        stored = await self.store.async_load() or {"devices": {}}
        self.restore_notice = stored.get("detached") is True
        if self.restore_notice:
            return
        for uid, record in stored["devices"].items():
            if record.get("disabled"):
                continue
            self.devices[uid] = Peer(self, uid, record)

    def start_ready(self):
        for peer in self.devices.values():
            if peer.enabled and peer.task is None:
                peer.start()

    async def renamed(self, old, new):
        entry = self.catalog.entities.async_get(new)
        if not entry or not old or not new:
            return
        key = self.catalog.uid(new, entry)
        touched = False
        for peer in self.devices.values():
            grant = peer.record["grants"].get(key)
            if not peer.enabled or not grant or grant["entity"] != old:
                continue
            # Only follow the exact registry identity. Never follow a replacement
            # entity by its display name or old entity_id. Reset history at rename.
            grant["entity"] = new
            grant["epoch"] = new_id()
            grant["read_epoch"] = new_id()
            grant["since"] = int(time.time()) + 1
            peer.index()
            peer.changed(None)
            touched = True
        if touched:
            await self.save()

    async def stop(self):
        self.closed = True
        tasks = [p.task for p in [*self.devices.values(), *self.pending.values()] if p.task]
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        self.pending.clear()

    async def _verified_write(self, payload):
        # Store can log failures without propagating them. Check a fresh generation.
        payload["generation"] = new_id()
        try:
            await self.store.async_save(payload)
            if await self.store.async_load() != payload:
                raise OSError("Local storage verification failed")
        except Exception:  # noqa: BLE001 - prevent Home Assistant storage errors leaking private paths or records
            raise OSError("Local storage unavailable") from None

    async def _write_devices(self):
        devices = {k: p.record for k, p in self.devices.items() if not p.record.get("disabled")}
        await self._verified_write({"devices": copy.deepcopy(devices)})
        self.restore_notice = False

    async def save(self):
        async with self.persist:
            # No pairing keys can be written to the file while HA copies its
            # contents. Changes (including revocations) stay live in memory.
            if not self.backing_up:
                await self._write_devices()

    async def commit_setting(self, peer, field, key, value, *, targets, reset_run=False):
        """Publish a single rule or mapping only after HA has confirmed it.

        Keep live grants and other peers separate from the durable candidate.
        A policy edit or revocation during a slow disk write always wins.
        """
        w.require(field in {"rules", "progress"} and type(key) is str)
        original = peer.record[field]
        grants = {target: peer.record["grants"].get(target) for target in targets}

        async def allowed():
            user = await self.catalog.get_user(peer.record)
            if (
                self.backing_up
                or self.closed
                or self.devices.get(peer.uid) is not peer
                or not peer.enabled
                or not peer.access_ready.is_set()
                or not valid_user(user)
                or peer.record[field] is not original
            ):
                return False
            for target, grant in grants.items():
                if not grant or peer.record["grants"].get(target) is not grant:
                    return False
                item = self.catalog.current(user, peer.record, target)
                if not item or item["sensitive"]:
                    return False
            return True

        async with self.persist:
            w.require(await allowed())
            devices = copy.deepcopy(
                {k: p.record for k, p in self.devices.items() if not p.record.get("disabled")}
            )
            candidate = devices[peer.uid]
            if value is None:
                candidate[field].pop(key, None)
            else:
                candidate[field][key] = copy.deepcopy(value)
            if reset_run:
                previous = candidate.get("runs", {}).pop(key, None)
                if previous:
                    candidate["destinations"].pop("update:" + previous, None)
            try:
                await self._verified_write({"devices": devices})
                w.require(await allowed())
            except BaseException:
                # A verification error may follow a completed write. Restore
                # only the current live set, never a now-revoked snapshot.
                try:
                    await self._write_devices()
                except OSError:
                    peer.error = "storage"
                raise
            if value is None:
                original.pop(key, None)
            else:
                original[key] = value
            if reset_run:
                peer.alerts.forget(key)
            self.restore_notice = False

    async def before_backup(self):
        async with self.persist:
            if self.backing_up or self.closed:
                return
            self.backing_up = True
            try:
                await self._verified_write(
                    {"devices": {}, "detached": bool(self.devices) or self.restore_notice}
                )
            except BaseException:
                self.backing_up = False
                raise

    async def after_backup(self):
        async with self.persist:
            if not self.backing_up or self.closed:
                return
            try:
                # The live collection may have lost a pairing during the backup.
                # Never write an older snapshot over a revocation.
                if self.devices or not self.restore_notice:
                    await self._write_devices()
            finally:
                self.backing_up = False

    def changed(self, eid):
        for peer in self.devices.values():
            peer.changed(eid)

    async def invite(self, admin, user, choices, title, read_only=False):
        w.require(valid_user(user) and not self.closed and not self.backing_up and len(self.pending) < 8)
        grants = await self.catalog.validate(user, choices)
        w.require(valid_user(user) and not self.closed and not self.backing_up and len(self.pending) < 8)
        w.require(isinstance(title, str) and 1 <= len(title.strip()) <= 60 and label(title) == title)
        w.require(
            type(read_only) is bool and not (read_only and any(g["actions"] for g in grants.values()))
        )
        ticket = Invitation(new_id(), admin, user.id, grants, title.strip(), read_only=read_only)
        self.pending[ticket.id] = ticket
        ticket.task = asyncio.create_task(self._listen(ticket))
        return {
            "id": ticket.id,
            "until": ticket.expiry,
            "code": code(ticket.expiry, ticket.home, ticket.temporary),
        }

    async def _listen(self, ticket):
        async def message(m):
            w.require(ticket.valid() and m.kind == w.DATA)
            data = m.payload
            if ticket.candidate is None:
                w.require(data["t"] == "propose")
                phone = w.dec(data["phone"], 32)
                push = w.dec(data["push"], 32)
                action = w.dec(data["control"], 65)
                control_key(action)
                w.require(len({phone, push, public(ticket.home), public(ticket.temporary), bytes(32)}) == 5)
                ticket.candidate = {
                    "phone": data["phone"],
                    "push": data["push"],
                    "control": data["control"],
                }
                if "presence" in data:
                    presence = w.dec(data["presence"], 65)
                    control_key(presence)
                    w.require(presence != action)
                    ticket.candidate["presence"] = data["presence"]
                ticket.compare = comparison(ticket.link.channel.sid, phone, push, action)
                await ticket.link.send(
                    {
                        "t": "review",
                        "read": len(ticket.grants),
                        "controlCount": sum(bool(g["actions"]) for g in ticket.grants.values()),
                        "actions": sorted({a for g in ticket.grants.values() for a in g["actions"]}),
                    }
                )
            else:
                w.require(
                    not ticket.confirmed and data["t"] == "confirm" and data["compare"] == ticket.compare
                )
                ticket.confirmed = True

        try:
            async with asyncio.timeout(max(0, ticket.expiry - time.time())):
                while ticket.valid() and not ticket.candidate:
                    ticket.link = Link(self.http, ticket.home, public(ticket.temporary), url=self.url)
                    try:
                        await ticket.link.run(message)
                    except Exception:  # noqa: BLE001 - failed handshakes must not log secrets
                        if ticket.candidate:
                            break
                    if not ticket.candidate:
                        await asyncio.sleep(random.uniform(1, 3))
        except TimeoutError:
            pass
        finally:
            self.pending.pop(ticket.id, None)

    def invitation(self, admin, uid):
        ticket = self.pending.get(uid)
        w.require(ticket and ticket.valid() and ticket.admin == admin)
        return ticket

    def status(self, admin, uid):
        ticket = self.invitation(admin, uid)
        return {
            "compare": ticket.compare,
            "confirmed": ticket.confirmed,
            "online": bool(ticket.link and ticket.link.connected.is_set()),
            "until": ticket.expiry,
        }

    async def decide(self, admin, uid, accept=False, match=None):
        ticket = self.invitation(admin, uid)
        if accept:
            w.require(
                ticket.confirmed
                and ticket.candidate
                and ticket.link.ready.is_set()
                and isinstance(match, str)
                and ticket.compare == match
            )
        ticket.consumed = True
        try:
            if not accept:
                if ticket.link and ticket.link.ready.is_set():
                    await ticket.link.send({"t": "denied"})
                return
            user = await self.catalog.get_user({"user": ticket.user})
            w.require(valid_user(user) and int(time.time()) < ticket.expiry)
            grants = await self.catalog.validate(user, list(ticket.grants.values()))
            w.require(
                not self.closed
                and not self.backing_up
                and valid_user(user)
                and int(time.time()) < ticket.expiry
            )
            record = {
                "title": ticket.title,
                "user": ticket.user,
                "read_only": ticket.read_only,
                "grants": grants,
                **ticket.candidate,
                "private": w.enc(ticket.home.private_bytes_raw()),
                "rules": {},
                "progress": {},
                "destinations": {},
            }
            peer = Peer(self, uid, record)
            self.devices[uid] = peer
            try:
                await self.save()
            except BaseException:
                self.devices.pop(uid, None)
                raise
            peer.start()
            # Both people have confirmed the comparison and the new record is
            # durable. Never turn a lost transport receipt into a second grant.
            try:
                await ticket.link.send({"t": "approved", "name": self.home_name}, wait=True)
            except asyncio.CancelledError:
                if asyncio.current_task().cancelling():
                    raise
                return False
            except (TimeoutError, OSError, ValueError, RuntimeError):
                return False
            return True
        finally:
            if ticket.task:
                ticket.task.cancel()
            self.pending.pop(uid, None)

    async def modify(self, uid, choices, read_only=None):
        peer = self.devices[uid]
        # An empty edit pauses all sharing without losing the device pairing.
        # A fresh invitation still requires at least one approved reading.
        user = await self.catalog.get_user(peer.record)
        w.require(valid_user(user))
        grants = {} if choices == [] else await self.catalog.validate(user, choices)
        if read_only is None:
            read_only = peer.record.get("read_only", False)
        w.require(
            type(read_only) is bool and not (read_only and any(g["actions"] for g in grants.values()))
        )
        old = peer.record["grants"]
        for key in grants.keys() & old.keys():
            grants[key]["since"] = old[key]["since"]
            grants[key]["read_epoch"] = old[key].get("read_epoch", old[key]["epoch"])
        # Apply revocation synchronously before any further await. Drop removed rules as well.
        w.require(
            self.devices.get(uid) is peer
            and peer.enabled
            and peer.access_ready.is_set()
            and not self.backing_up
        )
        peer.access_ready.clear()
        peer.record["grants"] = grants
        peer.record["read_only"] = read_only
        peer.record["rules"] = {i: r for i, r in peer.record["rules"].items() if r["target"] in grants}
        peer.record["progress"] = {
            i: r
            for i, r in peer.record["progress"].items()
            if all(
                not r.get(k) or r[k] in grants for k in ("target", "level", "power", "goal", "remaining")
            )
        }
        peer.alerts.trim()
        peer.index()
        peer.changed(None)
        try:
            await self.save()
        except BaseException:
            peer.record["disabled"] = True
            peer.record["grants"].clear()
            peer.record["destinations"].clear()
            peer.error = "storage"
            if peer.task:
                peer.task.cancel()
            raise
        finally:
            peer.access_ready.set()

    async def revoke(self, uid):
        peer = self.devices[uid]
        peer.record["disabled"] = True
        peer.record["grants"].clear()
        peer.record["destinations"].clear()
        peer.changed(None)
        try:
            await self.save()
            self.devices.pop(uid, None)
            if peer.link and peer.link.ready.is_set():
                try:
                    async with asyncio.timeout(2):
                        await peer.link.send({"t": "revoked"}, wait=True)
                except asyncio.CancelledError:
                    if asyncio.current_task().cancelling():
                        raise
                    peer.error = "disconnected"
                except Exception:  # noqa: BLE001 - never include remote error payloads in logs
                    peer.error = "disconnected"
        finally:
            if peer.task:
                peer.task.cancel()
                await asyncio.gather(peer.task, return_exceptions=True)

    def overview(self):
        return [
            {
                "id": k,
                "title": p.record["title"],
                "user": p.record["user"],
                "count": len(p.record["grants"]),
                "controls": sum(bool(g["actions"]) for g in p.record["grants"].values()),
                "read_only": p.record.get("read_only", False),
                "online": bool(p.link and p.link.ready.is_set()),
                "connected": bool(p.link and p.link.connected.is_set()),
                "last": p.last,
                "error": p.error,
            }
            for k, p in self.devices.items()
        ]


class Peer:
    def __init__(self, owner, uid, record):
        self.owner, self.uid, self.record = owner, uid, record
        self.catalog = owner.catalog
        self.link = self.task = None
        self.last = 0
        self.error = None
        self.dirty = asyncio.Event()
        self.access_ready = asyncio.Event()
        self.access_ready.set()
        self.full = True
        self.keys = set()
        self.visible = {}
        self.serial = 0
        self.recent = {}
        self.operations = {}
        self.last_query = 0.0
        self.last_action = 0.0
        self.index()
        from .alerts import Alerts

        self.alerts = Alerts(self)

    def index(self):
        self.by_entity = {g["entity"]: k for k, g in self.record["grants"].items()}

    def start(self):
        self.task = asyncio.create_task(self.connect())

    def changed(self, eid):
        if eid is None:
            self.full = True
        elif eid in self.by_entity:
            self.keys.add(self.by_entity[eid])
        else:
            return
        self.dirty.set()
        if hasattr(self, "alerts"):
            self.alerts.wake.set()

    @property
    def enabled(self):
        return not self.owner.closed and not self.record.get("disabled")

    async def connect(self):
        attempts = 0
        alert_task = asyncio.create_task(self.alerts.run())
        try:
            while self.enabled:
                self.link = Link(
                    self.owner.http,
                    Signer.from_private_bytes(w.dec(self.record["private"], 32)),
                    w.dec(self.record["phone"], 32),
                    url=self.owner.url,
                )
                self.serial = 0
                self.visible.clear()
                start = time.monotonic()
                event_task = asyncio.create_task(self.publish())
                try:
                    await self.link.run(self.dispatch, self.ready)
                except Exception:  # noqa: BLE001 - isolate individual devices and avoid recording private state
                    self.error = "disconnected"
                finally:
                    event_task.cancel()
                    await asyncio.gather(event_task, return_exceptions=True)
                # A normal foreground visit, CarPlay handoff or widget refresh
                # often lasts less than twenty seconds. Count only unsuccessful
                # links towards the exponential delay. Keep jitter in both cases.
                healthy = self.link.verified_receipt or time.monotonic() - start > 20
                if healthy:
                    attempts = 0
                pause = min(45, 0.6 * 2 ** min(7, attempts))
                await asyncio.sleep(random.uniform(pause / 2, pause))
                if not healthy:
                    attempts = min(attempts + 1, 7)
        finally:
            alert_task.cancel()
            active = list(self.operations.values())
            for job in active:
                job.cancel()
            await asyncio.gather(alert_task, *active, return_exceptions=True)
            self.link = None

    async def ready(self):
        self.error = None
        self.last = int(time.time())
        self.changed(None)

    @staticmethod
    def report_only(before, current):
        """A newer timestamp for the exact same authorized reading."""
        return bool(
            before
            and current
            and current.get("reported", -1) > before.get("reported", -1)
            and before | {"reported": current["reported"]} == current
        )

    async def publish_reports(self, user, reports):
        """Compact confirmations never partially commit an inventory or change a value."""
        while reports and self.enabled and not self.full and self.access_ready.is_set():
            page = {}
            while reports and len(page) < 80:
                key, stamp = reports.popitem()
                if key not in self.keys and key in self.visible:
                    page[key] = stamp
            if not page:
                continue
            self.serial += 1
            await self.link.send(
                {
                    "t": "delta",
                    "version": self.serial,
                    "part": 0,
                    "final": True,
                    "items": [],
                    "removed": [],
                    "name": "",
                    "reports": page,
                },
                permitted=lambda rows=page: (
                    self.enabled
                    and not self.full
                    and self.access_ready.is_set()
                    and valid_user(user)
                    and all(self.catalog.readable(user, self.record, key) for key in rows)
                ),
            )
            for key, stamp in page.items():
                self.visible[key] = self.visible[key] | {"reported": stamp}
            await asyncio.sleep(0)

    async def expand_presets(self, user):
        grants = self.record["grants"]
        if self.owner.backing_up or not any(g.get("simple") for g in grants.values()):
            return
        additions = await self.catalog.additions(user, self.record)
        # A concurrent modification or revocation always wins.
        if (not additions or not self.enabled or not self.access_ready.is_set()
                or self.owner.backing_up or grants is not self.record["grants"] or not valid_user(user)):
            return
        self.access_ready.clear()
        try:
            grants.update(additions)
            self.index()
            await self.owner.save()
        except BaseException:
            for key in additions:
                grants.pop(key, None)
            self.index()
            raise
        finally:
            self.access_ready.set()
        if self.enabled:
            self.keys.update(additions)
            self.alerts.wake.set()

    async def publish(self):
        await self.link.ready.wait()
        try:
            check_at = time.monotonic() + 15
            reports_at = time.monotonic() + 60
            while self.enabled:
                try:
                    async with asyncio.timeout(max(0.01, check_at - time.monotonic())):
                        await self.dirty.wait()
                        await asyncio.sleep(0.12)
                except TimeoutError:
                    pass
                self.dirty.clear()
                await self.access_ready.wait()
                if not self.enabled:
                    return
                user = await self.catalog.get_user(self.record)
                if not valid_user(user):
                    await self.link.send({"t": "revoked"}, wait=True)
                    await self.link.close()
                    return
                reports = {}
                if self.full or time.monotonic() >= check_at:
                    await self.expand_presets(user)
                    if not self.enabled or not self.access_ready.is_set():
                        continue
                if time.monotonic() >= check_at:
                    now = time.monotonic()
                    check_at = now + 15
                    send_all_reports = now >= reports_at
                    if send_all_reports:
                        reports_at = now + 60
                    live_keys = {
                        p[role]
                        for p in self.record["progress"].values()
                        for role in ("target", "level", "power", "remaining")
                        if p.get(role)
                    }
                    # Re-evaluate silent items locally. Never retransmit a large
                    # house on a timer. The client receives only actual changes.
                    for idx, key in enumerate(tuple(self.record["grants"])):
                        if self.full or not self.enabled or not self.access_ready.is_set():
                            break
                        if idx and idx % 80 == 0:
                            await asyncio.sleep(0)
                        current = self.catalog.current(user, self.record, key, include_report=True)
                        before = self.visible.get(key)
                        if before == current or key in self.keys:
                            continue
                        if self.report_only(before, current):
                            if send_all_reports or key in live_keys:
                                reports[key] = current["reported"]
                        else:
                            self.keys.add(key)
                if not self.access_ready.is_set():
                    continue
                if not self.full and not self.keys:
                    if reports:
                        await self.publish_reports(user, reports)
                    continue
                full, self.full = self.full, False
                selected = list(self.record["grants"]) if full else list(self.keys)
                if full:
                    reports.clear()
                else:
                    for key in self.keys:
                        reports.pop(key, None)
                self.keys.clear()
                self.serial += 1
                token = self.serial
                section = []
                removed = []
                membership_changed = False
                if full:
                    self.visible.clear()
                length = 0
                index = 0

                async def emit(last, *, snapshot=full, batch_id=token, reader=user):
                    nonlocal length, index, section, removed
                    if self.enabled and not self.full:
                        await self.link.send(
                            {
                                "t": "snapshot" if snapshot else "delta",
                                "version": batch_id,
                                "part": index,
                                "final": last,
                                "items": section,
                                "removed": removed,
                                "name": self.owner.home_name if snapshot and index == 0 else "",
                            },
                            permitted=lambda: (
                                self.enabled
                                and not self.full
                                and self.access_ready.is_set()
                                and valid_user(reader)
                                and all(
                                    self.catalog.readable(reader, self.record, row["id"]) for row in section
                                )
                            ),
                        )
                        for row in section:
                            self.visible[row["id"]] = row
                        for hidden in removed:
                            self.visible.pop(hidden, None)
                    length = 0
                    index += 1
                    section = []
                    removed = []

                for key in selected:
                    if not self.enabled or self.full:
                        break
                    item = self.catalog.current(user, self.record, key, include_report=True)
                    if not full and (item is not None) != (key in self.visible):
                        membership_changed = True
                    if item:
                        size = len(encode(item))
                        if length + size > 41000:
                            await emit(False)
                            user = await self.catalog.get_user(self.record)
                            item = self.catalog.current(user, self.record, key, include_report=True)
                        if item:
                            section.append(item)
                            length += size + 1
                    if not item and not full:
                        removed.append(key)
                        length += 32
                    if length >= 38000 or len(section) + len(removed) >= 80:
                        await emit(False)
                        await asyncio.sleep(0)
                        user = await self.catalog.get_user(self.record)
                if self.full:
                    # Partial batches are discarded by a fresh authenticated snapshot.
                    continue
                await emit(True)
                if self.enabled and (full or membership_changed):
                    # An integration that starts late may also restore a rule
                    # or progress source after the initial snapshot.
                    await self.alerts.settings(user)
                if reports:
                    await self.publish_reports(user, reports)
        except Exception:  # noqa: BLE001 - fail closed and never log private entity data
            if self.enabled:
                self.error = "sync"
                await self.link.close()
            # During revocation the administrator's task owns the socket until
            # the signed revocation notice has been acknowledged or timed out.

    async def operate(self, link, cmd):
        """One execution, bound to this signed request and this session."""
        target = cmd["target"]

        async def report(status, *, pending=False):
            if self.enabled and self.link is link and link.ready.is_set():
                self.changed(self.record["grants"].get(target, {}).get("entity"))
                await link.send({
                    "t": "result", "id": cmd["id"], "status": status, "pending": pending,
                })

        try:
            if not self.enabled or self.link is not link or not link.ready.is_set():
                return
            try:
                status = await self.catalog.act(
                    self.record, cmd, pending=lambda result: report(result, pending=True)
                )
            except (ValueError, KeyError, TypeError):
                status = "denied"
            except Exception:  # noqa: BLE001 - never disclose third-party exceptions
                status = "unknown"
            await report(status)
        except Exception:  # noqa: BLE001 - result delivery lost, never replay the service
            if self.enabled and self.link is link:
                await link.close()
        finally:
            self.operations.pop(target, None)

    async def dispatch(self, msg):
        await self.access_ready.wait()
        if not self.enabled:
            # No service or state is exposed while the final notice drains.
            return
        w.require(int(time.time()) < msg.expires)
        data = msg.payload
        kind = data["t"]
        if kind == "command":
            cmd = verify_command(
                data,
                self.link.channel.sid,
                w.dec(self.record["control"], 65),
                msg.expires,
                w.dec(self.record["presence"], 65) if self.record.get("presence") else None,
            )
            now = time.monotonic()
            self.recent = {k: t for k, t in self.recent.items() if now - t < 90}
            target = cmd["target"]
            w.require(isinstance(target, str))
            if (cmd["id"] in self.recent or now - self.last_action < 0.25
                    or target in self.operations or len(self.operations) >= 8):
                await self.link.send({"t": "result", "id": cmd["id"], "status": "denied"})
            else:
                self.recent[cmd["id"]] = self.last_action = now
                # Acknowledge receipt before the short signed packet expires. A slow
                # integration must not block other commands, sync, or revocation.
                self.operations[target] = asyncio.create_task(self.operate(self.link, cmd))
            return
        if kind == "disconnect":
            asyncio.create_task(self.owner.revoke(self.uid))
            return
        user = await self.catalog.get_user(self.record)
        w.require(valid_user(user) and self.enabled)
        if kind == "presence":
            key = verify_enrollment(data, self.link.channel.sid, w.dec(self.record["control"], 65))
            if "presence" in self.record:
                w.require(self.record["presence"] == key)
                return
            self.record["presence"] = key
            try:
                await self.owner.save()
            except BaseException:
                self.record.pop("presence", None)
                raise
            self.changed(None)
            return
        if kind == "presentation":
            w.require(set(data) == {"t", "kind"} and data["kind"] in ("interactive", "background"))
            self.link.background_only = data["kind"] == "background"
            self.link.presentation_known.set()
            return
        if kind == "sync":
            w.require(time.monotonic() - self.last_query >= 0.7)
            self.last_query = time.monotonic()
            self.changed(None)
        elif kind == "history":
            key = data["target"]
            response = {"t": "history", "target": key, "id": data["id"], "status": "unavailable"}
            grant = self.record["grants"].get(key)
            epoch = grant and grant["epoch"]
            if time.monotonic() - self.last_query > 0.3:
                self.last_query = time.monotonic()
                try:
                    points = await self.catalog.history(self.record, key, data["hours"])
                    if points is not None:
                        response.update(points=points, status="ok")
                except Exception:  # noqa: BLE001 - a recorder error must not expose database details
                    response["status"] = "unavailable"
            if self.enabled:
                # The recorder and socket can both be slow. Recheck the
                # grant after waiting for send capacity as well.
                def permitted():
                    if response["status"] != "ok":
                        return self.enabled
                    return (
                        self.enabled
                        and self.access_ready.is_set()
                        and self.record["grants"].get(key) is grant
                        and grant["epoch"] == epoch
                        and self.catalog.readable(user, self.record, key, allow_sensitive=False)
                    )

                await self.link.send(response, permitted=permitted)
        else:
            await self.alerts.handle(user, data)
