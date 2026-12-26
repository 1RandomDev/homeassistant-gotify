"""The Gotify integration.

Every server is represented by a config entry which provides its notify action.
Entries of servers configured in YAML are created and removed automatically and
only store the name, all other settings are read from YAML on every start.
"""

import logging
from typing import Any

import voluptuous as vol

from homeassistant.components.notify import DOMAIN as NOTIFY_DOMAIN
from homeassistant.config import config_per_platform
from homeassistant.config_entries import SOURCE_IMPORT, ConfigEntry
from homeassistant.const import CONF_NAME, CONF_TOKEN, CONF_URL, CONF_VERIFY_SSL
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryError
import homeassistant.helpers.config_validation as cv
from homeassistant.helpers.typing import ConfigType
from homeassistant.util import slugify

from .const import CONF_MSG_BLACKLIST, DOMAIN
from .notify import PLATFORM_SCHEMA, HassAgentNotificationService

_LOGGER = logging.getLogger(__name__)

CONFIG_SCHEMA = cv.platform_only_config_schema(DOMAIN)


def get_yaml_servers(config: ConfigType) -> dict[str, dict[str, Any]]:
    """Return the servers configured below "notify:" in YAML by name."""
    servers: dict[str, dict[str, Any]] = {}
    for platform, platform_config in config_per_platform(config, NOTIFY_DOMAIN):
        if platform != DOMAIN:
            continue
        try:
            server = PLATFORM_SCHEMA(platform_config)
        except vol.Invalid:
            continue  # Already reported by the notify integration
        # Without a name the action is called notify.notify
        name = server.get(CONF_NAME) or NOTIFY_DOMAIN
        if name in servers:
            _LOGGER.error("Ignoring duplicate Gotify server '%s' in YAML", name)
            continue
        servers[name] = server
    return servers


def is_name_taken(hass: HomeAssistant, service_name: str) -> bool:
    """Return if a server added in the UI can't use this action name."""
    # YAML servers have priority, even if their action isn't registered yet
    return hass.services.has_service(NOTIFY_DOMAIN, service_name) or any(
        slugify(name) == service_name for name in hass.data.get(DOMAIN, {})
    )


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Synchronize the config entries with the servers configured in YAML."""
    servers = hass.data[DOMAIN] = get_yaml_servers(config)

    missing = set(servers)
    for entry in hass.config_entries.async_entries(DOMAIN):
        if entry.source != SOURCE_IMPORT:
            continue
        if entry.data[CONF_NAME] in servers:
            missing.discard(entry.data[CONF_NAME])
        else:
            await hass.config_entries.async_remove(entry.entry_id)

    for name in servers:
        if name in missing:
            hass.async_create_task(
                hass.config_entries.flow.async_init(
                    DOMAIN, context={"source": SOURCE_IMPORT}, data={CONF_NAME: name}
                )
            )

    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Register the notify action of a server."""
    name = entry.data[CONF_NAME]
    service_name = slugify(name)

    if entry.source == SOURCE_IMPORT:
        settings = hass.data[DOMAIN][name]
    else:
        settings = entry.data

    service = HassAgentNotificationService(
        hass,
        settings[CONF_URL],
        settings[CONF_TOKEN],
        settings.get(CONF_VERIFY_SSL, True),
        settings.get(CONF_MSG_BLACKLIST) or [],
    )
    await service.async_setup(hass, service_name, name)

    # Registering would silently do nothing, and unloading the entry would then
    # remove an action that belongs to someone else. Keep this right before
    # registering, other servers and integrations are set up at the same time.
    if entry.source == SOURCE_IMPORT:
        name_taken = hass.services.has_service(NOTIFY_DOMAIN, service_name)
    else:
        name_taken = is_name_taken(hass, service_name)
    if name_taken:
        raise ConfigEntryError(
            translation_domain=DOMAIN,
            translation_key="name_exists",
            translation_placeholders={"action": f"{NOTIFY_DOMAIN}.{service_name}"},
        )

    await service.async_register_services()
    entry.runtime_data = service

    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Remove the notify action of this entry, leaving all others untouched."""
    await entry.runtime_data.async_unregister_services()
    return True
