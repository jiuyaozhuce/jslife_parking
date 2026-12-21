"""捷停车月卡 API 客户端（标准库 + aiohttp）。"""
from __future__ import annotations

import asyncio
import logging
from typing import Any

import aiohttp

from .const import API_URL, BASE_HEADERS

_LOGGER = logging.getLogger(__name__)


class JslifeApiError(Exception):
    """API 请求失败。"""


class JslifeClient:
    """捷停车月卡查询客户端。"""

    def __init__(
        self,
        session: aiohttp.ClientSession,
        card_id: str,
        user_id: str,
        channel_code: str,
    ) -> None:
        self._session = session
        self._card_id = card_id
        self._user_id = user_id
        self._channel_code = channel_code

    def _payload(self) -> dict[str, Any]:
        """构造请求体，与捷停车 H5 抓包一致。"""
        return {
            "cardDelayMode": "3",
            "cardType": "1",
            "channelCode": self._channel_code,
            "cardId": self._card_id,
            "privacyOption": "1",
            "platform": "1",
            "userId": self._user_id,
        }

    async def async_get_card_detail(self) -> dict[str, Any]:
        """查询月卡详情，返回 data 字段。

        raises JslifeApiError: 网络、HTTP 或业务码异常。
        """
        try:
            async with asyncio.timeout(15):
                resp = await self._session.post(
                    API_URL,
                    json=self._payload(),
                    headers=BASE_HEADERS,
                )
        except (TimeoutError, aiohttp.ClientError) as err:
            raise JslifeApiError(f"请求失败: {err}") from err

        if resp.status != 200:
            raise JslifeApiError(f"HTTP {resp.status}")

        try:
            result = await resp.json(content_type=None)
        except ValueError as err:
            raise JslifeApiError("响应不是合法 JSON") from err

        if not result.get("success") or result.get("code") != "0":
            raise JslifeApiError(
                f"业务错误 code={result.get('code')} msg={result.get('message')}"
            )
        data = result.get("data")
        if not isinstance(data, dict):
            raise JslifeApiError("响应缺少 data 字段")
        return data
