"""A single local configuration. Credentials never enter the flow."""

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import callback

from . import SUPPORTS_MARKETPLACE
from .permissions import label


def form(flow, step, user_input, initial):
    if user_input is not None:
        text = user_input["name"].strip()
        if text and label(text, 60) == text:
            return flow.async_create_entry(title="FreySense", data={"name": text})
    return flow.async_show_form(
        step_id=step,
        data_schema=vol.Schema({vol.Required("name", default=initial): str}),
        errors={"name": "invalid_name"} if user_input is not None else {},
    )


class FreySenseFlow(config_entries.ConfigFlow, domain="freysense"):
    VERSION = 1

    async def async_step_user(self, user_input=None):
        if not SUPPORTS_MARKETPLACE:
            return self.async_abort(reason="update_core")
        if self._async_current_entries():
            return self.async_abort(reason="single_instance_allowed")
        await self.async_set_unique_id("freysense")
        self._abort_if_unique_id_configured()
        return form(self, "user", user_input, self.hass.config.location_name)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return Settings()


class Settings(config_entries.OptionsFlowWithReload):
    async def async_step_init(self, user_input=None):
        return form(
            self, "init", user_input, self.config_entry.options.get("name", self.config_entry.data["name"])
        )
