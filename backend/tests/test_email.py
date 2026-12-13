import smtplib

from app.core.config import settings
from app.services import email_service
from tests.conftest import register

API = "/api/v1"


def test_reset_email_sent_only_for_existing_user(client, monkeypatch):
    sent = []
    monkeypatch.setattr(settings, "SMTP_HOST", "smtp.example.org")
    monkeypatch.setattr(settings, "SMTP_USER", "u")
    monkeypatch.setattr(settings, "SMTP_PASSWORD", "p")
    monkeypatch.setattr(email_service, "send_password_reset", lambda to, name, link: sent.append((to, link)) or True)
    register(client, "me@a.com")
    a = client.post(f"{API}/auth/forgot-password", json={"email": "me@a.com"})
    b = client.post(f"{API}/auth/forgot-password", json={"email": "ghost@a.com"})
    assert a.json() == b.json() and a.status_code == b.status_code == 200
    assert len(sent) == 1 and sent[0][0] == "me@a.com" and "/reset-password?token=" in sent[0][1]
    token = sent[0][1].split("token=")[1]
    assert client.post(f"{API}/auth/reset-password", json={"token": token, "new_password": "BrandNew123"}).status_code == 200


def test_smtp_starttls_login_and_message(monkeypatch):
    calls = []

    class FakeSMTP:
        def __init__(self, host, port, timeout=None): calls.append(("connect", host, port))
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def starttls(self, context=None): calls.append("starttls")
        def login(self, u, p): calls.append(("login", u))
        def send_message(self, m): calls.append(("send", m["To"], m["Subject"], m.get_body(("plain",)).get_content()))

    monkeypatch.setattr(smtplib, "SMTP", FakeSMTP)
    monkeypatch.setattr(settings, "SMTP_HOST", "smtp.gmail.com")
    monkeypatch.setattr(settings, "SMTP_USER", "me@gmail.com")
    monkeypatch.setattr(settings, "SMTP_PASSWORD", "apppass")
    assert email_service.send_password_reset("x@y.com", "Asha", "https://app/reset?token=T") is True
    assert calls[0] == ("connect", "smtp.gmail.com", 587) and calls[1] == "starttls" and calls[2] == ("login", "me@gmail.com")
    assert calls[3][1] == "x@y.com" and "https://app/reset?token=T" in calls[3][3]


def test_send_failure_never_raises(monkeypatch):
    def boom(*a, **k): raise OSError("network down")
    monkeypatch.setattr(smtplib, "SMTP", boom)
    monkeypatch.setattr(settings, "SMTP_HOST", "h"); monkeypatch.setattr(settings, "SMTP_USER", "u"); monkeypatch.setattr(settings, "SMTP_PASSWORD", "p")
    assert email_service.send_email("a@b.com", "s", "t") is False


def test_not_configured_returns_false(monkeypatch):
    monkeypatch.setattr(settings, "SMTP_HOST", "")
    assert email_service.send_email("a@b.com", "s", "t") is False
