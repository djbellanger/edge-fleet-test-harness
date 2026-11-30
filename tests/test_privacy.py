"""Privacy guarantees: user devices stay local and the app never calls out."""

import json
import socket

from fastapi.testclient import TestClient

from edgefleet.api import create_app
from edgefleet.drivers import default_drivers
from edgefleet.fleet import FleetService
from edgefleet.store import LocalStore

MY_DEVICE = {"id": "my-pump-01", "name": "My Test Pump", "type": "infusion_pump", "unit": "Lab"}


def test_added_devices_are_saved_only_in_the_local_data_folder(client, data_dir):
    client.post("/devices", json=MY_DEVICE)
    saved = json.loads((data_dir / "my_devices.json").read_text())
    assert [d["id"] for d in saved] == ["my-pump-01"]


def test_sample_devices_are_never_written_to_the_user_file(client, data_dir):
    client.post("/devices", json=MY_DEVICE)
    saved = json.loads((data_dir / "my_devices.json").read_text())
    assert all(not d["id"].startswith(("mon-", "call-", "bed-")) for d in saved)


def test_user_devices_survive_a_restart(client, data_dir, clock):
    client.post("/devices", json=MY_DEVICE)
    restarted = FleetService(drivers=default_drivers(), store=LocalStore(data_dir), clock=clock)
    assert restarted.get_device("my-pump-01").name == "My Test Pump"


def test_app_works_with_all_outbound_network_blocked(monkeypatch, fleet):
    """If any code tried to phone home, this test would fail loudly."""

    def blocked(*args, **kwargs):
        raise AssertionError("Outbound network call attempted")

    monkeypatch.setattr(socket.socket, "connect", blocked)
    monkeypatch.setattr(socket, "create_connection", blocked)

    client = TestClient(create_app(fleet))
    client.post("/devices", json=MY_DEVICE)
    client.post("/sim/units/ICU/outage")
    assert client.post("/fleet/poll").status_code == 200
    assert client.get("/alerts").status_code == 200
