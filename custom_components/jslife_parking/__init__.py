"""捷停车月卡集成 - 初始化与多卡协调器。"""
from __future__ import annotations

from datetime import timedelta
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import (
    CoordinatorEntity,
    DataUpdateCoordinator,
    UpdateFailed,
)

from .api import JslifeClient, JslifeApiError
from .const import (
    CONF_CARD_ID,
    CONF_CARDS,
    CONF_CAR_NO,
    CONF_CHANNEL_CODE,
    CONF_USER_ID,
    DOMAIN,
)

_LOGGER = logging.getLogger(__name__)
PLATFORMS = ["sensor", "button"]
type JslifeConfigEntry = ConfigEntry[JslifeCoordinator]


class JslifeEntity(CoordinatorEntity["JslifeCoordinator"]):
    """公共实体基类（平台实体类必须同时显式继承对应 Entity 基类）。

    device 由卡号（car_no）区分：一张卡一个设备，
    设备名 = 捷停车月卡 <车牌>，model = 停车场名。
    """

    _attr_has_entity_name = True

    def __init__(self, coordinator: JslifeCoordinator, car_no: str) -> None:
        super().__init__(coordinator)
        self._car_no = car_no
        self._card_data = coordinator.card_data(car_no)
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, f"{coordinator.entry_id}_{car_no}")},
            name=f"捷停车月卡 {car_no}".strip(),
            manufacturer="捷停车 (jslife)",
            model=(self._card_data.get("parkName") or None) if self._card_data else None,
            entry_type=DeviceEntryType.SERVICE,
        )


class JslifeCoordinator(DataUpdateCoordinator[dict[str, str]]):
    """每小时并发拉取所有卡详情。

    data: {car_no: 卡详情dict 或 "ERROR: ..."}——单卡失败不影响其他卡，
    实体侧遇 ERROR 值视为不可用。
    """

    def __init__(self, hass: HomeAssistant, entry: JslifeConfigEntry) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=entry.title,
            update_interval=timedelta(minutes=60),
        )
        self.entry_id = entry.entry_id
        self._hass = hass

    @property
    def cards(self) -> list[dict[str, str]]:
        """当前配置的卡列表（来自 options，向后兼容旧 data）。"""
        entry = self._hass.config_entries.async_get_entry(self.entry_id)
        src = (entry.options if entry and entry.options else entry.data) if entry else {}
        return list(src.get(CONF_CARDS, []))

    def card_data(self, car_no: str) -> dict[str, Any] | None:
        """取某张卡最近一次成功数据（失败卡返回 None）。"""
        val = (self.data or {}).get(car_no)
        return val if isinstance(val, dict) else None

    def card_error(self, car_no: str) -> str | None:
        """取某张卡的最近错误文本。"""
        val = (self.data or {}).get(car_no)
        return val if isinstance(val, str) else None

    async def _async_update_data(self) -> dict[str, Any]:
        cards = self.cards
        if not cards:
            raise UpdateFailed("未配置任何月卡")

        async def fetch(card: dict[str, str]) -> tuple[str, Any]:
            session = async_get_clientsession(self._hass)
            client = JslifeClient(
                session,
                card[CONF_CARD_ID],
                card[CONF_USER_ID],
                card[CONF_CHANNEL_CODE],
            )
            car_no = card.get(CONF_CAR_NO) or card[CONF_CARD_ID][:8]
            try:
                data = await client.async_get_card_detail()
                # 回填车牌：配置时未填的用接口返回值补齐
                if not card.get(CONF_CAR_NO) and data.get("carNo"):
                    card[CONF_CAR_NO] = str(data["carNo"]).replace("-", "")
                return car_no, data
            except JslifeApiError as err:
                _LOGGER.warning("月卡 %s 查询失败: %s", car_no, err)
                return car_no, f"ERROR: {err}"

        import asyncio

        results = await asyncio.gather(*(fetch(c) for c in cards))
        data = dict(results)
        if all(isinstance(v, str) for v in data.values()):
            raise UpdateFailed("; ".join(str(v) for v in data.values()))
        return data


async def async_setup_entry(hass: HomeAssistant, entry: JslifeConfigEntry) -> bool:
    """配置入口加载。"""
    # 旧版单卡 entry（data 平铺三字段）→ 迁移为 options.cards 结构
    if CONF_CARDS not in entry.options and CONF_CARD_ID in entry.data:
        old = {
            CONF_CARD_ID: entry.data[CONF_CARD_ID],
            CONF_USER_ID: entry.data[CONF_USER_ID],
            CONF_CHANNEL_CODE: entry.data[CONF_CHANNEL_CODE],
        }
        car_no = ""
        try:
            session = async_get_clientsession(hass)
            client = JslifeClient(
                session, old[CONF_CARD_ID], old[CONF_USER_ID], old[CONF_CHANNEL_CODE]
            )
            detail = await client.async_get_card_detail()
            car_no = str(detail.get("carNo") or "").replace("-", "")
        except JslifeApiError:
            car_no = ""
        if car_no:
            old[CONF_CAR_NO] = car_no
        await hass.config_entries.async_update_entry(
            entry, options={CONF_CARDS: [old]}
        )
        _LOGGER.info("旧单卡配置已迁移为多卡结构 (car_no=%s)", car_no or "?")

    coordinator = JslifeCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_update_listener))
    return True


async def _async_update_listener(
    hass: HomeAssistant, entry: JslifeConfigEntry
) -> None:
    """选项变更后重载。"""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: JslifeConfigEntry) -> bool:
    """卸载。"""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
