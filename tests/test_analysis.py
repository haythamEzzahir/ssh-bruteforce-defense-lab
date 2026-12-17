"""Analysis: flag suspicious IPs (many failures, or many usernames tried)."""
import pytest

from conftest import KEY

THRESHOLDS = {"SUSPICIOUS_FAILS": "4", "SUSPICIOUS_USERS": "3"}


@pytest.fixture
def lab(make_app):
    client, _ = make_app(**THRESHOLDS)

    def post(**event):
        res = client.post("/events", json=event, headers={"X-API-Key": KEY})
        assert res.status_code == 200, res.text

    return client, post


def test_ip_with_many_failures_is_flagged(lab):
    client, post = lab
    for second in range(4):
        post(type="failed_login", ip="100.64.0.12", username="utilisateur_faible",
             timestamp=f"2026-12-15T10:30:0{second}")
    assert client.get("/stats/suspicious").json() == [{
        "ip": "100.64.0.12",
        "failed": 4,
        "usernames": ["utilisateur_faible"],
        "first_seen": "2026-12-15T10:30:00",
        "last_seen": "2026-12-15T10:30:03",
        "banned": False,
        "reasons": ["many_failures"],
    }]


def test_ip_below_both_thresholds_is_not_flagged(lab):
    client, post = lab
    for user in ("alice", "bob", "alice"):
        post(type="failed_login", ip="100.64.0.50", username=user)
    assert client.get("/stats/suspicious").json() == []


def test_ip_trying_many_usernames_is_flagged(lab):
    client, post = lab
    for user in ("root", "admin", "utilisateur_faible"):
        post(type="failed_login", ip="100.64.0.12", username=user)
    flagged = client.get("/stats/suspicious").json()
    assert [(f["ip"], f["reasons"]) for f in flagged] == [("100.64.0.12", ["many_usernames"])]
    assert flagged[0]["usernames"] == ["admin", "root", "utilisateur_faible"]


def test_suspicious_shows_ban_state_and_worst_ip_first(lab):
    client, post = lab
    for user in ("a", "b", "c", "d", "e"):
        post(type="failed_login", ip="100.64.0.12", username=user)
    for _ in range(4):
        post(type="failed_login", ip="100.64.0.99", username="root")
    post(type="ban", ip="100.64.0.12")
    flagged = client.get("/stats/suspicious").json()
    assert [(f["ip"], f["banned"], f["reasons"]) for f in flagged] == [
        ("100.64.0.12", True, ["many_failures", "many_usernames"]),
        ("100.64.0.99", False, ["many_failures"]),
    ]


def test_crossing_threshold_alerts_once_per_ip(lab, capsys):
    client, post = lab
    for _ in range(3):
        post(type="failed_login", ip="100.64.0.12", username="utilisateur_faible")
    assert "suspicious" not in capsys.readouterr().out.lower()

    post(type="failed_login", ip="100.64.0.12", username="utilisateur_faible")
    out = capsys.readouterr().out
    assert "suspicious" in out.lower() and "100.64.0.12" in out

    for _ in range(5):
        post(type="failed_login", ip="100.64.0.12", username="utilisateur_faible")
    assert "suspicious" not in capsys.readouterr().out.lower()


def test_summary_gives_results_table_numbers(lab):
    client, post = lab
    post(type="failed_login", ip="100.64.0.12", username="u", timestamp="2026-12-15T10:30:00")
    post(type="failed_login", ip="100.64.0.12", username="u", timestamp="2026-12-15T10:30:20")
    post(type="failed_login", ip="100.64.0.99", username="u", timestamp="2026-12-15T10:31:05")
    post(type="lockout", ip="", username="u", timestamp="2026-12-15T10:31:06")
    post(type="ban", ip="100.64.0.12", timestamp="2026-12-15T10:31:07")
    assert client.get("/stats/summary").json() == {
        "failed_login": 3,
        "successful_login": 0,
        "lockout": 1,
        "ban": 1,
        "unban": 0,
        "attacker_ips": 2,
        "active_bans": 1,
        "first_failed": "2026-12-15T10:30:00",
        "last_failed": "2026-12-15T10:31:05",
        "attack_seconds": 65,
    }


def test_summary_of_empty_db(lab):
    client, _ = lab
    summary = client.get("/stats/summary").json()
    assert summary["failed_login"] == 0
    assert summary["first_failed"] is None and summary["attack_seconds"] is None
