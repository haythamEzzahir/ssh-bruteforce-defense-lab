"""Backend contract: what P1 sends (POST /events) and what P2's dashboard reads."""
from conftest import KEY


# --- configuration ----------------------------------------------------------


def test_api_key_comes_from_env(make_app):
    client, _ = make_app(API_KEY="from-env")
    ok = client.post("/events", json={"type": "failed_login", "ip": "1.2.3.4"},
                     headers={"X-API-Key": "from-env"})
    assert ok.status_code == 200


def test_db_path_comes_from_env(make_app, tmp_path):
    client, _ = make_app(EVENTS_DB=str(tmp_path / "scenario_B.db"))
    client.post("/events", json={"type": "failed_login", "ip": "1.2.3.4"},
                headers={"X-API-Key": KEY})
    assert (tmp_path / "scenario_B.db").exists()


# --- POST /events (P1 -> backend) --------------------------------------------


def test_bad_api_key_is_rejected_and_nothing_stored(client):
    res = client.post("/events", json={"type": "failed_login", "ip": "1.2.3.4"},
                      headers={"X-API-Key": "wrong"})
    assert res.status_code == 401
    assert client.get("/events/recent").json() == []


def test_missing_api_key_is_rejected(client):
    res = client.post("/events", json={"type": "failed_login", "ip": "1.2.3.4"})
    assert res.status_code == 401


def test_event_from_shipper_is_stored_with_contract_fields(client, post):
    post(type="failed_login", ip="100.64.0.12", username="utilisateur_faible",
         timestamp="2026-12-15T10:32:05", host="target-server")
    assert client.get("/events/recent").json() == [
        {"timestamp": "2026-12-15T10:32:05", "type": "failed_login",
         "ip": "100.64.0.12", "username": "utilisateur_faible"},
    ]


def test_lockout_without_ip_is_accepted(client, post):
    # event_shipper.py sends lockouts with ip "" (pam_faillock logs no IP).
    post(type="lockout", ip="", username="utilisateur_faible",
         timestamp="2026-12-15T10:32:06", host="target-server")
    assert client.get("/events/recent").json()[0]["type"] == "lockout"


def test_unknown_event_type_is_rejected(client):
    res = client.post("/events", json={"type": "port_scan", "ip": "1.2.3.4"},
                      headers={"X-API-Key": KEY})
    assert res.status_code == 422
    assert client.get("/events/recent").json() == []


def test_non_iso_timestamp_is_rejected(client):
    # The chart groups by substr(timestamp, 1, 16): syslog-style times would break it.
    res = client.post("/events", json={"type": "failed_login", "ip": "1.2.3.4",
                                       "timestamp": "Dec 15 10:32:05"},
                      headers={"X-API-Key": KEY})
    assert res.status_code == 422


def test_bad_key_wins_over_bad_body(client):
    res = client.post("/events", json={"type": "port_scan"}, headers={"X-API-Key": "wrong"})
    assert res.status_code == 401


def test_null_fields_are_stored_as_empty(client, post):
    post(type="ban", ip="1.2.3.4", username=None, host=None)
    assert client.get("/events/recent").json()[0]["username"] == ""


def test_missing_timestamp_gets_server_time(client, post):
    post(type="failed_login", ip="1.2.3.4", username="test")
    ts = client.get("/events/recent").json()[0]["timestamp"]
    assert len(ts) == 19 and ts[10] == "T"  # e.g. 2026-12-15T10:32:05


# --- GET endpoints (backend -> P2 dashboard) ---------------------------------


def test_recent_is_newest_first(client, post):
    post(type="failed_login", ip="1.1.1.1", timestamp="2026-12-15T10:00:00")
    post(type="ban", ip="1.1.1.1", timestamp="2026-12-15T10:00:05")
    assert [e["type"] for e in client.get("/events/recent").json()] == ["ban", "failed_login"]


def test_top_ips_counts_only_failed_logins(client, post):
    for _ in range(3):
        post(type="failed_login", ip="100.64.0.12", username="a")
    post(type="failed_login", ip="100.64.0.99", username="a")
    post(type="ban", ip="100.64.0.99")
    post(type="successful_login", ip="100.64.0.99", username="a")
    assert client.get("/stats/top-ips").json() == [
        {"ip": "100.64.0.12", "count": 3},
        {"ip": "100.64.0.99", "count": 1},
    ]


def test_attempts_over_time_groups_by_minute(client, post):
    post(type="failed_login", ip="1.1.1.1", timestamp="2026-12-15T10:30:01")
    post(type="failed_login", ip="1.1.1.1", timestamp="2026-12-15T10:30:59")
    post(type="failed_login", ip="1.1.1.1", timestamp="2026-12-15T10:31:00")
    post(type="ban", ip="1.1.1.1", timestamp="2026-12-15T10:31:00")
    assert client.get("/stats/attempts-over-time").json() == [
        {"time": "2026-12-15T10:30", "count": 2},
        {"time": "2026-12-15T10:31", "count": 1},
    ]


def test_banned_lists_active_ban(client, post):
    post(type="ban", ip="100.64.0.12", timestamp="2026-12-15T10:32:05")
    assert client.get("/stats/banned").json() == [
        {"ip": "100.64.0.12", "since": "2026-12-15T10:32:05"},
    ]


def test_banned_drops_ip_after_unban(client, post):
    post(type="ban", ip="100.64.0.12", timestamp="2026-12-15T10:32:05")
    post(type="unban", ip="100.64.0.12", timestamp="2026-12-15T10:42:05")
    assert client.get("/stats/banned").json() == []


def test_reban_in_same_second_as_unban_is_still_banned(client, post):
    # fail2ban restart: unbans every IP on stop, re-bans them on start.
    post(type="ban", ip="100.64.0.12", timestamp="2026-12-15T10:32:05")
    post(type="unban", ip="100.64.0.12", timestamp="2026-12-15T10:35:00")
    post(type="ban", ip="100.64.0.12", timestamp="2026-12-15T10:35:00")
    assert client.get("/stats/banned").json() == [
        {"ip": "100.64.0.12", "since": "2026-12-15T10:35:00"},
    ]
