"""
Home Assistant - Nexa Bridge X Integration

Author: Anders Evenrud <andersevenrud@gmail.com>
Homepage: https://github.com/andersevenrud/ha-nexa-bridge-x
License: MIT
"""
from __future__ import annotations
from homeassistant.core import callback
from homeassistant.components.sensor import SensorEntity
from homeassistant.components.switch import SwitchEntity
from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.components.media_player import (
    MediaPlayerDeviceClass,
    MediaPlayerEntity,
    MediaPlayerEntityFeature,
    MediaPlayerState,
    MediaType,
)
from homeassistant.components.button import ButtonEntity
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.device_registry import DeviceEntryType
from homeassistant.helpers.update_coordinator import (
    CoordinatorEntity,
    DataUpdateCoordinator
)
from homeassistant.components.light import (
    LightEntity,
    ColorMode,
    ATTR_BRIGHTNESS
)
from .const import (
    DOMAIN,
    SENSOR_MAP,
    ENERGY_MAP,
    BINARY_MAP,
    CONF_LONG_NAMES,
    DEFAULT_LONG_NAMES
)
from .nexa import (NexaNode, NexaNodeValueType)
import logging

_LOGGER = logging.getLogger(__name__)


class NexaEntity(CoordinatorEntity):
    """Representation of a Nexa Bridge entity"""

    _attr_has_entity_name = True

    def __init__(self, coordinator: CoordinatorEntity) -> None:
        super().__init__(coordinator)
        self._server_unique_id = coordinator.config_entry.entry_id
        self._attr_device_info = DeviceInfo(
            manufacturer="Nexa",
            entry_type=DeviceEntryType.SERVICE,
            model=coordinator.data.info.model,
            name=coordinator.data.info.name,
            sw_version=coordinator.data.info.version,
            identifiers={
                (DOMAIN, coordinator.config_entry.entry_id)
            },
            configuration_url=(
                f"http://{coordinator.api.host}"
            )
        )


class NexaNodeEntity(NexaEntity):
    """Representation of a Nexa Device entity"""

    _attr_has_entity_name = True

    def __init__(self, node: NexaNode, coordinator: CoordinatorEntity) -> None:
        super().__init__(coordinator)

        self._long_names = coordinator.config_entry.options.get(
            CONF_LONG_NAMES,
            DEFAULT_LONG_NAMES
        )

        name = str(node.name or node.id)
        if self._long_names:
            name = f"{coordinator.data.info.name} {name}"

        self._attr_device_info = DeviceInfo(
            name=name,
            via_device=(DOMAIN, coordinator.config_entry.entry_id),
            identifiers={
                (DOMAIN, node.id)
            }
        )


class NexaDimmerEntity(NexaNodeEntity, LightEntity):
    """Entity for light"""
    _attr_color_mode = ColorMode.BRIGHTNESS
    _attr_supported_color_modes = {ColorMode.BRIGHTNESS}

    def __init__(self, coordinator: DataUpdateCoordinator, node: NexaNode):
        _LOGGER.info("Found light %s: %s", node.id, node.name)
        super().__init__(node, coordinator)
        self.id = node.id
        self._attr_name = "Light" if self._long_names else None
        self._attr_unique_id = f"dimmer_{node.id}"

    @callback
    def _handle_coordinator_update(self) -> None:
        node = self.coordinator.get_node_by_id(self.id)
        if node:
            value = node.get_value("switchLevel")
            if value is not None:
                self._attr_is_on = int(value * 100) > 0
                self._attr_brightness = int(value * 255)

            self.async_write_ha_state()

    async def async_turn_on(self, **kwargs) -> None:
        """Send turn on or light command"""
        if ATTR_BRIGHTNESS in kwargs:
            value = kwargs.get(ATTR_BRIGHTNESS, 255) / 255
        else:
            value = 1.0

        await self._api_call(value)

    async def async_turn_off(self, **kwargs) -> None:
        """Send turn off or light command"""
        await self._api_call(0.0)

    async def _api_call(self, value: float):
        await self.coordinator.api.node_call(self.id, "switchLevel", value)


class NexaSwitchEntity(NexaNodeEntity, SwitchEntity):
    """Entity for swtich"""

    def __init__(self, coordinator: DataUpdateCoordinator, node: NexaNode):
        _LOGGER.info("Found switch %s: %s", node.id, node.name)
        super().__init__(node, coordinator)
        self.id = node.id
        self._attr_name = "Switch" if self._long_names else None
        self._attr_unique_id = f"switch_{node.id}"

    @callback
    def _handle_coordinator_update(self) -> None:
        node = self.coordinator.get_node_by_id(self.id)
        if node:
            self._attr_is_on = node.get_value("switchBinary")
            self.async_write_ha_state()

    async def async_turn_on(self, **kwargs) -> None:
        """Send turn on command"""
        await self._api_call(True)

    async def async_turn_off(self, **kwargs) -> None:
        """Send turn off command"""
        await self._api_call(False)

    async def _api_call(self, value: bool):
        await self.coordinator.api.node_call(self.id, "switchBinary", value)


class NexaSensorEntity(NexaNodeEntity, SensorEntity):
    """Entity for sensor"""

    def __init__(
        self,
        coordinator: DataUpdateCoordinator,
        node: NexaNode,
        key: str
    ):
        _LOGGER.info("Found %s sensor %s: %s", key, node.id, node.name)
        super().__init__(node, coordinator)
        self.id = node.id
        self.key = key
        self._attr_native_value = None
        self._attr_name = "Sensor"
        self._attr_unique_id = f"sensor_{node.id}_{key}"

        if key in SENSOR_MAP:
            self._attr_name = f"{SENSOR_MAP[key]['name']} Sensor"
            self._attr_native_unit_of_measurement = SENSOR_MAP[key]["unit"]
            self._attr_device_class = SENSOR_MAP[key]["device"]
            self._attr_state_class = SENSOR_MAP[key]["class"]

            if "options" in SENSOR_MAP[key]:
                self._attr_options = SENSOR_MAP[key]["options"]

        if key == "customEvent":
            self._attr_name = f"Last {SENSOR_MAP[key]['name']}"
            self._attr_options = node.custom_events

    @callback
    def _handle_coordinator_update(self) -> None:
        node = self.coordinator.get_node_by_id(self.id)
        if node:
            value = node.get_value(self.key)
            if self.key == "switchLevel" and value is not None:
                self._attr_native_value = int(value * 100)
            else:
                self._attr_native_value = value

            self.async_write_ha_state()


class NexaBinarySensorEntity(NexaNodeEntity, BinarySensorEntity):
    """Entity for binary sensor"""

    def __init__(
        self,
        coordinator: DataUpdateCoordinator,
        node: NexaNode,
        key: str
    ):
        _LOGGER.info("Found binary sensor %s: %s", node.id, node.name)
        super().__init__(node, coordinator)
        self.id = node.id
        self.key = key
        self._attr_is_on = None
        self._attr_unique_id = f"binary_sensor_{node.id}_{key}"

        if key in BINARY_MAP:
            self._attr_name = f"{BINARY_MAP[key]['name']} Sensor"
        else:
            self._attr_name = "Binary Sensor"

    @callback
    def _handle_coordinator_update(self) -> None:
        node = self.coordinator.get_node_by_id(self.id)
        if node:
            self._attr_is_on = node.get_value(self.key)
            self.async_write_ha_state()


class NexaEnergyEntity(NexaEntity, SensorEntity):
    """Entity for global energy usage"""

    def __init__(self, coordinator: DataUpdateCoordinator, attr: str):
        _LOGGER.info("Found energy information: %s", attr)
        super().__init__(coordinator)
        self.id = attr
        self._attr_native_value = None
        self._attr_unique_id = f"nexa_energy_{attr}"
        self._attr_name = ENERGY_MAP[attr]["name"]
        self._attr_native_unit_of_measurement = ENERGY_MAP[attr]["unit"]
        self._attr_device_class = ENERGY_MAP[attr]["device"]
        self._attr_state_class = ENERGY_MAP[attr]["class"]

    @callback
    def _handle_coordinator_update(self) -> None:
        self._attr_native_value = getattr(
            self.coordinator.data.energy,
            self.id
        )
        self.async_write_ha_state()


class NexaMediaPlayerEntity(NexaNodeEntity, MediaPlayerEntity):
    """Entity for media player"""

    _attr_device_class = MediaPlayerDeviceClass.SPEAKER
    _attr_media_content_type = MediaType.MUSIC
    _attr_is_volume_muted: bool | None = None
    _attr_state: MediaPlayerState | None = None
    _attr_volume_level: float | None = None
    _attr_supported_features: MediaPlayerEntityFeature = (
        MediaPlayerEntityFeature.PAUSE
        | MediaPlayerEntityFeature.VOLUME_SET
        | MediaPlayerEntityFeature.VOLUME_MUTE
        | MediaPlayerEntityFeature.PLAY
    )

    def __init__(
        self,
        coordinator: DataUpdateCoordinator,
        node: NexaNode
    ):
        _LOGGER.info("Found media player %s: %s", node.id, node.name)
        super().__init__(node, coordinator)
        self.id = node.id
        self._attr_native_value = None
        self._attr_unique_id = f"media_player_{node.id}"
        self._attr_name = (node.name or node.id) if self._long_names else None

    @callback
    def _handle_coordinator_update(self) -> None:
        node = self.coordinator.get_node_by_id(self.id)
        if node:
            if node.get_value("mediaPlayPause"):
                self._attr_state = MediaPlayerState.PLAYING
            else:
                self._attr_state = MediaPlayerState.PAUSED

            volume = node.get_value("mediaVolume")
            if volume is not None:
                volume = volume / 100

            self._attr_volume_level = volume
            self._attr_is_volume_muted = node.get_value("mediaMute")

            self.async_write_ha_state()

    async def async_media_play(self) -> None:
        """Send play command to media player"""
        await self._api_call("mediaPlayPause", True)

    async def async_media_pause(self) -> None:
        """Send pause command to media player"""
        await self._api_call("mediaPlayPause", False)

    async def async_set_volume_level(self, volume: float) -> None:
        """Send volume level to media player"""
        await self._api_call("mediaVolume", int(volume * 100))

    async def async_mute_volume(self, mute: bool) -> None:
        """Send mute command to media player."""
        await self._api_call("mediaMute", mute)

    async def _api_call(self, cap: str, value: NexaNodeValueType):
        await self.coordinator.api.node_call(self.id, cap, value)


class NexaMotorButtonEntity(NexaNodeEntity, ButtonEntity):
    """Entity for motor control button"""

    def __init__(
            self,
            coordinator: DataUpdateCoordinator,
            node: NexaNode,
            label: str,
            command: str,
            icon: str | None = None
    ):
        _LOGGER.info("Found motor %s: %s", node.id, node.name)
        super().__init__(node, coordinator)
        self.id = node.id
        self._attr_name = label
        self._attr_unique_id = f"motor_button_{node.id}_{command}"
        self._attr_icon = icon or "mdi:gesture-tap"
        self._command = command

    async def async_press(self) -> None:
        await self._api_call("motor", self._command)

    async def _api_call(self, cap: str, value: NexaNodeValueType):
        await self.coordinator.api.node_call(self.id, cap, value)


class NexaBellButtonEntity(NexaNodeEntity, ButtonEntity):
    """Entity for ringing a bell (chime)"""

    def __init__(self, coordinator: DataUpdateCoordinator, node: NexaNode):
        _LOGGER.info("Found bell %s: %s", node.id, node.name)
        super().__init__(node, coordinator)
        self.id = node.id
        self._attr_name = "Ring"
        self._attr_unique_id = f"bell_button_{node.id}"
        self._attr_icon = "mdi:bell-ring"

    async def async_press(self) -> None:
        """Ring the bell"""
        await self.coordinator.api.node_call(self.id, "bell", True)
