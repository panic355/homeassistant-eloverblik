"""Config flow for Eloverblik integration."""
import logging
from requests import ConnectionError as RequestsConnectionError, HTTPError, Timeout

import voluptuous as vol

from homeassistant import config_entries, core, exceptions

from .client import EloverblikClient
from .const import DOMAIN  # pylint:disable=unused-import

_LOGGER = logging.getLogger(__name__)

DATA_SCHEMA = vol.Schema(
    {
        vol.Required("refresh_token"): str,
        vol.Required("metering_point",): str
    })

TOKEN_SCHEMA = vol.Schema({vol.Required("refresh_token"): str})

async def validate_input(hass: core.HomeAssistant, data):
    """Validate the user input allows us to connect.

    Data has the keys from DATA_SCHEMA with values provided by the user.
    """
    token = data["refresh_token"]
    metering_point = data["metering_point"]

    service = EloverblikClient(token)

    try:
        await hass.async_add_executor_job(service.get_tariffs, metering_point)
    except (RequestsConnectionError, Timeout) as error:
        raise CannotConnect() from error
    except HTTPError as error:
        raise InvalidAuth() from error

    return {"title": f"Eloverblik {metering_point}"}


class ConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Eloverblik."""

    VERSION = 1

    async def async_step_user(self, user_input=None):
        """Handle the initial step."""

        errors = {}
        if user_input is not None:
            await self.async_set_unique_id(user_input["metering_point"])
            self._abort_if_unique_id_configured()

            try:
                info = await validate_input(self.hass, user_input)
                return self.async_create_entry(title=info["title"], data=user_input)

            except CannotConnect:
                errors["base"] = "cannot_connect"
            except InvalidAuth:
                errors["base"] = "invalid_auth"
            except Exception:  # pylint: disable=broad-except
                _LOGGER.exception("Unexpected exception")
                errors["base"] = "unknown"

        return self.async_show_form(
            step_id="user", data_schema=DATA_SCHEMA, errors=errors
        )

    async def async_step_reauth(self, entry_data):
        """Start a reauth flow when the refresh token is rejected."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input=None):
        """Ask for a new refresh token."""
        return await self._async_step_new_token(
            "reauth_confirm", self._get_reauth_entry(), "reauth_successful", user_input
        )

    async def async_step_reconfigure(self, user_input=None):
        """Replace the refresh token on the existing entry.

        The entry, its entities and their long term statistics are kept.
        """
        return await self._async_step_new_token(
            "reconfigure", self._get_reconfigure_entry(), "reconfigure_successful", user_input
        )

    async def _async_step_new_token(self, step_id, entry, success_reason, user_input):
        errors = {}
        if user_input is not None:
            data = {**entry.data, "refresh_token": user_input["refresh_token"]}
            try:
                await validate_input(self.hass, data)
            except CannotConnect:
                errors["base"] = "cannot_connect"
            except InvalidAuth:
                errors["base"] = "invalid_auth"
            except Exception:  # pylint: disable=broad-except
                _LOGGER.exception("Unexpected exception")
                errors["base"] = "unknown"
            else:
                return self.async_update_reload_and_abort(
                    entry, data=data, reason=success_reason
                )

        return self.async_show_form(
            step_id=step_id,
            data_schema=TOKEN_SCHEMA,
            description_placeholders={"metering_point": entry.data["metering_point"]},
            errors=errors,
        )

class CannotConnect(exceptions.HomeAssistantError):
    """Error to indicate we cannot connect."""


class InvalidAuth(exceptions.HomeAssistantError):
    """Error to indicate there is invalid auth."""
