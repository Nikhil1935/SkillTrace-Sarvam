"""Every test is local, even on a machine configured for live Sarvam."""

import socket

import pytest


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    def disallow_network(*args, **kwargs):
        pytest.fail("Unexpected network request")

    monkeypatch.delenv("SARVAM_API_KEY", raising=False)
    monkeypatch.delenv("SARVAM_MODEL", raising=False)
    monkeypatch.setattr("dotenv.load_dotenv", lambda *args, **kwargs: False)
    monkeypatch.setattr(socket.socket, "connect", disallow_network)
