"""捷停车月卡 - 传感器实体（每卡 3 个：剩余天数 / 停车场 / 到期日）。"""
from __future__ import annotations

from datetime import date, datetime
import logging
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import JslifeConfigEntry, JslifeCoordinator, JslifeEntity
from .const import CONF_CAR_NO

_LOGGER = logging.getLogger(__name__)


def _parse_date(value: Any) -> date | None:
    if not value or not isinstance(value, str):
        return None
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError:
        return None


async def async_setup_entry(
    hass: HomeAssistant,
    entry: JslifeConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """为每张卡创建 3 个传感器。"""
    coordinator = entry.runtime_data
    entities: list[SensorEntity] = []
    for card in coordinator.cards:
        car_no = card.get(CONF_CAR_NO) or card["card_id"][:8]
        entities.extend(
            [
                JslifeRemainDaySensor(coordinator, car_no),
                JslifeParkNameSensor(coordinator, car_no),
                JslifeEndTimeSensor(coordinator, car_no),
            ]
        )
    async_add_entities(entities)


class _JslifeCardSensorBase(SensorEntity, JslifeEntity):
    """单卡传感器公共部分。"""

    def __init__(self, coordinator: JslifeCoordinator, car_no: str) -> None:
        SensorEntity.__init__(self)
        JslifeEntity.__init__(self, coordinator, car_no)
        self._attr_available = self._card_data is not None

    def _card(self) -> dict[str, Any] | None:
        """最新数据（每次读都更新 available）。"""
        data = self.coordinator.card_data(self._car_no)
        self._attr_available = data is not None
        if data is None:
            err = self.coordinator.card_error(self._car_no)
            _LOGGER.debug("卡 %s 无数据: %s", self._car_no, err)
        return data


class JslifeRemainDaySensor(_JslifeCardSensorBase):
    """月卡剩余天数。"""

    _attr_translation_key = "remain_days"
    _attr_icon = "mdi:car-clock"
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = "天"

    @property
    def native_value(self) -> int | None:
        raw = (self._card() or {}).get("remainDay")
        try:
            return int(raw)
        except (TypeError, ValueError):
            return None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        data = self._card() or {}
        end = _parse_date(data.get("endTime"))
        attrs: dict[str, Any] = {
            "car_no": data.get("carNo"),
            "is_overdue": data.get("isOverdue"),
            "card_place_count": data.get("carPlaceCount"),
        }
        if end:
            attrs["end_time"] = data.get("endTime")
            attrs["days_to_expire_from_today"] = (end - date.today()).days
        return attrs

    @property
    def unique_id(self) -> str:
        return f"{self.coordinator.entry_id}_{self._car_no}_remain_days"


class JslifeParkNameSensor(_JslifeCardSensorBase):
    """停车场名称（抓取到的车场信息）。"""

    _attr_translation_key = "park_name"
    _attr_icon = "mdi:parking"
    _attr_entity_registry_enabled_default = True

    @property
    def native_value(self) -> str | None:
        val = (self._card() or {}).get("parkName")
        return str(val) if val else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        data = self._card() or {}
        return {
            "car_no": data.get("carNo"),
            "card_place_count": data.get("carPlaceCount"),
        }

    @property
    def unique_id(self) -> str:
        return f"{self.coordinator.entry_id}_{self._car_no}_park_name"


class JslifeEndTimeSensor(_JslifeCardSensorBase):
    """月卡到期日期。"""

    _attr_translation_key = "end_time"
    _attr_device_class = SensorDeviceClass.DATE
    _attr_icon = "mdi:calendar-clock"

    @property
    def native_value(self) -> date | None:
        return _parse_date((self._card() or {}).get("endTime"))

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        data = self._card() or {}
        return {
            "car_no": data.get("carNo"),
            "is_overdue": data.get("isOverdue"),
        }

    @property
    def unique_id(self) -> str:
        return f"{self.coordinator.entry_id}_{self._car_no}_end_time"
