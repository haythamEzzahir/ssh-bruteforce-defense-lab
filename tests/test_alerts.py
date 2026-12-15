"""Email alerts. SMTP is the only thing faked: it is the external network call."""
import smtplib
import threading

import pytest

from conftest import KEY

EMAIL_ENV = {
    "ALERT_EMAIL_FROM": "lab-sender@example.com",
    "ALERT_EMAIL_TO": "team@example.com",
    "ALERT_EMAIL_PASSWORD": "app-password",
}


class FakeSMTP:
    """Stands in for smtplib.SMTP_SSL and records what would have been sent."""

    def __init__(self):
        self.connections = []
        self.messages = []
        self.sent = threading.Event()
        self.release = threading.Event()
        self.release.set()  # set = don't block
        self.fail = False

    def __call__(self, host, port, *args, **kwargs):
        self.connections.append((host, port))
        return self

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def login(self, user, password):
        self.release.wait(timeout=5)
        if self.fail:
            raise smtplib.SMTPAuthenticationError(535, b"bad credentials")
        self.login_args = (user, password)

    def send_message(self, msg):
        self.messages.append(msg)
        self.sent.set()


@pytest.fixture
def smtp(monkeypatch):
    fake = FakeSMTP()
    monkeypatch.setattr(smtplib, "SMTP_SSL", fake)
    yield fake
    fake.release.set()
    for t in threading.enumerate():  # let background senders finish inside this test
        if t is not threading.current_thread() and t.daemon:
            t.join(timeout=5)


def send(client, **event):
    return client.post("/events", json=event, headers={"X-API-Key": KEY})


def test_ban_sends_email_to_configured_address(make_app, smtp):
    client, _ = make_app(**EMAIL_ENV)
    send(client, type="ban", ip="100.64.0.12", timestamp="2026-12-15T10:32:05",
         host="target-server")
    assert smtp.sent.wait(timeout=2)
    msg = smtp.messages[0]
    assert msg["To"] == "team@example.com"
    assert smtp.login_args == ("lab-sender@example.com", "app-password")
    assert "100.64.0.12" in msg["Subject"] + msg.get_payload()


def test_ban_email_reports_failed_attempts_of_that_ip(make_app, smtp):
    client, _ = make_app(**EMAIL_ENV)
    for user in ("utilisateur_faible", "root", "admin"):
        send(client, type="failed_login", ip="100.64.0.12", username=user)
    send(client, type="failed_login", ip="100.64.0.99", username="x")
    send(client, type="ban", ip="100.64.0.12")
    assert smtp.sent.wait(timeout=2)
    body = smtp.messages[-1].get_payload()
    assert "Failed logins from this IP: 3" in body
    assert "admin, root, utilisateur_faible" in body


def test_no_email_without_credentials_but_event_kept(make_app, smtp, capsys):
    client, _ = make_app()
    assert send(client, type="ban", ip="100.64.0.12").status_code == 200
    assert smtp.connections == []
    assert "100.64.0.12" in capsys.readouterr().out
    assert client.get("/stats/banned").json()[0]["ip"] == "100.64.0.12"


def test_smtp_failure_does_not_lose_the_event(make_app, smtp):
    client, _ = make_app(**EMAIL_ENV)
    smtp.fail = True
    assert send(client, type="ban", ip="100.64.0.12").status_code == 200
    assert client.get("/stats/banned").json()[0]["ip"] == "100.64.0.12"


def test_slow_smtp_does_not_delay_the_response(make_app, smtp):
    # P1's send_event.py and event_shipper.py give up after 3 s.
    client, _ = make_app(**EMAIL_ENV)
    smtp.release.clear()  # SMTP login hangs until we release it
    result = {}
    worker = threading.Thread(
        target=lambda: result.update(res=send(client, type="ban", ip="100.64.0.12")))
    worker.start()
    worker.join(timeout=1.5)
    try:
        assert not worker.is_alive(), "POST /events waited for the SMTP server"
        assert result["res"].status_code == 200
    finally:
        smtp.release.set()
        worker.join(timeout=5)
