"""Config flow for the Gotify integration."""

import logging
from typing import Any

import requests
import voluptuous as vol

from homeassistant.config_entries import (
    SOURCE_IMPORT,
    ConfigEntry,
    ConfigEntryState,
    ConfigFlow,
    ConfigFlowResult,
)
from homeassistant.const import CONF_NAME, CONF_TOKEN, CONF_URL, CONF_VERIFY_SSL
import homeassistant.helpers.config_validation as cv
from homeassistant.helpers.selector import (
    BooleanSelector,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)
from homeassistant.util import slugify

from . import is_name_taken
from .const import CONF_MSG_BLACKLIST, DOMAIN

_LOGGER = logging.getLogger(__name__)

DATA_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_NAME): TextSelector(),
        vol.Required(CONF_URL): TextSelector(
            TextSelectorConfig(type=TextSelectorType.URL)
        ),
        vol.Required(CONF_TOKEN): TextSelector(
            TextSelectorConfig(type=TextSelectorType.PASSWORD)
        ),
        vol.Required(CONF_VERIFY_SSL, default=True): BooleanSelector(),
        vol.Optional(CONF_MSG_BLACKLIST, default=list): TextSelector(
            TextSelectorConfig(multiple=True)
        ),
    }
)


def check_server(url: str, token: str, verify_ssl: bool) -> str | None:
    """Check URL and token without sending a message, return an error key."""
    kwargs = {"headers": {"X-Gotify-Key": token}, "verify": verify_ssl, "timeout": 10}
    try:
        # Gotify checks the token before the content, so an empty message is
        # rejected with 400 if the token is valid and with 401/403 if it isn't.
        response = requests.post(f"{url}/message", json={}, **kwargs)
        if response.request.method != "POST":
            # Redirects (usually http -> https) turn the POST into a GET
            return "redirected"
        if response.status_code in (401, 403):
            return "invalid_auth"
        if response.status_code != 400 or "errorCode" not in response.json():
            return "cannot_connect"

        # Client tokens may pass the check above, but can't be used for sending.
        # Unlike application tokens they have access to the user.
        if requests.get(f"{url}/current/user", **kwargs).ok:
            return "client_token"
    except requests.exceptions.SSLError:
        return "ssl_error"
    except requests.exceptions.RequestException as ex:
        _LOGGER.debug("Connection check failed: %s", ex)
        return "cannot_connect"
    except Exception:
        _LOGGER.exception("Unexpected error while checking the Gotify server")
        return "unknown"
    return None


class GotifyConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle adding and reconfiguring a Gotify server."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Add a new server."""
        errors: dict[str, str] = {}
        if user_input is not None:
            data, errors = await self._async_validate(user_input)
            if not errors:
                return self.async_create_entry(title=data[CONF_NAME], data=data)

        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(DATA_SCHEMA, user_input),
            errors=errors,
        )

    async def async_step_import(self, import_data: dict[str, Any]) -> ConfigFlowResult:
        """Create the entry of a server configured in YAML."""
        return self.async_create_entry(
            title=f"{import_data[CONF_NAME]} (YAML)", data=import_data
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Change the settings of an existing server."""
        entry = self._get_reconfigure_entry()
        if entry.source == SOURCE_IMPORT:
            return self.async_abort(reason="managed_in_yaml")

        errors: dict[str, str] = {}
        if user_input is not None:
            data, errors = await self._async_validate(user_input, entry)
            if not errors:
                return self.async_update_reload_and_abort(
                    entry, title=data[CONF_NAME], data=data
                )

        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self.add_suggested_values_to_schema(
                DATA_SCHEMA, user_input or entry.data
            ),
            errors=errors,
        )

    async def _async_validate(
        self, user_input: dict[str, Any], entry: ConfigEntry | None = None
    ) -> tuple[dict[str, Any], dict[str, str]]:
        """Return the cleaned up input and the errors found in it."""
        data = {
            CONF_NAME: user_input[CONF_NAME].strip(),
            CONF_URL: user_input[CONF_URL].strip().rstrip("/"),
            CONF_TOKEN: user_input[CONF_TOKEN].strip(),
            CONF_VERIFY_SSL: user_input[CONF_VERIFY_SSL],
            CONF_MSG_BLACKLIST: [
                text.strip() for text in user_input[CONF_MSG_BLACKLIST] if text.strip()
            ],
        }
        errors: dict[str, str] = {}

        service_name = slugify(data[CONF_NAME])
        # The action of the entry being reconfigured is replaced on reload
        is_own_action = (
            entry is not None
            and entry.state is ConfigEntryState.LOADED
            and service_name == slugify(entry.data[CONF_NAME])
        )
        if not service_name:
            errors[CONF_NAME] = "invalid_name"
        elif not is_own_action and is_name_taken(self.hass, service_name):
            errors[CONF_NAME] = "name_exists"

        try:
            cv.url(data[CONF_URL])
        except vol.Invalid:
            errors[CONF_URL] = "invalid_url"

        if not errors:
            self._async_abort_entries_match(
                {CONF_URL: data[CONF_URL], CONF_TOKEN: data[CONF_TOKEN]}
            )
            if error := await self.hass.async_add_executor_job(
                check_server, data[CONF_URL], data[CONF_TOKEN], data[CONF_VERIFY_SSL]
            ):
                errors["base"] = error

        return data, errors
