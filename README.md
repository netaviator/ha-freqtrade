# Freqtrade for Home Assistant

Report a self-hosted [Freqtrade](https://www.freqtrade.io) bot's status,
open trades, and performance as Home Assistant entities, and control the
bot (start/stop/pause, force-enter/force-exit trades, reload config) from
Home Assistant.

## Installation (HACS)

[![Open your Home Assistant instance and open this repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=netaviator&repository=ha-freqtrade&category=integration)

Click the button, then continue with step 3. To add the repository by hand
instead:

1. HACS → the three-dot menu → **Custom repositories**.
2. Add `https://github.com/netaviator/ha-freqtrade`, category **Integration**.
3. Install **Freqtrade**, then restart Home Assistant.
4. Settings → Devices & services → **Add integration** → search "Freqtrade".
5. Enter your bot's base URL (e.g. `http://192.168.1.50:8080`), the API
   username, and the API password from your `config.json`'s `api_server`
   section.

Each config entry is one bot; add the integration again for each additional
bot. Polling runs every 5 minutes and is not configurable in this version.

**Before you start:** Freqtrade's `api_server.listen_ip_address` defaults to
`127.0.0.1` (localhost-only) — if Home Assistant runs on a different host or
in a separate container, set it to `0.0.0.0` (or the bot's LAN address) in
your Freqtrade config first, or the integration will fail to connect with no
obvious reason why. Also note that a plain `http://` URL sends your
Freqtrade API password over the network unencrypted on every login —use
`https://` if your bot is reachable that way, or keep it on a trusted local
network.

## Entities

Per bot (one device per config entry):

| Entity | What it shows |
|---|---|
| `sensor.<bot>_state` | `running`/`stopped`/`paused`/`unknown`; attributes `dry_run`, `stake_currency`, `max_open_trades` |
| `sensor.<bot>_open_trades` | Count of open trades; attribute `trades` — full list |
| `sensor.<bot>_total_profit` | Total profit in the stake currency; attributes `profit_pct`, `profit_closed_coin`, `winrate` |
| `sensor.<bot>_balance` | Total balance in the stake currency; attribute `balance_per_currency` |
| `sensor.<bot>_daily_profit` | Most recent day's profit; attribute `history` |
| `sensor.<bot>_weekly_profit` | Most recent week's profit; attribute `history` |
| `sensor.<bot>_monthly_profit` | Most recent month's profit; attribute `history` |
| `binary_sensor.<bot>_running` | On when the bot's state is `running` |
| `switch.<bot>_trading` | On/off maps to `/start` / `/stop` |
| `switch.<bot>_paused` | On/off maps to `/pause` / `/start` |
| `button.<bot>_stop_buy` | Calls `/stopbuy` |
| `button.<bot>_reload_config` | Calls `/reload_config` |
| `button.<bot>_force_exit_all` | Force-closes every open trade |

## Services

Both services can only be called by Home Assistant administrators (and by
automations that are not started by a non-admin user). The switches and
buttons above follow Home Assistant's normal entity permissions.

- **`freqtrade.force_exit`** — `device_id` (required),
  `trade_id` (default `"all"`),
  `ordertype`, `amount`.
- **`freqtrade.force_enter`** — `device_id` and `pair` (required), `side`,
  `price`, `ordertype`, `stake_amount`, `entry_tag`, `leverage`.

## Dashboard

[`dashboards/freqtrade.yaml`](dashboards/freqtrade.yaml) is a ready-made
dashboard with overview tiles, a profit graph, tables of open trades and
daily, weekly and monthly profit, and the bot controls (each asks for
confirmation). It uses built-in cards only.

1. Find your bot's entity prefix: open the device under Settings → Devices &
   services → Freqtrade. For `sensor.my_bot_state` the prefix is `my_bot`.
2. Copy the file and replace every `YOUR_BOT` with that prefix.
3. Settings → Dashboards → **Add dashboard** → New dashboard from scratch.
4. Open it, then edit → three-dot menu → **Raw configuration editor**, paste
   and save.

## Manual verification checklist

Automated tests mock every HTTP call — none of them touch a real Freqtrade
instance. Before trusting a new version against your own bot (dry-run
recommended):

- [ ] Add the integration and confirm `sensor.<bot>_state` matches the bot's
      actual state.
- [ ] Confirm `sensor.<bot>_open_trades`'s `trades` attribute matches
      `/status` as shown in FreqUI or `freqtrade-client`.
- [ ] Confirm `sensor.<bot>_total_profit` and `sensor.<bot>_balance` match
      `/profit` and `/balance`.
- [ ] Confirm `sensor.<bot>_daily_profit` / `_weekly_profit` /
      `_monthly_profit` match `/daily`, `/weekly`, `/monthly`.
- [ ] Toggle `switch.<bot>_trading` off/on and confirm the bot actually
      stops/starts.
- [ ] Toggle `switch.<bot>_paused` on and confirm the bot stops opening new
      trades while letting existing ones close per their rules.
- [ ] Press `button.<bot>_stop_buy` and confirm no new trades open.
- [ ] Press `button.<bot>_reload_config` after editing the bot's config and
      confirm the change takes effect.
- [ ] Call `freqtrade.force_enter` with a test pair and confirm a trade
      opens.
- [ ] Call `freqtrade.force_exit` (a specific `trade_id`, then `"all"`) and
      confirm the expected trade(s) close.
- [ ] Trigger a reauth (change the bot's API password) and confirm Home
      Assistant prompts to re-enter it.

## Out of scope

No WebSocket/streaming updates (REST polling only), no per-feature
config-flow toggles, no backtesting/hyperopt/strategy editing, no credential
caching beyond Home Assistant's own config-entry storage (stored as JSON
under Home Assistant's `.storage/` directory, protected by filesystem
permissions — Home Assistant does not encrypt it at rest).

**Known limitations, accepted for this release:**
- No `asyncio.Lock` around token refresh — under concurrent polling, a
  token that expires mid-poll can trigger more refresh/login calls than
  strictly necessary (harmless waste against a self-hosted bot, not a
  correctness issue, since Freqtrade's refresh endpoint doesn't rotate or
  revoke prior tokens).

## Releasing

1. Set `version` in `custom_components/freqtrade/manifest.json` and merge
   that change into `master`.
2. Tag the merged commit and push the tag:
   `git tag v1.2.3 && git push origin v1.2.3`

The release workflow checks that the tag matches the manifest version, runs
the tests, hassfest and HACS validation, and then publishes a GitHub release
with generated notes. HACS offers that release as an update.
