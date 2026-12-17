"""Local, per-device rules. Do not copy raw events, user templates or token lists to the relay."""

from __future__ import annotations

import asyncio
import math
import secrets
import time
from datetime import datetime
from zoneinfo import ZoneInfo

from . import wire as w
from .crypto import new_id, public, seal
from .permissions import label, number

TRIGGERS = {"change", "equals", "above", "below", "reached", "stale", "offline", "finished", "progress"}
ACTIVE = {
    "on",
    "true",
    "charging",
    "running",
    "active",
    "cleaning",
    "in_progress",
    "in progress",
    "washing",
    "drying",
    "heating",
}
INVALID = {"unavailable", "unknown", ""}
CAPS = {"alert", "start", "update"}
ROLES = ("target", "level", "power", "goal", "remaining")


def num(v):
    try:
        n = float(v)
        return n if math.isfinite(n) else None
    except (ValueError, TypeError):
        return None


def rule_from(raw):
    w.require(isinstance(raw, dict))
    w.dec(raw["id"], 16)
    w.require(raw["kind"] in TRIGGERS)
    rule = {k: raw[k] for k in ("id", "target", "kind")}
    for k, default in (("enabled", True), ("sound", True), ("summary", False), ("preview", False)):
        rule[k] = raw.get(k, default)
        w.require(type(rule[k]) is bool)
    for k, low, high, default in (
        ("delay", 0, 86400, 0),
        ("interval", 10, 86400, 60),
        ("quietStart", -1, 1439, -1),
        ("quietEnd", -1, 1439, -1),
        ("days", 1, 127, 127),
    ):
        rule[k] = raw.get(k, default)
        w.require(type(rule[k]) is int and low <= rule[k] <= high)
    start, end = rule["quietStart"], rule["quietEnd"]
    w.require((start == end == -1) or (start >= 0 and end >= 0 and start != end))
    for k in ("threshold", "hysteresis"):
        rule[k] = raw.get(k, 0)
        w.require(number(rule[k]) and abs(rule[k]) < 1e12)
    w.require(rule["hysteresis"] >= 0)
    for k in ("before", "after", "zone", "format"):
        default = "UTC" if k == "zone" else ""
        value = raw.get(k, default)
        w.require(isinstance(value, str) and value == label(value, 120))
        rule[k] = value
    if rule["kind"] == "equals":
        w.require(rule["after"])
    if rule["kind"] == "stale":
        w.require(rule["delay"] >= 60)
    # Template remains on the phone for rendering, never evaluated as code.
    residual = rule["format"]
    for field in ("name", "old", "new", "unit", "limit"):
        residual = residual.replace("{" + field + "}", "")
    w.require("{" not in residual and "}" not in residual)
    return rule


def permitted(rule, now, zone):
    loc = datetime.fromtimestamp(now, zone)
    minute = loc.hour * 60 + loc.minute
    a, b = rule["quietStart"], rule["quietEnd"]
    quiet = a >= 0 and b >= 0 and (a <= minute < b if a <= b else minute >= a or minute < b)
    return bool(rule["days"] & (1 << loc.weekday())) and not quiet


class Watch:
    def __init__(self):
        self.previous = None
        self.last = 0
        self.pending = None
        self.armed = None
        # A pending event holds (earliest delivery, first value, count).
        # Forget all three together when an observation becomes unreliable.

    def step(self, rule, item, now, zone):
        new = item["state"]
        old = self.previous
        self.previous = new
        kind = rule["kind"]
        triggered = False
        if not rule["enabled"]:
            self.pending = self.previous = self.armed = None
            return
        if kind == "stale":
            stale = now - item.get("reported", item["updated"]) / 1000 >= rule["delay"]
            triggered = stale and self.armed is True
            if not stale:
                self.pending = None
            self.armed = not stale
        elif kind == "offline":
            triggered = old is not None and old not in INVALID and new in INVALID
            if new not in INVALID:
                self.pending = None
        elif old is None or old in INVALID or new in INVALID:
            self.pending = self.armed = None
        elif kind in {"above", "below", "reached"}:
            a, b = num(old), num(new)
            threshold = rule["threshold"]
            if a is None or b is None:
                self.pending = self.armed = None
                return
            sign = -1 if kind == "below" else 1

            def matches(value):
                delta = (value - threshold) * sign
                return delta >= 0 if kind == "reached" else delta > 0

            if self.armed is None:
                self.armed = not matches(a)
            if matches(b):
                triggered = self.armed
                self.armed = False
            else:
                self.pending = None
                if (b - threshold) * sign <= -rule["hysteresis"]:
                    self.armed = True
        elif old != new:
            if kind == "progress":
                a, b = num(old), num(new)
                if a is None or b is None:
                    self.pending = None
                    return
                if a == b:
                    # A different number format is not a new reading.
                    old = new
            if kind in {"change", "equals", "progress"}:
                triggered = (
                    old != new
                    and (not rule["before"] or old == rule["before"])
                    and (not rule["after"] or new == rule["after"])
                )
            elif kind == "finished":
                triggered = old.lower() in ACTIVE and new.lower() in {
                    "off",
                    "completed",
                    "complete",
                    "done",
                    "idle",
                    "finished",
                }
            if old != new and not triggered:
                self.pending = None
        if triggered:
            due = now + (0 if kind == "stale" else rule["delay"])
            if self.pending and self.pending[0] <= now and rule["summary"]:
                self.pending = (due, self.pending[1], min(9999, self.pending[2] + 1))
            else:
                self.pending = (due, old or "", 1)
        if self.pending and self.pending[0] <= now:
            if not permitted(rule, now, zone) or self.last and now - self.last < rule["interval"]:
                if not rule["summary"]:
                    self.pending = None
                return
            _, origin, size = self.pending
            self.pending = None
            self.last = now
            return {
                "t": "alert",
                "id": new_id(),
                "rule": rule["id"],
                "target": item["id"],
                "name": item["name"],
                "old": origin,
                "new": new,
                "unit": item["unit"],
                "limit": rule["threshold"],
                "kind": kind,
                "preview": rule["preview"],
                "format": rule["format"],
                "count": size,
                "time": int(now),
            }


STOPPED = {
    "off",
    "false",
    "idle",
    "finished",
    "complete",
    "completed",
    "not_charging",
    "disconnected",
    "unplugged",
    "done",
    "stopped",
    "ready",
    "standby",
    "inactive",
    "cancelled",
}
PAUSED = {"paused", "pause", "suspended", "charging_paused"}
PLUG_ONLY = {"connected", "plugged", "plugged_in", "plugged in", "cable_connected", "attached"}
UNITS = {"level": {"%"}, "goal": {"%"}, "power": {"w", "kw"}, "remaining": {"h", "min", "s"}}


def valid_association(p, items, previous):
    """IDs and units must be meaningful even if a client sidesteps the selection UI."""
    trigger = items["target"]
    charge = p["kind"] == "charge"
    w.require(trigger["category"] not in {"plug", "connectivity"})
    w.require(len({item["id"] for item in items.values()}) == len(items))
    w.require(not any(item["sensitive"] for item in items.values()))
    if charge:
        w.require("level" in items or "power" in items)
        w.require(p["active"].lower() not in STOPPED | PAUSED | PLUG_ONLY)
    for role, item in items.items():
        if role != "target":
            w.require(item["unit"].lower().strip() in UNITS[role])
    for other in previous:
        if p["id"] == other["id"]:
            continue
        w.require(other["target"] != p["target"])
        if charge and other["kind"] == "charge":
            for metric in ("level", "power"):
                w.require(not p[metric] or p[metric] != other[metric])


def last_metric(sample, field):
    if not sample:
        return None
    if field in sample:
        return {"value": sample[field], "at": sample.get("observed", {}).get(field, sample["updated"])}
    return sample.get("retained", {}).get(field)


def retain_metrics(sample, previous):
    """Keep only labeled presentation data for this run, never a control or goal input."""
    if not previous or not previous.get("running"):
        return sample
    if not sample["running"]:
        # iOS freezes the final card. Keep only the last confirmed charge
        # level of this same run, with its own time and no effect on goal
        # detection. Never present an old rate or duration after the end.
        if (
            sample["kind"] == "charge"
            and "level" not in sample
            and (saved := last_metric(previous, "level"))
        ):
            sample["retained"] = {"level": saved}
        return sample
    retained = {}
    for field in UNITS:
        if field in sample:
            continue
        if field in {"power", "remaining"} and "paused" in {sample["phase"], previous["phase"]}:
            continue
        if saved := last_metric(previous, field):
            retained[field] = saved
    if retained:
        sample["retained"] = retained
    return sample


def source_binding(config):
    """Match the exact roles in this encrypted mapping, even after an edit with the same ID."""
    fields = ("id", "kind", "target", "level", "power", "remaining", "goal", "active")
    return w.enc(w.digest("\0".join(["fs-v1-source", *(config[k] for k in fields)]).encode()))


def project_progress(config, items, now=None, *, previous=None):
    """Use status as the freshness anchor. An unchanged target limit can be older."""
    trigger = items.get("target")
    if previous and previous.get("binding") != source_binding(config):
        previous = None
    if not trigger or trigger.get("sensitive") or trigger["category"] in {"plug", "connectivity"}:
        return None
    state = trigger["state"].lower().strip()
    if state in INVALID:
        return None
    if config["kind"] == "charge" and state in PLUG_ONLY:
        state = "ready"
    active = state == config["active"].lower().strip() if config["active"] else state in ACTIVE
    if state in PAUSED:
        phase = "paused"
    elif state in {"disconnected", "unplugged"}:
        phase = "unplugged"
    elif state in {"finished", "complete", "completed", "done"}:
        phase = "finished"
    elif state in STOPPED:
        phase = "stopped"
    elif active:
        phase = "running"
    else:
        return None
    anchor = trigger.get("reported", trigger["updated"])
    current = int((time.time() if now is None else now) * 1000)
    if anchor > current + 30000:
        return None
    result = {
        "t": "progress",
        "target": config["target"],
        "binding": source_binding(config),
        "name": config["name"] or trigger["name"],
        "kind": config["kind"],
        "running": phase in {"running", "paused"},
        "phase": phase,
        "updated": anchor,
        "anchor": anchor,
    }
    # last_changed marks the beginning of the current HA state. A later
    # report of the same state must not invalidate an independent meter.
    start = min(anchor, trigger.get("changed", anchor))
    for k in ROLES[1:]:
        item = items.get(k)
        if not item or item.get("sensitive"):
            continue
        if k in {"power", "remaining"} and phase != "running":
            continue
        stamp = item.get("reported", item["updated"])
        last = last_metric(previous, k)
        if (
            stamp < 0
            or stamp > current + 30000
            or (k != "goal" and stamp < start - 300000 and (not last or stamp < last["at"]))
        ):
            continue
        result["updated"] = max(result["updated"], stamp)
        # An explicit loss of one input must win over its older valid report,
        # even when another faster input has the newest overall timestamp.
        result.setdefault("observed", {})[k] = stamp
        if item["state"].lower().strip() in INVALID:
            continue
        value = num(item["state"])
        unit = item["unit"].lower().strip()
        if value is None or value < 0 or value >= 1e12 or unit not in UNITS[k]:
            continue
        if k in {"level", "goal"} and value > 100:
            continue
        if k == "power":
            value = value / 1000 if unit == "w" else value
        elif k == "remaining":
            value *= {"h": 60, "min": 1, "s": 1 / 60}[unit]
        result[k] = round(value, 3)
    if (
        config["kind"] == "charge"
        and phase in {"stopped", "finished"}
        and result.get("level", -1) >= result.get("goal", 101)
        and abs(result["observed"]["level"] - anchor) < 300000
        and current - result["observed"]["level"] < 300000
    ):
        result["phase"] = "goal"
    return retain_metrics(result, previous)


class Alerts:
    def __init__(self, peer):
        self.peer = peer
        self.record = peer.record
        self.wake = asyncio.Event()
        self.settings_lock = asyncio.Lock()
        self.watches = {}
        self.zones = {}
        # A local, opaque identifier prevents a repeated start after an HA restart.
        # The measurement itself is neither persisted here nor trusted after a reboot.
        self.active = {}
        self.run_ids = self.record.setdefault("runs", {})
        for key, uid in list(self.run_ids.items()):
            if key not in self.record["progress"]:
                self.run_ids.pop(key, None)
                continue
            try:
                w.dec(uid, 16)
                self.active[key] = (uid, {})
            except (ValueError, TypeError):
                self.run_ids.pop(key, None)
        self.last_live = {}
        # Latest local observation is independent of the last transmission.
        # RAM only, bounded by the 24 authorized processes of this device.
        self.published_live = {}
        self.unsent_start = {}
        self.unsent_end = {}
        self.pending_destinations = set()
        self.pending_edits = set()
        self.trim()
        self.last_save = 0
        self.last_test = 0

    def forget(self, key):
        previous = self.active.pop(key, None)
        uid = self.run_ids.pop(key, None)
        self.last_live.pop(key, None)
        self.published_live.pop(key, None)
        self.unsent_start.pop(key, None)
        self.unsent_end.pop(key, None)
        if previous or uid:
            self.record["destinations"].pop("update:" + (uid or previous[0]), None)

    def trim(self):
        for key in list(self.active):
            if key not in self.record["progress"]:
                self.forget(key)
        for key in list(self.watches):
            if key not in self.record["rules"]:
                self.watches.pop(key, None)
                self.zones.pop(key, None)
        for slot in list(self.record["destinations"]):
            if slot.startswith("update:") and slot[7:] not in self.run_ids.values():
                self.record["destinations"].pop(slot, None)

    def destination(self, obj):
        which = obj["kind"]
        w.require(which in CAPS)
        dest = self.record["destinations"]
        name = which if which != "update" else "update:" + w.enc(w.dec(obj["id"], 16))
        token = obj["token"]
        w.require(isinstance(token, str))
        if token:
            w.require(len(token) < 1800 and len(w.dec(token)) > 60)
            if which == "update":
                w.require(obj["id"] in self.run_ids.values())
            w.require(name in dest or len(dest) < 26)
            if dest.get(name) == token:
                return False
            dest[name] = token
            return True
        removed = dest.pop(name, None) is not None
        if which == "start" and obj.get("disableUpdates") is True:
            for slot in list(dest):
                if slot.startswith("update:"):
                    dest.pop(slot)
                    removed = True
        return removed

    def value(self, user, key):
        return self.peer.catalog.current(user, self.record, key)

    async def settings(self, user):
        # Serialize complete page sequences. A settings save may race a new snapshot.
        async with self.settings_lock:

            def readable(key):
                current = self.value(user, key)
                return current and not current["sensitive"]

            rules = [r for r in self.record["rules"].values() if readable(r["target"])]
            progress = [
                p
                for p in self.record["progress"].values()
                if all(not p[k] or readable(p[k]) for k in ROLES)
            ]
            for index in range(0, max(1, len(rules), len(progress)), 20):
                page = rules[index : index + 20]
                mappings = progress[index : index + 20]

                def allowed(entries=page):
                    if not self.peer.enabled or not self.peer.access_ready.is_set():
                        return False
                    return all(
                        self.record["rules"].get(r["id"]) is r and readable(r["target"]) for r in entries
                    ) and all(
                        self.record["progress"].get(p["id"]) is p
                        and all(not p[k] or readable(p[k]) for k in ROLES)
                        for p in progress
                    )

                await self.peer.link.send(
                    {
                        "t": "settings",
                        **(
                            {"enrollPresence": True}
                            if self.record.get("control") and not self.record.get("presence")
                            else {}
                        ),
                        "part": index // 20,
                        "rules": page,
                        "progress": mappings,
                        "runs": {
                            p["id"]: self.active[p["id"]][0]
                            for p in progress
                            if p["id"] in self.active and p["id"] not in self.unsent_end
                        },
                        "final": index + 20 >= max(len(rules), len(progress)),
                    },
                    permitted=allowed,
                )

            # A fresh phone snapshot may contain "unavailable". Synchronize
            # any retained, explicitly dated metrics only for the same run.
            for p in progress:
                key = p["id"]
                if key not in self.active or key in self.unsent_end:
                    continue
                uid, point = self.active[key]
                if not point.get("retained") and point.get("phase") != "missing":
                    continue
                await self.peer.link.send(
                    {**point, "id": uid, "config": key, "time": int(time.time())},
                    permitted=lambda ident=key, run=uid: (
                        allowed([]) and self.run_ids.get(ident) == run and ident not in self.unsent_end
                    ),
                )

    async def commit(self, field, key, value, *, reset_run=False):
        w.dec(key, 16)
        targets = set()
        if value is not None:
            targets = {value[k] for k in ROLES if value.get(k)}
        slot = (field, key)
        w.require(slot not in self.pending_edits)
        self.pending_edits.add(slot)
        try:
            await self.peer.owner.commit_setting(
                self.peer, field, key, value, targets=targets, reset_run=reset_run
            )
        finally:
            self.pending_edits.discard(slot)

    async def handle(self, user, obj):
        t = obj["t"]
        now = time.monotonic()
        response = {"t": "notice"}
        try:
            if t != "destination" and "receipt" in obj:
                w.dec(obj["receipt"], 16)
                response["id"] = obj["receipt"]
            if t == "destination":
                if obj.get("receipt"):
                    w.dec(obj["receipt"], 16)
                slot = obj["kind"] if obj["kind"] != "update" else "update:" + w.enc(w.dec(obj["id"], 16))
                changed = self.destination(obj)
                if changed:
                    self.pending_destinations.add(slot)
                    try:
                        await self.peer.owner.save()
                    except BaseException:
                        # Keep a failed removal effective in this process. Never use a failed addition.
                        if obj.get("token") and self.record["destinations"].get(slot) == obj["token"]:
                            self.record["destinations"].pop(slot, None)
                        raise
                    finally:
                        self.pending_destinations.discard(slot)
                # A relay registration alone does not mean HA persisted the capability.
                if obj.get("receipt"):
                    await self.peer.link.send(
                        {"t": "destinationStatus", "id": obj["receipt"], "status": "saved"}
                    )
                return
            else:
                w.require(now - self.last_save > 0.15)
                self.last_save = now
                if t == "saveRule":
                    rule = rule_from(obj["rule"])
                    target = self.value(user, rule["target"])
                    w.require(target and not target["sensitive"])
                    rule_id = rule["id"]
                    w.require(rule_id in self.record["rules"] or len(self.record["rules"]) < 256)
                    zone = await asyncio.to_thread(ZoneInfo, rule["zone"])
                    target = self.value(user, rule["target"])
                    w.require(self.peer.access_ready.is_set() and target and not target["sensitive"])
                    await self.commit("rules", rule_id, rule)
                    self.zones[rule_id] = zone
                    self.watches.pop(rule_id, None)
                elif t == "testRule":
                    w.require(now - self.last_test > 15)
                    self.last_test = now
                    r = self.record["rules"][obj["id"]]
                    item = self.value(user, r["target"])
                    w.require(item and not item["sensitive"])
                    ok = await self.notify(
                        {
                            "t": "alert",
                            "id": new_id(),
                            "target": item["id"],
                            "rule": r["id"],
                            "kind": "test",
                            "name": item["name"],
                            "new": item["state"],
                            "old": "",
                            "unit": item["unit"],
                            "preview": r["preview"],
                            "time": int(time.time()),
                        },
                        r["sound"],
                    )
                    await self.peer.link.send(
                        {**response, "status": "accepted" if ok else "pushUnavailable"}
                    )
                    return
                elif t == "deleteRule":
                    await self.commit("rules", obj["id"], None)
                    self.watches.pop(obj["id"], None)
                    self.zones.pop(obj["id"], None)
                elif t == "saveProgress":
                    raw = obj["progress"]
                    w.require(raw["kind"] in {"charge", "timer", "wash", "generic"})
                    p = {k: label(raw.get(k, ""), 96) for k in ("id", "kind", "name", "active", *ROLES)}
                    w.dec(p["id"], 16)
                    w.require(p["target"] and type(raw["auto"]) is bool)
                    p["auto"] = raw["auto"]
                    mapped = {}
                    for role in ROLES:
                        if p[role]:
                            item = self.value(user, p[role])
                            w.require(item and not item["sensitive"])
                            mapped[role] = item
                            if role == "target":
                                w.require(
                                    item["kind"]
                                    in {
                                        "sensor",
                                        "binary_sensor",
                                        "timer",
                                        "vacuum",
                                        "input_boolean",
                                        "input_select",
                                    }
                                    and item["category"] not in {"plug", "connectivity"}
                                )
                    valid_association(p, mapped, self.record["progress"].values())
                    w.require(p["id"] in self.record["progress"] or len(self.record["progress"]) < 24)
                    # Reject a second charging process for the same registered vehicle.
                    if p["kind"] == "charge" and (device := mapped["target"]["deviceKey"]):
                        for other in self.record["progress"].values():
                            if p["id"] != other["id"] and other["kind"] == "charge":
                                previous = self.value(user, other["target"])
                                w.require(not previous or previous["deviceKey"] != device)
                    previous = self.record["progress"].get(p["id"])
                    reset_run = bool(
                        previous and any(previous[k] != p[k] for k in ("kind", "active", *ROLES))
                    )
                    await self.commit("progress", p["id"], p, reset_run=reset_run)
                elif t == "deleteProgress":
                    await self.commit("progress", obj["id"], None, reset_run=True)
                else:
                    raise ValueError
            w.require(self.peer.enabled)
        except (ValueError, KeyError, TypeError, OSError):
            if t == "destination" and isinstance(obj.get("receipt"), str) and len(obj["receipt"]) <= 24:
                await self.peer.link.send(
                    {"t": "destinationStatus", "id": obj["receipt"], "status": "denied"}
                )
                return
            await self.peer.link.send({**response, "status": "denied"})
            return
        self.wake.set()
        if t != "destination":
            await self.settings(user)
            await self.peer.link.send({**response, "status": "saved"})

    async def push(self, slot, event, mode, sound=False, *, permitted=None):
        cap = self.record["destinations"].get(slot)
        link = self.peer.link
        if (
            slot in self.pending_destinations
            or not cap
            or not link
            or not link.connected.is_set()
            or not self.peer.enabled
        ):
            return False
        key = link.key
        header = (
            b"FS1E"
            + w.digest(public(key) + link.phone)
            + int(time.time()).to_bytes(8, "big")
            + secrets.token_bytes(16)
            + bytes([{"alert": 1, "start": 2, "update": 3, "end": 4}[mode] | (128 if sound else 0)])
            + w.dec(event["id"], 16)
        )
        body = seal(key, w.dec(self.record["push"], 32), header, event)
        if len(body) > 2400:
            return False
        try:
            response = await link.aux(
                {"token": cap, "data": w.enc(body)},
                permitted=lambda: (
                    self.peer.enabled
                    and self.peer.access_ready.is_set()
                    and self.peer.link is link
                    and self.record["destinations"].get(slot) == cap
                    and slot not in self.pending_destinations
                    and (permitted is None or permitted())
                ),
            )
        except (Exception, asyncio.CancelledError):
            if asyncio.current_task().cancelling():
                raise
            return False
        if (
            isinstance(response, dict)
            and response.get("error") == "expired"
            and self.record["destinations"].get(slot) == cap
        ):
            self.record["destinations"].pop(slot, None)
            await self.peer.owner.save()
        return isinstance(response, dict) and response.get("ok") is True

    async def notify(self, event, sound):
        # Capture the triggering rule before the first suspension. A new
        # configuration with the same ID must not reauthorize a queued event.
        rule_at_trigger = self.record["rules"].get(event["rule"])
        user = await self.peer.catalog.get_user(self.record)

        def allowed():
            rule = self.record["rules"].get(event["rule"])
            current = self.value(user, event["target"])
            if (
                not current
                or current["sensitive"]
                or not self.peer.access_ready.is_set()
                or ("rules", event["rule"]) in self.pending_edits
                or rule is not rule_at_trigger
            ):
                return False
            return (
                self.peer.enabled
                and rule is not None
                and rule["target"] == event["target"]
                and event["target"] in self.record["grants"]
                and (rule["enabled"] or event["kind"] == "test")
                and (not event.get("preview") or rule["preview"])
            )

        if not allowed():
            return False
        if self.peer.link and self.peer.link.ready.is_set():
            await self.peer.link.send(event, permitted=allowed)
        user = await self.peer.catalog.get_user(self.record)
        current = self.value(user, event["target"])
        if not allowed() or not current or current["sensitive"]:
            return False
        return await self.push("alert", event, "alert", sound, permitted=allowed)

    async def update_live(self, user, p, now):
        items = {k: self.value(user, p[k]) for k in ROLES if p[k]}
        key = p["id"]
        if ("progress", key) in self.pending_edits or self.record["progress"].get(key) is not p:
            return
        prev = self.active.get(key)
        if not all(items.values()) or any(item["sensitive"] for item in items.values()):
            if prev:
                self.forget(key)
                await self.peer.owner.save()
            return
        if key in self.unsent_end:
            # Never mistake a new cycle for a continuation of an already
            # stopped run, even if the relay disappeared at exactly that time.
            latest = project_progress(p, items, now=now)
            if now >= self.unsent_end[key]:
                self.forget(key)
                await self.peer.owner.save()
                if latest and latest["running"] and self.peer.enabled:
                    # Re-read all grants and sensors after the asynchronous write.
                    await self.update_live(user, p, now)
                return
        waiting_end = key in self.unsent_end
        if waiting_end:
            sample = prev[1]
        else:
            sample = project_progress(p, items, now=now, previous=prev[1] if prev else None)
        if not sample:
            if not prev or not prev[1]:
                return
            sample = {
                k: v for k, v in prev[1].items() if k not in UNITS and k not in {"observed", "retained"}
            }
            sample["phase"] = "missing"
            retain_metrics(sample, prev[1])
        if not prev and (not sample["running"] or sample["phase"] != "running"):
            return
        fresh = not prev
        # A newly joined phone can be doing a widget fetch or token handoff.
        # Wait only for this socket's encrypted hint on a possible auto-start.
        link = self.peer.link
        presentation = getattr(link, "presentation_known", None)
        if (
            fresh
            and p["auto"]
            and "start" in self.record["destinations"]
            and presentation
            and not presentation.is_set()
            and link.ready.is_set()
        ):
            try:
                async with asyncio.timeout(0.6):
                    await presentation.wait()
            except TimeoutError:
                pass  # Older interactive clients did not send a hint.
            if (
                not self.peer.enabled
                or not self.peer.access_ready.is_set()
                or ("progress", key) in self.pending_edits
                or self.record["progress"].get(key) is not p
                or key in self.active
            ):
                return
            items = {k: self.value(user, p[k]) for k in ROLES if p[k]}
            if not all(items.values()) or any(item["sensitive"] for item in items.values()):
                return
            sample = project_progress(p, items, now=now)
            if not sample or not sample["running"] or sample["phase"] != "running":
                return
        uid = new_id() if fresh else prev[0]
        if sample["running"]:
            self.active[key] = (uid, sample)
            if fresh:
                self.run_ids[key] = uid
                try:
                    await self.peer.owner.save()
                except Exception:
                    self.forget(key)
                    raise
                if self.run_ids.get(key) != uid or self.record["progress"].get(key) is not p:
                    return
        published = self.published_live.get(key)
        if published == sample and key not in self.unsent_start:
            return
        if (
            published
            and sample["running"]
            and published.get("phase") == sample["phase"]
            and 0 <= now - self.last_live.get(key, 0) < 15
        ):
            return
        event = {**sample, "id": uid, "config": key, "time": int(now)}

        def allowed():
            if (
                not self.peer.enabled
                or not self.peer.access_ready.is_set()
                or ("progress", key) in self.pending_edits
                or self.record["progress"].get(key) is not p
            ):
                return False
            if self.run_ids.get(key) != uid:
                return False
            for role in ROLES:
                if p[role]:
                    item = self.value(user, p[role])
                    if not item or item["sensitive"]:
                        return False
            return True

        if not allowed():
            return
        link = self.peer.link
        connected = link and link.ready.is_set()
        tunnel = link and getattr(link, "connected", None)
        offline = not link or (tunnel is not None and not tunnel.is_set())
        live_slot = "update:" + uid
        if offline:
            # No bytes could have left HA. Defer only unsent state and only
            # for the same authorized run. A start already handed off to APNs
            # is never repeated, even if its acknowledgement was lost.
            if fresh and p["auto"] and "start" in self.record["destinations"]:
                self.unsent_start[key] = min(now + 120, sample["anchor"] / 1000 + 300)
            if not sample["running"]:
                self.unsent_start.pop(key, None)
                if live_slot in self.record["destinations"]:
                    self.unsent_end.setdefault(key, now + 90)
                    self.active[key] = (uid, sample)
                else:
                    self.forget(key)
                    await self.peer.owner.save()
            return

        deferred = self.unsent_start.pop(key, 0) > now
        start = (fresh or deferred) and p["auto"] and sample["phase"] == "running"
        try:
            remote = not connected or getattr(link, "background_only", False)
            # Present via the normal encrypted ActivityKit path when the
            # phone cannot start an activity locally. Push before sending
            # the optional copy to a short-lived background snapshot.
            if start and remote and now - sample["anchor"] / 1000 < 300:
                await self.push("start", event, "start", permitted=allowed)
            if connected and self.peer.link is link and link.ready.is_set() and allowed():
                await link.send(event, permitted=allowed)
            if not allowed():
                return
            if not start and not fresh and (remote or not sample["running"]):
                await self.push(
                    live_slot, event, "update" if sample["running"] else "end", permitted=allowed
                )
            if sample["running"] and allowed():
                self.published_live[key] = sample
                self.last_live[key] = now
        finally:
            if not sample["running"] and self.run_ids.get(key) == uid:
                self.forget(key)
                await self.peer.owner.save()
        # If a new cycle began in the meantime, close the previous activity
        # first. The new start must get a different ID and update channel.
        if waiting_end and self.peer.enabled and key not in self.active:
            await self.update_live(user, p, now)

    async def run(self):
        while self.peer.enabled:
            try:
                self.wake.clear()
                await self.peer.access_ready.wait()
                record = self.record
                if record["rules"] or record["progress"]:
                    user = await self.peer.catalog.get_user(record)
                    for key, r in list(record["rules"].items()):
                        item = (
                            self.peer.catalog.current(user, record, r["target"], include_report=True)
                            if r["kind"] == "stale"
                            else self.value(user, r["target"])
                        )
                        if not item or item["sensitive"]:
                            self.watches.pop(key, None)
                            continue
                        if key not in self.zones:
                            zone = await asyncio.to_thread(ZoneInfo, r["zone"])
                            if record["rules"].get(key) is not r:
                                continue
                            self.zones[key] = zone
                        if record["rules"].get(key) is not r or ("rules", key) in self.pending_edits:
                            continue
                        event = self.watches.setdefault(key, Watch()).step(
                            r, item, time.time(), self.zones[key]
                        )
                        if event and self.peer.enabled and key in record["rules"]:
                            await self.notify(event, r["sound"])
                    for p in list(record["progress"].values()):
                        if self.peer.enabled and record["progress"].get(p["id"]) is p:
                            await self.update_live(user, p, time.time())
                async with asyncio.timeout(5 if record["rules"] or record["progress"] else 60):
                    await self.wake.wait()
                    await asyncio.sleep(0.15)
            except TimeoutError:
                continue
            except Exception:  # noqa: BLE001 - isolate unavailable third-party integrations and keep readings private
                self.peer.error = "rules"
                await asyncio.sleep(3)
