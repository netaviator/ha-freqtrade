"""Tests for custom_components.freqtrade.client."""
import aiohttp
import pytest
from aioresponses import aioresponses

from custom_components.freqtrade.client import (
    CannotConnect,
    FreqtradeApiError,
    FreqtradeClient,
    InvalidAuth,
)

BASE_URL = "http://freqtrade.local:8080"


@pytest.fixture
async def session():
    async with aiohttp.ClientSession() as sess:
        yield sess


async def test_login_success_stores_tokens(session):
    client = FreqtradeClient(session, BASE_URL, "user", "pass")
    with aioresponses() as mocked:
        mocked.post(
            f"{BASE_URL}/api/v1/token/login",
            payload={"access_token": "access-1", "refresh_token": "refresh-1"},
        )
        await client.async_login()

    assert client._access_token == "access-1"
    assert client._refresh_token == "refresh-1"


async def test_login_401_raises_invalid_auth(session):
    client = FreqtradeClient(session, BASE_URL, "user", "wrong-pass")
    with aioresponses() as mocked:
        mocked.post(f"{BASE_URL}/api/v1/token/login", status=401)
        with pytest.raises(InvalidAuth):
            await client.async_login()


async def test_login_sends_basic_auth(session):
    client = FreqtradeClient(session, BASE_URL, "user", "pass")
    with aioresponses() as mocked:
        mocked.post(
            f"{BASE_URL}/api/v1/token/login",
            payload={"access_token": "access-1", "refresh_token": "refresh-1"},
        )
        await client.async_login()
        (calls,) = mocked.requests.values()
        auth = calls[0].kwargs["auth"]
    assert isinstance(auth, aiohttp.BasicAuth)
    assert auth.login == "user"
    assert auth.password == "pass"


async def test_login_missing_tokens_raises_invalid_auth(session):
    client = FreqtradeClient(session, BASE_URL, "user", "pass")
    with aioresponses() as mocked:
        mocked.post(f"{BASE_URL}/api/v1/token/login", payload={"unexpected": "shape"})
        with pytest.raises(InvalidAuth):
            await client.async_login()


async def test_request_401_then_refresh_succeeds_and_retries(session):
    client = FreqtradeClient(session, BASE_URL, "user", "pass")
    client._access_token = "stale-access"
    client._refresh_token = "refresh-1"
    with aioresponses() as mocked:
        mocked.get(f"{BASE_URL}/api/v1/ping-ish", status=401)
        mocked.post(
            f"{BASE_URL}/api/v1/token/refresh",
            payload={"access_token": "fresh-access"},
        )
        mocked.get(f"{BASE_URL}/api/v1/ping-ish", payload={"ok": True})

        result = await client._async_request("GET", "/api/v1/ping-ish")

    assert result == {"ok": True}
    assert client._access_token == "fresh-access"


async def test_request_refresh_401_then_relogin_succeeds_and_retries(session):
    client = FreqtradeClient(session, BASE_URL, "user", "pass")
    client._access_token = "stale-access"
    client._refresh_token = "stale-refresh"
    with aioresponses() as mocked:
        mocked.get(f"{BASE_URL}/api/v1/ping-ish", status=401)
        mocked.post(f"{BASE_URL}/api/v1/token/refresh", status=401)
        mocked.post(
            f"{BASE_URL}/api/v1/token/login",
            payload={"access_token": "relogin-access", "refresh_token": "relogin-refresh"},
        )
        mocked.get(f"{BASE_URL}/api/v1/ping-ish", payload={"ok": True})

        result = await client._async_request("GET", "/api/v1/ping-ish")

    assert result == {"ok": True}
    assert client._access_token == "relogin-access"


async def test_request_relogin_failure_raises_invalid_auth(session):
    client = FreqtradeClient(session, BASE_URL, "user", "pass")
    client._access_token = "stale-access"
    client._refresh_token = "stale-refresh"
    with aioresponses() as mocked:
        mocked.get(f"{BASE_URL}/api/v1/ping-ish", status=401)
        mocked.post(f"{BASE_URL}/api/v1/token/refresh", status=401)
        mocked.post(f"{BASE_URL}/api/v1/token/login", status=401)

        with pytest.raises(InvalidAuth):
            await client._async_request("GET", "/api/v1/ping-ish")


async def test_request_retry_still_401_raises_invalid_auth(session):
    client = FreqtradeClient(session, BASE_URL, "user", "pass")
    client._access_token = "stale-access"
    client._refresh_token = "refresh-1"
    with aioresponses() as mocked:
        mocked.get(f"{BASE_URL}/api/v1/ping-ish", status=401)
        mocked.post(
            f"{BASE_URL}/api/v1/token/refresh",
            payload={"access_token": "fresh-access"},
        )
        mocked.get(f"{BASE_URL}/api/v1/ping-ish", status=401)

        with pytest.raises(InvalidAuth):
            await client._async_request("GET", "/api/v1/ping-ish")


async def test_request_logs_in_first_when_no_token_yet(session):
    client = FreqtradeClient(session, BASE_URL, "user", "pass")
    with aioresponses() as mocked:
        mocked.post(
            f"{BASE_URL}/api/v1/token/login",
            payload={"access_token": "access-1", "refresh_token": "refresh-1"},
        )
        mocked.get(f"{BASE_URL}/api/v1/ping-ish", payload={"ok": True})

        result = await client._async_request("GET", "/api/v1/ping-ish")

    assert result == {"ok": True}


async def test_authenticated_request_sends_bearer_token(session):
    client = await _logged_in_client(session)
    with aioresponses() as mocked:
        mocked.get(f"{BASE_URL}/api/v1/ping-ish", payload={"ok": True})
        await client._async_request("GET", "/api/v1/ping-ish")
        (calls,) = mocked.requests.values()
        headers = calls[0].kwargs["headers"]
    assert headers["Authorization"] == "Bearer access-1"


async def test_ping_success(session):
    client = FreqtradeClient(session, BASE_URL, "user", "pass")
    with aioresponses() as mocked:
        mocked.get(f"{BASE_URL}/api/v1/ping", payload={"status": "pong"})
        await client.async_ping()  # must not raise


async def test_ping_network_error_raises_cannot_connect(session):
    client = FreqtradeClient(session, BASE_URL, "user", "pass")
    with aioresponses() as mocked:
        mocked.get(f"{BASE_URL}/api/v1/ping", exception=aiohttp.ClientConnectionError())
        with pytest.raises(CannotConnect):
            await client.async_ping()


async def test_request_4xx_raises_freqtrade_api_error_with_detail(session):
    client = await _logged_in_client(session)
    with aioresponses() as mocked:
        mocked.get(
            f"{BASE_URL}/api/v1/ping-ish", status=400, payload={"detail": "Bad pair"}
        )
        with pytest.raises(FreqtradeApiError) as exc_info:
            await client._async_request("GET", "/api/v1/ping-ish")
    assert "Bad pair" in str(exc_info.value)


async def test_request_5xx_raises_cannot_connect(session):
    client = await _logged_in_client(session)
    with aioresponses() as mocked:
        mocked.get(f"{BASE_URL}/api/v1/ping-ish", status=502)
        with pytest.raises(CannotConnect):
            await client._async_request("GET", "/api/v1/ping-ish")


async def test_request_timeout_raises_cannot_connect(session):
    client = await _logged_in_client(session)
    with aioresponses() as mocked:
        mocked.get(f"{BASE_URL}/api/v1/ping-ish", exception=TimeoutError())
        with pytest.raises(CannotConnect):
            await client._async_request("GET", "/api/v1/ping-ish")


from custom_components.freqtrade.models import OpenTrade, PeriodProfit


async def _logged_in_client(session) -> FreqtradeClient:
    client = FreqtradeClient(session, BASE_URL, "user", "pass")
    client._access_token = "access-1"
    client._refresh_token = "refresh-1"
    return client


async def test_get_show_config_returns_raw_dict(session):
    client = await _logged_in_client(session)
    with aioresponses() as mocked:
        mocked.get(
            f"{BASE_URL}/api/v1/show_config",
            payload={"state": "running", "dry_run": True},
        )
        result = await client.async_get_show_config()
    assert result == {"state": "running", "dry_run": True}


async def test_get_status_parses_open_trades(session):
    client = await _logged_in_client(session)
    with aioresponses() as mocked:
        mocked.get(
            f"{BASE_URL}/api/v1/status",
            payload=[
                {
                    "trade_id": 7,
                    "pair": "BTC/USDT",
                    "profit_pct": 0.01,
                    "profit_abs": 5.0,
                    "stake_amount": 100.0,
                    "open_date": "2026-08-27T12:00:00Z",
                }
            ],
        )
        result = await client.async_get_status()
    assert result == [
        OpenTrade(
            trade_id=7,
            pair="BTC/USDT",
            profit_pct=0.01,
            profit_abs=5.0,
            stake_amount=100.0,
            open_date="2026-08-27T12:00:00Z",
        )
    ]


async def test_get_status_defensively_defaults_missing_fields(session):
    client = await _logged_in_client(session)
    with aioresponses() as mocked:
        mocked.get(f"{BASE_URL}/api/v1/status", payload=[{"pair": "ETH/USDT"}])
        result = await client.async_get_status()
    assert result == [
        OpenTrade(
            trade_id=0,
            pair="ETH/USDT",
            profit_pct=0.0,
            profit_abs=0.0,
            stake_amount=0.0,
            open_date="",
        )
    ]


async def test_get_status_non_list_response_raises_cannot_connect(session):
    client = await _logged_in_client(session)
    with aioresponses() as mocked:
        mocked.get(f"{BASE_URL}/api/v1/status", payload={"unexpected": "shape"})
        with pytest.raises(CannotConnect):
            await client.async_get_status()


async def test_get_profit_returns_raw_dict(session):
    client = await _logged_in_client(session)
    with aioresponses() as mocked:
        mocked.get(f"{BASE_URL}/api/v1/profit", payload={"profit_closed_coin": 1.2})
        result = await client.async_get_profit()
    assert result == {"profit_closed_coin": 1.2}


async def test_get_balance_returns_raw_dict(session):
    client = await _logged_in_client(session)
    with aioresponses() as mocked:
        mocked.get(f"{BASE_URL}/api/v1/balance", payload={"total": 500.0})
        result = await client.async_get_balance()
    assert result == {"total": 500.0}


async def test_get_daily_parses_periods_with_default_timescale(session):
    client = await _logged_in_client(session)
    with aioresponses() as mocked:
        mocked.get(
            f"{BASE_URL}/api/v1/daily?timescale=7",
            payload={
                "data": [
                    {
                        "date": "2026-08-27",
                        "abs_profit": 10.0,
                        "rel_profit": 0.03,
                        "trade_count": 2,
                    }
                ]
            },
        )
        result = await client.async_get_daily()
    assert result == [
        PeriodProfit(date="2026-08-27", profit_abs=10.0, profit_pct=0.03, trade_count=2)
    ]


async def test_get_weekly_uses_custom_timescale(session):
    client = await _logged_in_client(session)
    with aioresponses() as mocked:
        mocked.get(f"{BASE_URL}/api/v1/weekly?timescale=4", payload={"data": []})
        result = await client.async_get_weekly(weeks=4)
    assert result == []


async def test_get_monthly_uses_default_timescale(session):
    client = await _logged_in_client(session)
    with aioresponses() as mocked:
        mocked.get(f"{BASE_URL}/api/v1/monthly?timescale=6", payload={"data": []})
        result = await client.async_get_monthly()
    assert result == []


async def test_async_start_posts_start(session):
    client = await _logged_in_client(session)
    with aioresponses() as mocked:
        mocked.post(f"{BASE_URL}/api/v1/start", payload={"status": "started"})
        await client.async_start()


async def test_async_stop_posts_stop(session):
    client = await _logged_in_client(session)
    with aioresponses() as mocked:
        mocked.post(f"{BASE_URL}/api/v1/stop", payload={"status": "stopped"})
        await client.async_stop()


async def test_async_pause_posts_pause(session):
    client = await _logged_in_client(session)
    with aioresponses() as mocked:
        mocked.post(f"{BASE_URL}/api/v1/pause", payload={"status": "paused"})
        await client.async_pause()


async def test_async_stop_buy_posts_stopbuy(session):
    client = await _logged_in_client(session)
    with aioresponses() as mocked:
        mocked.post(f"{BASE_URL}/api/v1/stopbuy", payload={"status": "ok"})
        await client.async_stop_buy()


async def test_async_reload_config_posts_reload_config(session):
    client = await _logged_in_client(session)
    with aioresponses() as mocked:
        mocked.post(f"{BASE_URL}/api/v1/reload_config", payload={"status": "ok"})
        await client.async_reload_config()


def _sole_request_json(mocked: aioresponses) -> dict:
    """Return the JSON body of the one request aioresponses recorded.

    Avoids depending on aioresponses' internal URL-normalization key format
    (mocked.requests is keyed by (method, normalized-url), and only one
    request is mocked per test here, so grabbing the sole recorded call is
    both sufficient and independent of that internal format).
    """
    (calls,) = mocked.requests.values()
    return calls[0].kwargs["json"]


async def test_async_force_enter_sends_required_and_optional_fields(session):
    client = await _logged_in_client(session)
    with aioresponses() as mocked:
        mocked.post(f"{BASE_URL}/api/v1/forceenter", payload={"status": "ok"})
        result = await client.async_force_enter("BTC/USDT", side="long", stakeamount=50)

        assert _sole_request_json(mocked) == {
            "pair": "BTC/USDT",
            "side": "long",
            "stakeamount": 50,
        }
    assert result == {"status": "ok"}


async def test_async_force_exit_defaults_to_all(session):
    client = await _logged_in_client(session)
    with aioresponses() as mocked:
        mocked.post(f"{BASE_URL}/api/v1/forceexit", payload={"status": "ok"})
        result = await client.async_force_exit()

        assert _sole_request_json(mocked) == {"tradeid": "all"}
    assert result == {"status": "ok"}


async def test_async_force_exit_with_tradeid_and_options(session):
    client = await _logged_in_client(session)
    with aioresponses() as mocked:
        mocked.post(f"{BASE_URL}/api/v1/forceexit", payload={"status": "ok"})
        await client.async_force_exit(trade_id=3, amount=25.0)

        assert _sole_request_json(mocked) == {"tradeid": 3, "amount": 25.0}
