"""Base entity for Idratek Cortex."""

from __future__ import annotations

import re

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, TYPE_ALL_LIGHT, TYPE_HOUSE, TYPE_ROOM
from .coordinator import CortexCoordinator, SupportedObject


def slugify_part(value: str) -> str:
    """Return a stable identifier fragment."""
    return re.sub(r"[^a-z0-9]+", "_", value.lower()).strip("_") or "unknown"


def entity_name(item: SupportedObject) -> str:
    """Return the entity name without repeating the room (device) name."""
    name = " ".join(item.obj.name.split())  # collapse stray double spaces
    parent = item.obj.parent
    if parent and len(name) > len(parent) + 1 and name.lower().startswith(parent.lower() + " "):
        name = name[len(parent) + 1 :]
    return name[:1].upper() + name[1:]


def room_device_info(
    entry_id: str, parent: str | None, hub_device_id: str
) -> DeviceInfo:
    """Return the shared per-room device."""
    parent = parent or "Cortex"
    return DeviceInfo(
        identifiers={(DOMAIN, f"{entry_id}_room_{slugify_part(parent)}")},
        name=parent,
        manufacturer="Idratek",
        model="Cortex group",
        via_device_id=hub_device_id,
    )


class CortexEntity(CoordinatorEntity[CortexCoordinator]):
    """An entity backed by one Cortex object."""

    _attr_has_entity_name = True

    def __init__(
        self, coordinator: CortexCoordinator, item: SupportedObject, role: str | None = None
    ) -> None:
        """Initialise.

        ``role`` is only used by objects that expose several entities (for
        example humidity + dew point); the first entity keeps the plain
        ``<entry>_<object id>`` unique id so existing entities are unchanged.
        """
        super().__init__(coordinator)
        self._item = item
        self._role = role or "state"
        entry_id = coordinator.config_entry.entry_id
        self._attr_unique_id = (
            f"{entry_id}_{item.id}" if role is None else f"{entry_id}_{item.id}_{role}"
        )
        self._attr_name = entity_name(item)
        # "House", "Room" and "All Light" objects sit under pseudo-parents ("World", "Downstairs"):
        # use their own name so they share a device with the lights, blinds and
        # sensors of that room.
        own_device = item.obj.type in (TYPE_HOUSE, TYPE_ROOM, TYPE_ALL_LIGHT)
        parent = item.obj.name if own_device else item.obj.parent
        self._attr_device_info = room_device_info(
            entry_id, parent, coordinator.hub_device_id
        )

    @property
    def values(self) -> dict[str, str]:
        """Return the latest raw values for this object."""
        return (self.coordinator.data or {}).get(self._item.id, {})

    @property
    def value(self) -> str | None:
        """Return the raw value for this entity's port role."""
        return self.values.get(self._role)

    @property
    def available(self) -> bool:
        """Return True if the object was read successfully."""
        return super().available and self._item.id in (self.coordinator.data or {})


def to_float(value: str | None) -> float | None:
    """Parse a Cortex number."""
    if value is None:
        return None
    try:
        return float(value)
    except ValueError:
        return None
