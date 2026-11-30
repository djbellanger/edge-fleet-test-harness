"""Fixtures for the Playwright UI tests.

A real browser needs a real web server, so each test starts the app on a free
local port in a background thread. The server shares this process's memory, so
tests can still use the fake clock to jump time forward.
"""

from __future__ import annotations

import os
import socket
import threading
import time

import pytest
import uvicorn

from edgefleet.api import create_app
from edgefleet.drivers import default_drivers
from edgefleet.fleet import FleetService
from edgefleet.store import LocalStore


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture
def ui_fleet(clock, data_dir) -> FleetService:
    return FleetService(drivers=default_drivers(), store=LocalStore(data_dir), clock=clock)


@pytest.fixture
def app_url(ui_fleet):
    """Start the app on 127.0.0.1 for one test, then shut it down."""
    port = _free_port()
    config = uvicorn.Config(create_app(ui_fleet), host="127.0.0.1", port=port, log_level="warning")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.monotonic() + 10
    while not server.started:
        if time.monotonic() > deadline:
            raise RuntimeError("Test server did not start")
        time.sleep(0.02)
    yield f"http://127.0.0.1:{port}"
    server.should_exit = True
    thread.join(timeout=5)


@pytest.fixture(scope="session")
def browser_type_launch_args(browser_type_launch_args):
    """Use a preinstalled Chromium if PW_CHROMIUM_PATH points to one."""
    path = os.environ.get("PW_CHROMIUM_PATH")
    return {**browser_type_launch_args, "executable_path": path} if path else browser_type_launch_args
