import socket
import sys

import httpx
import pytest


@pytest.fixture
async def client(monkeypatch, anyio_backend, tmp_path):
    attempts = []

    def offline(*args, **kwargs):
        attempts.append("network")
        raise AssertionError("Unexpected outbound connection or DNS lookup")

    monkeypatch.setattr(socket, "getaddrinfo", offline)
    monkeypatch.setattr(socket, "create_connection", offline)
    monkeypatch.setattr(socket.socket, "connect", offline)
    monkeypatch.setattr(socket.socket, "connect_ex", offline)
    from app import jobs

    monkeypatch.setattr(jobs, "ROOT", tmp_path / "jobs")
    from app.main import app

    assert not app.debug
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://127.0.0.1",
            trust_env=False,
        ) as session,
    ):
        yield session
    assert not attempts
    assert {"boto3", "botocore"}.isdisjoint(sys.modules)
