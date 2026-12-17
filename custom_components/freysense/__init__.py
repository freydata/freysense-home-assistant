"""FreySense. One-way outbound connections and local, revocable grants."""

from __future__ import annotations

from pathlib import Path

import segno
import voluptuous as vol
from homeassistant.components import frontend, panel_custom, websocket_api
from homeassistant.components.http import StaticPathConfig
from homeassistant.const import EVENT_HOMEASSISTANT_STOP, EVENT_STATE_CHANGED, MAJOR_VERSION, MINOR_VERSION
from homeassistant.core import callback
from homeassistant.exceptions import ConfigEntryError
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.start import async_at_started
from homeassistant.helpers.storage import Store

from . import wire as w
from .catalog import Catalog, valid_user
from .manager import Manager

DOMAIN = "freysense"
PANEL = "/freysense-resources/panel-5.js"
STORE = "freysense.devices"
SUPPORTS_MARKETPLACE = (MAJOR_VERSION, MINOR_VERSION) >= (2026, 11)


async def async_setup(hass, config):
    await hass.http.async_register_static_paths(
        [StaticPathConfig(PANEL, str(Path(__file__).with_name("panel.js")), False)]
    )
    websocket_api.async_register_command(hass, admin)
    return True


async def async_setup_entry(hass, entry):
    if not SUPPORTS_MARKETPLACE:
        raise ConfigEntryError(
            "FreySense requires Home Assistant 2026.11 or later. Update to the latest stable release."
        )
    manager = Manager(
        async_get_clientsession(hass),
        Catalog(hass),
        Store(hass, 1, STORE, private=True, atomic_writes=True),
        entry.options.get("name", entry.data["name"]),
    )
    entry.runtime_data = manager
    await manager.load()

    @callback
    def ready(_):
        manager.start_ready()

    @callback
    def changed(event):
        eid = event.data.get("entity_id")
        if event.data.get("new_state") is None:
            manager.catalog.invalidate(eid)
        manager.changed(eid)

    @callback
    def reload_access(event):
        if event.event_type == "entity_registry_updated" and event.data.get("old_entity_id"):
            hass.async_create_task(manager.renamed(event.data["old_entity_id"], event.data["entity_id"]))
        manager.changed(None)

    async def stop(_):
        await manager.stop()

    try:
        await panel_custom.async_register_panel(
            hass,
            frontend_url_path=DOMAIN,
            webcomponent_name="freysense-panel",
            sidebar_title="FreySense",
            sidebar_icon="mdi:home-heart",
            module_url=PANEL,
            require_admin=True,
        )
        entry.async_on_unload(async_at_started(hass, ready))
        entry.async_on_unload(hass.bus.async_listen(EVENT_STATE_CHANGED, changed))
        for event in (
            "user_updated",
            "user_removed",
            "entity_registry_updated",
            "device_registry_updated",
            "area_registry_updated",
            "label_registry_updated",
            "floor_registry_updated",
        ):
            entry.async_on_unload(hass.bus.async_listen(event, reload_access))
        entry.async_on_unload(hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STOP, stop))
    except BaseException:
        await manager.stop()
        raise
    return True


async def async_unload_entry(hass, entry):
    await entry.runtime_data.stop()
    frontend.async_remove_panel(hass, DOMAIN, warn_if_unknown=False)
    return True


async def async_remove_entry(hass, entry):
    await Store(hass, 1, STORE, private=True).async_remove()


async def async_migrate_entry(hass, entry):
    # The first schema has no predecessor. Never silently reinterpret newer grants.
    return entry.version == 1


def qr(text):
    return segno.make(text, error="m", micro=False).svg_data_uri(
        scale=5, border=4, light="white", dark="#04292e"
    )


@websocket_api.websocket_command(
    {
        vol.Required("type"): "freysense/admin",
        vol.Required("op"): vol.In(
            ["overview", "choices", "invite", "poll", "approve", "cancel", "modify", "revoke"]
        ),
        vol.Optional("device"): vol.All(str, vol.Length(max=40)),
        vol.Optional("user"): vol.All(str, vol.Length(max=80)),
        vol.Optional("title"): vol.All(str, vol.Length(max=60)),
        vol.Optional("compare"): vol.All(str, vol.Length(min=6, max=6)),
        vol.Optional("offset"): vol.Coerce(int),
        vol.Optional("read_only"): bool,
        vol.Optional("baseline"): vol.All(str, vol.Length(max=44)),
        vol.Optional("choices"): [
            {
                vol.Required("entity"): str,
                vol.Required("key"): str,
                vol.Required("actions"): [str],
                vol.Required("sensitive"): bool,
                vol.Optional("simple"): bool,
            }
        ],
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def admin(hass, connection, msg):
    try:
        entries = hass.config_entries.async_entries(DOMAIN)
        w.require(len(entries) == 1)
        manager = entries[0].runtime_data
        w.require(manager and not manager.closed and connection.user.is_active and connection.user.is_admin)
        result = await handle(manager, hass, connection.user, msg)
        connection.send_result(msg["id"], result)
    except OSError:
        connection.send_error(
            msg["id"],
            "storage_unavailable",
            "Check local storage, then review and retry the change before restarting.",
        )
    except (ValueError, TypeError, KeyError, AttributeError):
        connection.send_error(msg["id"], "invalid_request", "Check access, connection and expiration.")


async def handle(manager, hass, actor, msg):
    operation = msg["op"]
    uid = msg.get("device", "")
    if operation == "overview":
        return {
            "users": [
                {"id": u.id, "name": u.name} for u in await hass.auth.async_get_users() if valid_user(u)
            ],
            "devices": manager.overview(),
            "restore_notice": manager.restore_notice,
            "backing_up": manager.backing_up,
            "home": manager.home_name,
        }
    if operation == "choices":
        peer = manager.devices.get(uid) if uid else None
        user = await hass.auth.async_get_user(peer.record["user"] if peer else msg["user"])
        w.require(valid_user(user))
        offset = msg.get("offset", 0)
        w.require(offset >= 0)
        options, cursor, more, baseline = await manager.catalog.choices(user, offset, msg.get("baseline"))
        w.require(actor.is_active and actor.is_admin and valid_user(user))
        for item in options:
            if peer:
                grant = peer.record["grants"].get(item["id"])
                if (
                    grant
                    and grant["entity"] == item["entity"]
                    and (not item["sensitive"] or grant.get("sensitive"))
                ):
                    item["selected"] = True
                    item["simple"] = bool(grant.get("simple"))
                    item["allowed"] = [a for a in grant["actions"] if a in item["actions"]]
        return {"items": options, "more": more, "cursor": cursor, "baseline": baseline}
    if operation == "invite":
        user = await hass.auth.async_get_user(msg["user"])
        result = await manager.invite(
            actor.id, user, msg["choices"], msg["title"], msg.get("read_only", False)
        )
        result["qr"] = await hass.async_add_executor_job(qr, result["code"])
        return result
    if operation == "poll":
        return manager.status(actor.id, uid)
    if operation in ("approve", "cancel"):
        delivered = await manager.decide(actor.id, uid, operation == "approve", msg.get("compare"))
        if operation == "approve":
            return {"ok": True, "delivered": delivered}
    elif operation == "modify":
        await manager.modify(uid, msg["choices"], msg.get("read_only"))
    elif operation == "revoke":
        await manager.revoke(uid)
    return {"ok": True}
