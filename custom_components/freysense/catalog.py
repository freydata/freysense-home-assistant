"""Translate a live HA state and its registries into a bounded user projection."""

from __future__ import annotations

import asyncio
import time
from datetime import timedelta

from homeassistant.auth.permissions.const import POLICY_CONTROL, POLICY_READ
from homeassistant.core import Context
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import floor_registry as fr
from homeassistant.helpers import label_registry as lr
from homeassistant.util import dt as dt_util

from . import wire as w
from .crypto import new_id
from .permissions import (
    ACCESS,
    NO_EXPORT,
    PROTECTED,
    SAFE_MODES,
    allowed,
    charge_role,
    confirmed,
    effective_actions,
    is_sound_button,
    label,
    mate_key,
    normalized,
    number,
    private_value,
    protected_actor,
    requires_confirmation,
    service,
    string_set,
    vehicle_feature,
    vehicle_titles,
)


def authorised(user, eid, op=POLICY_READ):
    return bool(
        user
        and user.is_active
        and not user.system_generated
        and not user.local_only
        and user.permissions.check_entity(eid, op)
    )


def valid_user(user):
    return bool(user and user.is_active and not user.system_generated and not user.local_only)


class Catalog:
    def __init__(self, hass):
        self.hass = hass
        self.entities = er.async_get(hass)
        self.devices = dr.async_get(hass)
        self.areas = ar.async_get(hass)
        self.labels = lr.async_get(hass)
        self.floors = fr.async_get(hass)
        self.temporary = {}

    def invalidate(self, eid):
        self.temporary.pop(eid, None)

    def uid(self, eid, reg):
        if not reg:
            if eid not in self.temporary:
                self.temporary[eid] = new_id()
            return self.temporary[eid]
        parts = (reg.id, reg.platform, reg.unique_id, reg.device_id or "", reg.config_entry_id or "")
        return w.enc(w.digest("\0".join(parts).encode())[:18])

    def project(self, user, eid, grant=None):
        state = self.hass.states.get(eid)
        domain = eid.partition(".")[0]
        if not state or domain in NO_EXPORT or not authorised(user, eid):
            return None
        reg = self.entities.async_get(eid)
        if reg and reg.disabled_by:
            return None
        key = self.uid(eid, reg)
        if grant is not None and (grant.get("key") != key or grant.get("entity") != eid):
            return None
        attrs = state.attributes
        device = self.devices.async_get(reg.device_id) if reg and reg.device_id else None
        names = normalized(
            eid, state.name, getattr(reg, "original_name", None), getattr(reg, "translation_key", None)
        )
        if private_value(names, state.state):
            return None
        device_names = normalized(
            names,
            getattr(reg, "platform", None),
            getattr(reg, "unique_id", None),
            getattr(device, "name", None),
            getattr(device, "manufacturer", None),
            getattr(device, "model", None),
        )
        area_id = (reg and reg.area_id) or (device and device.area_id)
        area = self.areas.async_get_area(area_id) if area_id else None
        floor = self.floors.async_get_floor(area.floor_id) if area and area.floor_id else None
        tags = (
            set(reg.labels if reg else [])
            | set(device.labels if device else [])
            | set(area.labels if area else [])
        )
        labels = sorted(label(item.name, 60) for x in tags if (item := self.labels.async_get_label(x)))[:16]
        group = bool(reg and reg.platform == "group")
        category = label(attrs.get("device_class"), 60)
        mate = mate_key(reg, device)
        role = charge_role(domain, reg, mate)
        feature = vehicle_feature(domain, reg, mate)
        device_name = label(device.name_by_user or device.name) if device else ""
        name = label(state.name)
        if device and (reg.platform == "leapmotor" or mate):
            device_name, name = vehicle_titles(device, state.name, mate)
        supported = allowed(domain, attrs, group, reg=reg, mate=mate) if reg else []
        known_vehicle = bool(supported and (reg.platform == "leapmotor" or mate))
        sound = domain == "button" and is_sound_button(reg) and not category
        sensitive = not any(requires_confirmation(a) for a in supported) and (
            (domain in PROTECTED and not sound)
            or protected_actor(domain, device_names)
            or category in ACCESS
            or (domain == "cover" and category not in ("blind", "curtain", "shade", "shutter", "awning"))
        )
        text = label(state.state, 128)
        if (not text and state.state) or (
            domain == "sensor"
            and (len(state.state) > 128 or attrs.get("device_class") in ("enum_private", "location"))
        ):
            return None
        permissions = supported if reg and not sensitive and authorised(user, eid, POLICY_CONTROL) else []
        if grant is not None:
            if sensitive and not grant.get("sensitive"):
                return None
            # A renamed or reclassified private item stays private until a
            # local administrator explicitly reviews the updated permissions.
            sensitive = bool(sensitive or grant.get("sensitive"))
            permissions = [v for v in permissions if v in grant["actions"] and not sensitive]
            permissions = effective_actions(domain, text, permissions)
        values = {
            k: float(attrs[k])
            for k in (
                "temperature",
                "current_temperature",
                "min_temp",
                "max_temp",
                "target_temp_step",
                "brightness",
                "percentage",
                "percentage_step",
                "current_position",
                "volume_level",
                "humidity",
                "current_humidity",
                "battery_level",
            )
            if number(attrs.get(k))
        }
        if domain == "number" and known_vehicle:
            values.update({k: float(attrs[k]) for k in ("min", "max", "step")})
        modes = (
            sorted(SAFE_MODES.intersection(string_set(attrs.get("hvac_modes"))))
            if domain == "climate"
            else []
        )
        # No raw attributes, locations, media URLs, events, PINs, templates or credentials.
        return {
            "id": key,
            "name": name or domain,
            "room": label(area.name) if area else "",
            "device": device_name,
            **({"vehicleFeature": feature} if feature and not sensitive else {}),
            "deviceKey": w.enc(w.digest(device.id.encode())[:16]) if device else "",
            **({"chargeRole": role} if role and not sensitive else {}),
            "floor": label(floor.name) if floor else "",
            "labels": labels,
            "kind": domain,
            "category": category,
            "unit": label(
                attrs.get("unit_of_measurement")
                or (attrs.get("temperature_unit") if domain == "weather" else "")
                or (self.hass.config.units.temperature_unit if domain == "climate" else ""),
                24,
            ),
            "state": text,
            "updated": int(state.last_updated.timestamp() * 1000),
            # A command also expires when an entity is renamed or the admin
            # revises a grant, even if the device state did not change.
            "revision": w.enc(
                w.digest(
                    "\0".join(
                        (
                            key,
                            eid,
                            state.last_updated.isoformat(),
                            state.state,
                            grant.get("epoch", "") if grant else "",
                        )
                    ).encode()
                )[:16]
            ),
            "values": values,
            "modes": modes,
            "actions": permissions,
            "sensitive": sensitive,
            "temporary": reg is None,
        }

    async def choices(self, user, offset=0, baseline=None):
        options = []
        groups = {}
        states = sorted(self.hass.states.async_all(), key=lambda entry: entry.entity_id)
        digest = w.enc(w.digest("\0".join(entry.entity_id for entry in states).encode()))
        w.require(baseline is None or digest == baseline)
        w.require(offset <= len(states))
        for index, state in enumerate(states):
            if index and index % 500 == 0:
                await asyncio.sleep(0)
            if state.domain == "group" or "entity_id" in state.attributes:
                members = state.attributes.get("entity_id")
                if isinstance(members, (list, tuple)) and authorised(user, state.entity_id):
                    for member in members:
                        if isinstance(member, str):
                            groups.setdefault(member, []).append(label(state.name))
        cursor = offset
        while cursor < len(states) and len(options) < 400:
            if cursor > offset and (cursor - offset) % 50 == 0:
                await asyncio.sleep(0)
            eid = states[cursor].entity_id
            cursor += 1
            item = self.project(user, eid)
            if item:
                options.append(
                    {
                        k: item[k]
                        for k in (
                            "id",
                            "name",
                            "room",
                            "floor",
                            "device",
                            "deviceKey",
                            "labels",
                            "kind",
                            "category",
                            "actions",
                            "sensitive",
                            "temporary",
                        )
                    }
                    | {
                        "entity": eid,
                        **({"vehicleFeature": item["vehicleFeature"]} if "vehicleFeature" in item else {}),
                        "groups": groups.get(eid, [])[:32],
                        "diagnostic": getattr(self.entities.async_get(eid), "entity_category", None)
                        == "diagnostic",
                    }
                )
        return options, cursor, cursor < len(states), digest

    @staticmethod
    def _scope(reg):
        # Local to this HA instance. Identically named cars or replacement
        # integrations never inherit the other device's preset.
        if not reg or not reg.device_id or not reg.config_entry_id:
            return None
        return (reg.device_id, reg.config_entry_id, reg.platform)

    async def additions(self, user, record):
        """Fill in newly registered fields only for an explicitly selected preset."""
        scopes = set()
        grants = record["grants"]
        for key, grant in grants.items():
            if not grant.get("simple"):
                continue
            reg = self.entities.async_get(grant["entity"])
            scope = self._scope(reg)
            if scope and self.uid(grant["entity"], reg) == key and list(scope) == grant["simple"]:
                scopes.add(scope)
        choices = []
        for scope in scopes:
            for reg in er.async_entries_for_device(self.entities, scope[0], include_disabled_entities=False):
                eid = reg.entity_id
                if self._scope(reg) != scope or self.uid(eid, reg) in grants:
                    continue
                item = self.project(user, eid)
                if item and item.get("vehicleFeature") and not item["sensitive"]:
                    choices.append({
                        "entity": eid, "key": item["id"], "simple": True,
                        "actions": [] if record.get("read_only") else item["actions"],
                    })
        return await self.validate(user, choices) if choices else {}

    async def validate(self, user, requested):
        w.require(isinstance(requested, list) and requested)
        result = {}
        for index, choice in enumerate(requested):
            if index and index % 50 == 0:
                await asyncio.sleep(0)
            eid = choice["entity"]
            item = self.project(user, eid)
            w.require(item and choice["key"] == item["id"] and item["id"] not in result)
            w.require(not item["sensitive"] or choice.get("sensitive") is True)
            scope = self._scope(self.entities.async_get(eid)) if choice.get("simple") else None
            if choice.get("simple"):
                w.require(scope and item.get("vehicleFeature") and not item["sensitive"])
            actions = choice["actions"]
            w.require(isinstance(actions, list) and all(a in item["actions"] for a in actions))
            result[item["id"]] = {
                "key": item["id"],
                "entity": eid,
                "epoch": new_id(),
                "actions": sorted(set(actions)),
                **({"simple": list(scope)} if scope else {}),
                "sensitive": item["sensitive"],
                "since": int(time.time()),
            }
        return result

    async def get_user(self, record):
        return await self.hass.auth.async_get_user(record["user"])

    def readable(self, user, record, key, *, allow_sensitive=True):
        """Check consent and current HA permissions immediately before handing data to a socket."""
        grant = record["grants"].get(key)
        if record.get("disabled") or not grant or (not allow_sensitive and grant.get("sensitive")):
            return False
        # Capabilities and classification can change without a new registry
        # identity. A waiting socket must use the current export policy too.
        item = self.project(user, grant["entity"], grant)
        return bool(item and item["id"] == key and (allow_sensitive or not item["sensitive"]))

    def current(self, user, record, key, *, include_report=False):
        if record.get("disabled"):
            return None
        grant = record["grants"].get(key)
        item = self.project(user, grant["entity"], grant) if grant else None
        if item:
            # A pre-upgrade client cannot sign a device-confirmed action.
            if record.get("read_only"):
                item["actions"] = []
            elif not record.get("presence"):
                item["actions"] = [a for a in item["actions"] if not requires_confirmation(a)]
            # Never the control revision. Binds unavailable-value history to one read grant.
            item["accessTag"] = grant.get("read_epoch", grant["epoch"])
        # Ordinary events already contain the current report time. A silent
        # re-report is compacted separately in the publishing loop.
        if item and (
            include_report
            or any(
                key in (p["target"], p["level"], p["power"], p["remaining"])
                for p in record.get("progress", {}).values()
            )
        ):
            state = self.hass.states.get(grant["entity"])
            item["reported"] = int(state.last_reported.timestamp() * 1000)
            item["changed"] = int(state.last_changed.timestamp() * 1000)
        return item

    async def act(self, record, cmd, *, pending=None):
        user = await self.get_user(record)
        w.require(not record.get("read_only"))
        item = self.current(user, record, cmd["target"])
        w.require(item and item["revision"] == cmd["revision"] and cmd["action"] in item["actions"])
        # A button's state is its last press time. Unknown is normal before the first press.
        first_press = item["kind"] in {"button", "input_button"} and item["state"] == "unknown"
        w.require(
            (first_press or item["state"] not in ("", "unavailable", "unknown"))
            and int(time.time()) < cmd["until"]
        )
        eid = record["grants"][item["id"]]["entity"]
        state = self.hass.states.get(eid)
        action, value = cmd["action"], cmd.get("value")
        reg = self.entities.async_get(eid)
        device = self.devices.async_get(reg.device_id) if reg and reg.device_id else None
        name, params = service(
            item["kind"], action, state.attributes, value, reg=reg, mate=mate_key(reg, device)
        )
        w.require(self.hass.services.has_service(item["kind"], name))
        # Expiry applies to starting the single call, never to its follow-up read.
        grant = record["grants"][item["id"]]
        epoch = grant["epoch"]
        momentary = item["kind"] in {"button", "input_button"}
        result = "accepted"
        try:
            async with asyncio.timeout(55):
                await self.hass.services.async_call(
                    item["kind"], name, {"entity_id": eid, **params},
                    blocking=True, context=Context(user_id=user.id),
                )
        except Exception:  # noqa: BLE001 - a service may raise after applying the command
            result = "unknown"
        # Observe HA only. A coordinator may update after async_call returns.
        # Neither the action nor a vendor-specific refresh is ever sent twice.
        deadline = time.monotonic() + 30
        notified = False
        while True:
            user = await self.get_user(record)
            if (record["grants"].get(item["id"]) is not grant or grant["epoch"] != epoch
                    or not self.current(user, record, item["id"])):
                return "unknown"
            now = self.hass.states.get(eid)
            if not momentary and now.last_updated > state.last_updated and confirmed(
                action, value, now.state, now.attributes, domain=item["kind"]
            ):
                return "confirmed"
            if momentary or not pending or time.monotonic() >= deadline:
                return result
            if not notified:
                await pending(result)
                notified = True
            await asyncio.sleep(0.5)

    async def history(self, record, key, hours):
        from homeassistant.components import recorder
        from homeassistant.components.recorder.history import state_changes_during_period

        w.require(type(hours) is int and hours in (1, 6, 24, 168))
        user = await self.get_user(record)
        item = self.current(user, record, key)
        w.require(item and not item["sensitive"] and not item["temporary"])
        if "recorder" not in self.hass.config.components:
            return None
        grant = record["grants"][key]
        entity = grant["entity"]
        end = dt_util.utcnow()
        start = max(end - timedelta(hours=hours), dt_util.utc_from_timestamp(grant["since"]))
        if start >= end:
            return []
        rows = await recorder.get_instance(self.hass).async_add_executor_job(
            lambda: state_changes_during_period(
                self.hass,
                start,
                end,
                entity,
                no_attributes=True,
                descending=True,
                limit=240,
                include_start_time_state=False,
            )
        )
        current = self.current(await self.get_user(record), record, key)
        w.require(
            current
            and not current["sensitive"]
            and not current["temporary"]
            and record["grants"][key] is grant
            and grant["entity"] == entity
        )
        points = []
        for row in rows.get(entity, []):
            try:
                value = float(row.state)
            except (TypeError, ValueError):
                continue
            if number(value) and start <= row.last_updated <= end:
                points.append([int(row.last_updated.timestamp() * 1000), value])
        return sorted(points)[-240:]
