"""REST API client for one Freqtrade bot."""
from __future__ import annotations

from typing import Any

import aiohttp

from .models import OpenTrade, PeriodProfit

DEFAULT_TIMEOUT = aiohttp.ClientTimeout(total=10)


class FreqtradeApiError(Exception):
    """Base error for all Freqtrade API failures."""


class InvalidAuth(FreqtradeApiError):
    """Credentials were rejected, or every reauth attempt failed."""


class CannotConnect(FreqtradeApiError):
    """The Freqtrade instance could not be reached, or returned a server error."""


class FreqtradeClient:
    """Thin async client for one Freqtrade bot's REST API."""

    def __init__(
        self,
        session: aiohttp.ClientSession,
        base_url: str,
        username: str,
        password: str,
    ) -> None:
        self._session = session
        self._base_url = base_url.rstrip("/")
        self._username = username
        self._password = password
        self._access_token: str | None = None
        self._refresh_token: str | None = None

    async def async_login(self) -> None:
        """Log in with HTTP Basic Auth and store the access/refresh token pair."""
        try:
            async with self._session.post(
                f"{self._base_url}/api/v1/token/login",
                auth=aiohttp.BasicAuth(self._username, self._password),
                timeout=DEFAULT_TIMEOUT,
            ) as response:
                if response.status == 401:
                    raise InvalidAuth("Invalid Freqtrade username or password")
                if response.status != 200:
                    raise CannotConnect(
                        f"Freqtrade login failed with status {response.status}"
                    )
                payload = await response.json()
        except (aiohttp.ClientError, TimeoutError) as err:
            raise CannotConnect(f"Cannot connect to Freqtrade: {err}") from err

        access_token = payload.get("access_token") if isinstance(payload, dict) else None
        refresh_token = payload.get("refresh_token") if isinstance(payload, dict) else None
        if not access_token or not refresh_token:
            raise InvalidAuth(
                "Freqtrade login response is missing access_token/refresh_token"
            )
        self._access_token = access_token
        self._refresh_token = refresh_token

    async def _async_refresh(self) -> None:
        """Exchange the refresh token for a new access token."""
        try:
            async with self._session.post(
                f"{self._base_url}/api/v1/token/refresh",
                headers={"Authorization": f"Bearer {self._refresh_token}"},
                timeout=DEFAULT_TIMEOUT,
            ) as response:
                if response.status == 401:
                    raise InvalidAuth("Freqtrade rejected the refresh token")
                if response.status != 200:
                    raise CannotConnect(
                        f"Freqtrade token refresh failed with status {response.status}"
                    )
                payload = await response.json()
        except (aiohttp.ClientError, TimeoutError) as err:
            raise CannotConnect(f"Cannot connect to Freqtrade: {err}") from err

        access_token = payload.get("access_token") if isinstance(payload, dict) else None
        if not access_token:
            raise InvalidAuth("Freqtrade refresh response is missing access_token")
        self._access_token = access_token

    async def _async_send(self, method: str, path: str, **kwargs: Any) -> tuple[int, Any]:
        """Send one authenticated request; return (status, json-or-None)."""
        try:
            async with self._session.request(
                method,
                f"{self._base_url}{path}",
                headers={"Authorization": f"Bearer {self._access_token}"},
                timeout=DEFAULT_TIMEOUT,
                **kwargs,
            ) as response:
                status = response.status
                try:
                    payload = await response.json()
                except (aiohttp.ContentTypeError, ValueError):
                    payload = None
                return status, payload
        except (aiohttp.ClientError, TimeoutError) as err:
            raise CannotConnect(f"Cannot connect to Freqtrade: {err}") from err

    def _raise_for_status(self, status: int, method: str, path: str, payload: Any) -> None:
        if status < 400:
            return
        detail = None
        if isinstance(payload, dict):
            detail = payload.get("detail") or payload.get("error") or payload.get("message")
        suffix = f": {detail}" if detail else ""
        message = f"Freqtrade request {method} {path} failed with status {status}{suffix}"
        if status >= 500:
            raise CannotConnect(message)
        raise FreqtradeApiError(message)

    async def _async_request(self, method: str, path: str, **kwargs: Any) -> Any:
        """Make one authenticated call, transparently handling 401s.

        On a 401: try a token refresh and retry once. If the refresh itself
        401s, fall back to a full relogin and retry once more. If that retry
        also 401s, give up with InvalidAuth.
        """
        if self._access_token is None:
            await self.async_login()

        status, payload = await self._async_send(method, path, **kwargs)
        if status != 401:
            self._raise_for_status(status, method, path, payload)
            return payload

        try:
            await self._async_refresh()
        except InvalidAuth:
            await self.async_login()

        status, payload = await self._async_send(method, path, **kwargs)
        if status == 401:
            raise InvalidAuth("Freqtrade rejected credentials after refresh/relogin")
        self._raise_for_status(status, method, path, payload)
        return payload

    async def async_ping(self) -> None:
        """Check reachability. /ping requires no auth, so this bypasses tokens."""
        try:
            async with self._session.get(
                f"{self._base_url}/api/v1/ping", timeout=DEFAULT_TIMEOUT
            ) as response:
                if response.status != 200:
                    raise CannotConnect(
                        f"Freqtrade ping failed with status {response.status}"
                    )
        except (aiohttp.ClientError, TimeoutError) as err:
            raise CannotConnect(f"Cannot connect to Freqtrade: {err}") from err

    async def async_get_show_config(self) -> dict[str, Any]:
        return await self._async_request("GET", "/api/v1/show_config")

    async def async_get_status(self) -> list[OpenTrade]:
        raw_trades = await self._async_request("GET", "/api/v1/status")
        if not isinstance(raw_trades, list):
            raise CannotConnect(
                f"Unexpected /status response shape: {type(raw_trades).__name__}"
            )
        return [self._parse_open_trade(trade) for trade in raw_trades]

    @staticmethod
    def _parse_open_trade(raw: dict[str, Any]) -> OpenTrade:
        return OpenTrade(
            trade_id=int(raw.get("trade_id") or 0),
            pair=str(raw.get("pair") or ""),
            profit_pct=float(raw.get("profit_pct") or 0.0),
            profit_abs=float(raw.get("profit_abs") or 0.0),
            stake_amount=float(raw.get("stake_amount") or 0.0),
            open_date=str(raw.get("open_date") or ""),
        )

    async def async_get_profit(self) -> dict[str, Any]:
        return await self._async_request("GET", "/api/v1/profit")

    async def async_get_balance(self) -> dict[str, Any]:
        return await self._async_request("GET", "/api/v1/balance")

    async def async_get_daily(self, days: int = 7) -> list[PeriodProfit]:
        return await self._async_get_period("/api/v1/daily", days)

    async def async_get_weekly(self, weeks: int = 8) -> list[PeriodProfit]:
        return await self._async_get_period("/api/v1/weekly", weeks)

    async def async_get_monthly(self, months: int = 6) -> list[PeriodProfit]:
        return await self._async_get_period("/api/v1/monthly", months)

    async def _async_get_period(self, path: str, timescale: int) -> list[PeriodProfit]:
        raw = await self._async_request(
            "GET", path, params={"timescale": timescale}
        )
        if not isinstance(raw, dict):
            raise CannotConnect(
                f"Unexpected {path} response shape: {type(raw).__name__}"
            )
        return [self._parse_period_profit(entry) for entry in raw.get("data", [])]

    @staticmethod
    def _parse_period_profit(raw: dict[str, Any]) -> PeriodProfit:
        # Field names (abs_profit/rel_profit vs. profit_abs/profit_pct) are
        # not confirmed against a live instance yet; both variants are
        # accepted defensively until verified during manual testing.
        return PeriodProfit(
            date=raw.get("date", ""),
            profit_abs=float(raw.get("abs_profit") or raw.get("profit_abs") or 0.0),
            profit_pct=float(raw.get("rel_profit") or raw.get("profit_pct") or 0.0),
            trade_count=int(raw.get("trade_count") or 0),
        )

    async def async_start(self) -> None:
        await self._async_request("POST", "/api/v1/start")

    async def async_stop(self) -> None:
        await self._async_request("POST", "/api/v1/stop")

    async def async_pause(self) -> None:
        await self._async_request("POST", "/api/v1/pause")

    async def async_stop_buy(self) -> None:
        await self._async_request("POST", "/api/v1/stopbuy")

    async def async_reload_config(self) -> None:
        await self._async_request("POST", "/api/v1/reload_config")

    async def async_force_enter(self, pair: str, **kwargs: Any) -> dict[str, Any]:
        body = {"pair": pair, **{k: v for k, v in kwargs.items() if v is not None}}
        return await self._async_request("POST", "/api/v1/forceenter", json=body)

    async def async_force_exit(
        self, trade_id: int | str = "all", **kwargs: Any
    ) -> dict[str, Any]:
        body = {"tradeid": trade_id, **{k: v for k, v in kwargs.items() if v is not None}}
        return await self._async_request("POST", "/api/v1/forceexit", json=body)
