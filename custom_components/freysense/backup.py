"""Exclude active pairings from backups made through the HA backup platform.

A restore must not silently authorize a previously revoked phone. Backups made
by copying the host or its filesystem outside these hooks need separate care.
"""

from __future__ import annotations

from . import DOMAIN


def _manager(hass):
    for entry in hass.config_entries.async_entries(DOMAIN):
        manager = getattr(entry, "runtime_data", None)
        if manager and not manager.closed:
            return manager
    return None


async def async_pre_backup(hass) -> None:
    if manager := _manager(hass):
        await manager.before_backup()


async def async_post_backup(hass) -> None:
    if manager := _manager(hass):
        await manager.after_backup()
