"""Config flow for BOM IDQ21035 Warnings."""
from __future__ import annotations

import voluptuous as vol
from homeassistant import config_entries

from . import DOMAIN


class BomIDQ21035ConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle setup of the fixed BOM product."""

    VERSION = 1

    async def async_step_user(self, user_input=None):
        """Add the integration."""
        if self._async_current_entries():
            return self.async_abort(reason="already_configured")
        if user_input is not None:
            return self.async_create_entry(title="BOM IDQ21035 Warnings", data={})
        return self.async_show_form(step_id="user", data_schema=vol.Schema({}))
