# Backend API contract (P3 → P1, P2)

Base URL: `http://<P3_TAILSCALE_IP>:8000`. Interactive docs: `http://<P3_TAILSCALE_IP>:8000/docs`.

## Sending events (P1)

`POST /events` with header `X-API-Key: <shared secret>` and a JSON body:

```json
{
  "type": "failed_login",
  "ip": "100.64.0.12",
  "username": "utilisateur_faible",
  "timestamp": "2026-12-15T10:32:05",
  "host": "target-server"
}
```

| Field | Required | Rules |
|---|---|---|
| `type` | yes | one of `failed_login`, `successful_login`, `ban`, `unban`, `lockout` |
| `ip` | no | `""` is fine (lockouts have no IP) |
| `username` | no | `""` is fine (bans have no username) |
| `timestamp` | no | ISO 8601 (`2026-12-15T10:32:05`); the backend uses its own clock if it's missing |
| `host` | no | e.g. `target-server` |

| Response | Meaning |
|---|---|
| `200 {"ok": true}` | stored |
| `401 {"detail": "bad api key"}` | missing or wrong `X-API-Key` (checked first) |
| `422` | unknown `type` or timestamp that isn't ISO 8601 |

The backend replies at once. The ban email is sent in the background, so P1's 3 s timeout is never hit.

`event_shipper.py` and `send_event.py` already send this format. Test from the target with:

```bash
curl -X POST http://<P3_TAILSCALE_IP>:8000/events \
  -H "Content-Type: application/json" -H "X-API-Key: <shared secret>" \
  -d '{"type":"failed_login","ip":"1.2.3.4","username":"test"}'
```

## Reading stats (P2's dashboard)

No API key is needed to read. CORS is open, so the dashboard can be served from any origin.

| Endpoint | Response |
|---|---|
| `GET /stats/top-ips` | `[{"ip": "100.64.0.12", "count": 47}]`: failed logins per IP, highest first, top 10 |
| `GET /stats/attempts-over-time` | `[{"time": "2026-12-15T10:31", "count": 12}]`: failed logins per minute, oldest first |
| `GET /stats/banned` | `[{"ip": "100.64.0.12", "since": "2026-12-15T10:32:05"}]`: IPs whose latest ban/unban event is a ban |
| `GET /events/recent` | `[{"timestamp": "...", "type": "ban", "ip": "...", "username": ""}]`: last 30 events, newest first |

These four shapes are the ones in `dashboard/events.sample.json` and must not change.

## Analysis (extra, for the report and the demo)

`GET /stats/suspicious`: IPs with at least `SUSPICIOUS_FAILS` failed logins, or at least `SUSPICIOUS_USERS` different usernames tried, worst first:

```json
[{
  "ip": "100.64.0.12",
  "failed": 47,
  "usernames": ["admin", "root", "utilisateur_faible"],
  "first_seen": "2026-12-15T10:30:01",
  "last_seen": "2026-12-15T10:32:04",
  "banned": true,
  "reasons": ["many_failures", "many_usernames"]
}]
```

The first time an IP becomes suspicious, the backend sends one alert (email, or the console if email isn't set up). This matters most in Scenario A: the attack is detected even though nothing blocks it.

`GET /stats/summary`: the numbers for the results table (run one database per scenario):

```json
{
  "failed_login": 47, "successful_login": 1, "ban": 0, "unban": 0, "lockout": 0,
  "attacker_ips": 1, "active_bans": 0,
  "first_failed": "2026-12-15T10:30:01", "last_failed": "2026-12-15T10:32:04",
  "attack_seconds": 123
}
```

## Configuration (environment variables on P3's machine)

| Variable | Default | Purpose |
|---|---|---|
| `API_KEY` | `change-me` | shared secret, the same one P1 puts in `event-shipper.service` and `notify_backend.conf` |
| `EVENTS_DB` | `events.db` | SQLite file; use one per scenario (`events_A.db`, `events_B.db`) |
| `SUSPICIOUS_FAILS` | `5` | failed logins before an IP is flagged |
| `SUSPICIOUS_USERS` | `3` | different usernames before an IP is flagged |
| `ALERT_EMAIL_FROM` | (none) | Gmail address that sends alerts |
| `ALERT_EMAIL_PASSWORD` | (none) | Gmail **app password**, never the real password |
| `ALERT_EMAIL_TO` | `ALERT_EMAIL_FROM` | who receives alerts |

Without the three email variables, alerts are printed in the backend console instead.
