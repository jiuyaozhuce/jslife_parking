"""捷停车月卡 - 每卡一个手动刷新按钮。"""
from __future__ import annotations

import logging

from homeassistant.components.button import ButtonEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import JslifeConfigEntry, JslifeCoordinator, JslifeEntity
from .const import CONF_CAR_NO

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: JslifeConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """为每张卡创建刷新按钮。"""
    coordinator = entry.runtime_data
    async_add_entities(
        [
            JslifeRefreshButton(coordinator, card.get(CONF_CAR_NO) or card["card_id"][:8])
            for card in coordinator.cards
        ]
    )


class JslifeRefreshButton(ButtonEntity, JslifeEntity):
    """立即刷新（按下刷新全部卡；设备仍按卡划分）。

    注意：ButtonEntity 必须显式出现在继承列表中（JslifeEntity 只有
    CoordinatorEntity），否则 `_async_press_action` 缺失、服务调用 500。
    """

    _attr_translation_key = "refresh"
    _attr_icon = "mdi:refresh"

    def __init__(self, coordinator: JslifeCoordinator, car_no: str) -> None:
        ButtonEntity.__init__(self)
        JslifeEntity.__init__(self, coordinator, car_no)

    async def async_press(self) -> None:
        """按下即强制刷新协调器（全部卡并发）。"""
        await self.coordinator.async_refresh()

    @property
    def unique_id(self) -> str:
        return f"{self.coordinator.entry_id}_{self._car_no}_refresh"
