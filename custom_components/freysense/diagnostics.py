"""Do not include names, account IDs, keys, messages, tokens or configuration."""


async def async_get_config_entry_diagnostics(hass, entry):
    manager = entry.runtime_data
    return {
        "protocol": 1,
        "paired": len(manager.devices),
        "connected": sum(bool(p.link and p.link.connected.is_set()) for p in manager.devices.values()),
    }
