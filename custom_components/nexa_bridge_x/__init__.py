"""
Home Assistant - Nexa Bridge X Integration

Author: Anders Evenrud <andersevenrud@gmail.com>
Homepage: https://github.com/andersevenrud/ha-nexa-bridge-x
License: MIT
"""
from __future__ import annotations
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers import device_registry as dr
from .nexa import (
    NexaApiAuthorizationError,
    NexaApiError,
    NexaPlatform,
)
from .const import DOMAIN
import httpx
import logging

PLATFORMS: list[Platform] = [
    Platform.SENSOR,
    Platform.SWITCH,
    Platform.LIGHT,
    Platform.BINARY_SENSOR,
    Platform.MEDIA_PLAYER,
    Platform.BUTTON,
]

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up HA integration entry"""
    hass.data.setdefault(DOMAIN, {})

    platform = NexaPlatform(hass, entry)
    hass.data[DOMAIN][entry.entry_id] = platform

    try:
        await platform.init()
    except NexaApiAuthorizationError:
        raise
    except (NexaApiError, httpx.HTTPError) as err:
        raise ConfigEntryNotReady(f"Unable to connect to bridge: {err}") from err

    # Nodes link to the bridge by device id, so it has to be registered before
    # the platforms are set up. Legacy bridges have no device of their own.
    coordinator = platform.coordinator
    if not coordinator.legacy:
        info = coordinator.data.info
        bridge = dr.async_get(hass).async_get_or_create(
            config_entry_id=entry.entry_id,
            identifiers={(DOMAIN, entry.entry_id)},
            manufacturer="Nexa",
            entry_type=dr.DeviceEntryType.SERVICE,
            model=info.model,
            name=info.name,
            sw_version=info.version,
            configuration_url=f"http://{platform.api.host}",
        )
        coordinator.bridge_device_id = bridge.id

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload HA integration entry"""
    if unload_ok := await hass.config_entries.async_unload_platforms(
        entry,
        PLATFORMS
    ):
        if entry.entry_id in hass.data[DOMAIN]:
            platform = hass.data[DOMAIN][entry.entry_id]
            hass.data[DOMAIN].pop(entry.entry_id)
            await platform.destroy()

    return unload_ok


async def async_remove_config_entry_device(
    hass: HomeAssistant,
    entry: ConfigEntry,
    device_entry: dr.DeviceEntry
) -> bool:
    """Allow removal of devices that no longer exist on the bridge"""
    platform = hass.data.get(DOMAIN, {}).get(entry.entry_id)
    if not platform or not platform.coordinator.data:
        return False

    active = {entry.entry_id}
    active.update(str(node.id) for node in platform.coordinator.data.nodes)

    return not any(
        identifier[0] == DOMAIN and str(identifier[1]) in active
        for identifier in device_entry.identifiers
    )
