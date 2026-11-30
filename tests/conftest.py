"""Shared pytest fixtures.

Every test gets a fresh fleet, a fake clock and its own temporary data folder,
so tests never depend on each other or on the real time.
"""

from __future__ import annotations

import importlib.util
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from edgefleet.api import create_app
from edgefleet.drivers import default_drivers
from edgefleet.fleet import FleetService
from edgefleet.store import LocalStore
from edgefleet.thresholds import DEFAULT_THRESHOLDS

# Browser tests need the optional "ui" extras. Skip that folder cleanly without them.
collect_ignore_glob = [] if importlib.util.find_spec("playwright") else ["ui/*"]


class FakeClock:
    """A clock tests control. Calling it returns 'now'; advance() moves time."""

    def __init__(self) -> None:
        self.now = datetime(2026, 1, 1, 8, 0, tzinfo=timezone.utc)

    def __call__(self) -> datetime:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += timedelta(seconds=seconds)


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock()


@pytest.fixture
def thresholds():
    return DEFAULT_THRESHOLDS


@pytest.fixture
def data_dir(tmp_path):
    return tmp_path / "local_data"


@pytest.fixture
def fleet(clock, data_dir) -> FleetService:
    return FleetService(drivers=default_drivers(), store=LocalStore(data_dir), clock=clock)


@pytest.fixture
def client(fleet) -> TestClient:
    return TestClient(create_app(fleet))


@pytest.fixture
def poll(client):
    """Run one poll cycle through the API and return the open alerts."""

    def _poll() -> list[dict]:
        response = client.post("/fleet/poll")
        assert response.status_code == 200
        return response.json()

    return _poll


def open_alert_kinds(alerts: list[dict], device_id: str) -> set[str]:
    return {a["kind"] for a in alerts if a["device_id"] == device_id}
