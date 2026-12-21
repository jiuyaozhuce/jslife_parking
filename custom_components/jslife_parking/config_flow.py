"""捷停车月卡 - 配置流（UI 添加，支持多卡）。"""
from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import (
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.core import callback
from homeassistant.data_entry_flow import FlowResult
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.selector import (
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .api import JslifeClient, JslifeApiError
from .const import (
    CONF_CARD_ID,
    CONF_CARDS,
    CONF_CAR_NO,
    CONF_CHANNEL_CODE,
    CONF_USER_ID,
    DEFAULT_NAME,
    DOMAIN,
)

_LOGGER = logging.getLogger(__name__)


async def _fetch_detail(hass, card_id, user_id, channel_code) -> dict[str, Any]:
    """试查询一次，返回 data。"""
    from homeassistant.helpers.aiohttp_client import async_get_clientsession

    session = async_get_clientsession(hass)
    client = JslifeClient(session, card_id, user_id, channel_code)
    try:
        return await client.async_get_card_detail()
    except JslifeApiError as err:
        raise CannotConnect(str(err)) from err


def _card_form_schema(defaults: dict[str, Any] | None = None) -> vol.Schema:
    """单卡表单。defaults 非空表示编辑模式（card_id 只读）。"""
    defaults = defaults or {}
    card_field = (
        vol.Required(CONF_CARD_ID, default=defaults.get(CONF_CARD_ID, ""))
        if not defaults
        else vol.Required(CONF_CARD_ID, description={"suggested_value": defaults.get(CONF_CARD_ID, "")})
    )
    return vol.Schema(
        {
            card_field: TextSelector(TextSelectorConfig(type=TextSelectorType.TEXT)),
            vol.Required(CONF_USER_ID, default=defaults.get(CONF_USER_ID, "")): TextSelector(
                TextSelectorConfig(type=TextSelectorType.TEXT)
            ),
            vol.Required(
                CONF_CHANNEL_CODE, default=defaults.get(CONF_CHANNEL_CODE, "")
            ): TextSelector(TextSelectorConfig(type=TextSelectorType.TEXT)),
            vol.Optional(CONF_CAR_NO, default=defaults.get(CONF_CAR_NO, "")): TextSelector(
                TextSelectorConfig(type=TextSelectorType.TEXT)
            ),
        }
    )


class JslifeParkingConfigFlow(ConfigFlow, domain=DOMAIN):
    """处理配置流：首张卡走 user，后续卡走 options。"""

    VERSION = 2

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return JslifeOptionsFlowHandler(config_entry)

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                data = await _fetch_detail(
                    hass=self.hass,
                    card_id=user_input[CONF_CARD_ID],
                    user_id=user_input[CONF_USER_ID],
                    channel_code=user_input[CONF_CHANNEL_CODE],
                )
            except CannotConnect:
                errors["base"] = "cannot_connect"
            except Exception:  # noqa: BLE001
                _LOGGER.exception("配置校验异常")
                errors["base"] = "unknown"
            else:
                car_no = str(data.get("carNo") or "").replace("-", "")
                if user_input.get(CONF_CAR_NO):
                    car_no = str(user_input[CONF_CAR_NO]).replace("-", "")
                await self.async_set_unique_id(f"jslife_card_{user_input[CONF_CARD_ID]}")
                self._abort_if_unique_id_mismatch()
                return self.async_create_entry(
                    title=f"{DEFAULT_NAME} {car_no}".strip(),
                    data={},
                    options={CONF_CARDS: [{**user_input, CONF_CAR_NO: car_no}]},
                )

        return self.async_show_form(step_id="user", data_schema=_card_form_schema(), errors=errors)


class JslifeOptionsFlowHandler(OptionsFlow):
    """管理卡列表：添加 / 删除。"""

    def __init__(self, config_entry) -> None:
        self._entry_id = config_entry.entry_id

    def _cards(self) -> list[dict[str, str]]:
        entry = self.hass.config_entries.async_get_entry(self._entry_id)
        return list(entry.options.get(CONF_CARDS, [])) if entry else []

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """菜单：添加卡 / 删除卡。"""
        return self.async_show_menu(step_id="init", menu_options=["add_card", "remove_card"])

    async def async_step_add_card(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            # 卡重复校验（card_id 已存在）
            if any(c[CONF_CARD_ID] == user_input[CONF_CARD_ID] for c in self._cards()):
                errors["base"] = "already_configured"
            else:
                try:
                    data = await _fetch_detail(
                        hass=self.hass,
                        card_id=user_input[CONF_CARD_ID],
                        user_id=user_input[CONF_USER_ID],
                        channel_code=user_input[CONF_CHANNEL_CODE],
                    )
                except CannotConnect:
                    errors["base"] = "cannot_connect"
                except Exception:  # noqa: BLE001
                    _LOGGER.exception("添加卡校验异常")
                    errors["base"] = "unknown"
                else:
                    car_no = str(data.get("carNo") or "").replace("-", "")
                    if user_input.get(CONF_CAR_NO):
                        car_no = str(user_input[CONF_CAR_NO]).replace("-", "")
                    cards = self._cards()
                    cards.append({**user_input, CONF_CAR_NO: car_no})
                    return self.async_create_entry(title="", data={CONF_CARDS: cards})

        return self.async_show_form(
            step_id="add_card", data_schema=_card_form_schema(), errors=errors
        )

    async def async_step_remove_card(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        cards = self._cards()
        if not cards:
            return self.async_abort(reason="no_cards")
        if user_input is not None:
            car_no = user_input[CONF_CAR_NO]
            remaining = [c for c in cards if c.get(CONF_CAR_NO) != car_no]
            if not remaining:
                return self.async_abort(reason="cannot_remove_last_card")
            return self.async_create_entry(title="", data={CONF_CARDS: remaining})

        import voluptuous

        return self.async_show_form(
            step_id="remove_card",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_CAR_NO): voluptuous.In(
                        {c.get(CONF_CAR_NO, c[CONF_CARD_ID][:8]): c.get(CONF_CAR_NO, c[CONF_CARD_ID][:8]) for c in cards}
                    )
                }
            ),
        )


class CannotConnect(HomeAssistantError):
    """无法连接。"""
