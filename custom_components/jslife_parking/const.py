"""捷停车月卡 (jslife_parking) - constants."""
from __future__ import annotations

DOMAIN = "jslife_parking"

CONF_CARDS = "cards"  # options 里的卡列表 [{card_id, user_id, channel_code, car_no}]

# 单卡字段（options 子项 + 迁移旧 entry.data 用）
CONF_CARD_ID = "card_id"
CONF_USER_ID = "user_id"
CONF_CHANNEL_CODE = "channel_code"
CONF_CAR_NO = "car_no"

# jslife 月卡详情接口
API_URL = "https://sytgate.jslife.com.cn/core-gateway/carddelay/v2/queryCardDetail"

DEFAULT_NAME = "停车月卡"
DEFAULT_SCAN_INTERVAL_MIN = 60  # 每小时刷新一次（剩余天数按天变化，无需更快）

# 移动端请求头，与捷停车 H5 一致（缺 Referer/UA 会被网关拒绝）
BASE_HEADERS = {
    "Content-Type": "application/json;charset=UTF-8",
    "Origin": "https://www.jslife.com.cn",
    "Accept": "application/json, text/plain, */*",
    "axiosSrc": "dataService",
    "User-Agent": (
        "Mozilla/5.0 (iPhone; CPU iPhone OS 12_5_7 like Mac OS X) "
        "AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148;JTC_IOS"
    ),
    "Accept-Language": "zh-cn",
}
