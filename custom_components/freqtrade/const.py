"""Constants for the Freqtrade integration."""
from typing import Final

DOMAIN: Final = "freqtrade"
DEFAULT_NAME: Final = "Freqtrade"
UPDATE_INTERVAL_SECONDS: Final = 300

PLATFORMS: Final[list[str]] = ["sensor", "binary_sensor", "switch", "button"]

CONF_BASE_URL: Final = "base_url"

DEFAULT_DAILY_DAYS: Final = 7
DEFAULT_WEEKLY_WEEKS: Final = 8
DEFAULT_MONTHLY_MONTHS: Final = 6

SERVICE_FORCE_ENTER: Final = "force_enter"
SERVICE_FORCE_EXIT: Final = "force_exit"

ATTR_TRADE_ID: Final = "trade_id"
ATTR_PAIR: Final = "pair"
ATTR_SIDE: Final = "side"
ATTR_PRICE: Final = "price"
ATTR_ORDERTYPE: Final = "ordertype"
ATTR_STAKE_AMOUNT: Final = "stake_amount"
ATTR_ENTRY_TAG: Final = "entry_tag"
ATTR_LEVERAGE: Final = "leverage"
ATTR_AMOUNT: Final = "amount"
