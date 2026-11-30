"""Device registry API: listing, lookup, adding devices and input validation."""

import pytest

NEW_DEVICE = {"id": "mon-5e-01", "name": "5 East Bed 1 Monitor", "type": "patient_monitor", "unit": "5 East"}


def test_health_endpoint_reports_ok(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_sample_fleet_is_loaded(client):
    devices = client.get("/devices").json()
    assert len(devices) == 8
    assert {d["type"] for d in devices} == {"patient_monitor", "infusion_pump", "nurse_call", "bed_sensor"}


def test_new_devices_start_with_unknown_status(client):
    device = client.get("/devices/mon-4w-01").json()
    assert device["status"] == "unknown"
    assert device["last_seen"] is None


def test_filter_devices_by_unit(client):
    devices = client.get("/devices", params={"unit": "ICU"}).json()
    assert devices, "expected ICU devices in the sample fleet"
    assert all(d["unit"] == "ICU" for d in devices)


def test_unknown_device_returns_404(client):
    response = client.get("/devices/does-not-exist")
    assert response.status_code == 404


def test_add_device(client):
    response = client.post("/devices", json=NEW_DEVICE)
    assert response.status_code == 201
    assert response.json()["driver"] == "simulated"
    assert client.get("/devices/mon-5e-01").status_code == 200


def test_add_duplicate_device_returns_409(client):
    response = client.post("/devices", json={**NEW_DEVICE, "id": "mon-4w-01"})
    assert response.status_code == 409


@pytest.mark.parametrize(
    "bad_field",
    [
        {"type": "toaster"},  # not a known device type
        {"id": ""},  # empty id
        {"id": "has spaces"},  # id with characters outside the allowed set
        {"name": ""},  # empty name
    ],
)
def test_invalid_device_is_rejected(client, bad_field):
    response = client.post("/devices", json={**NEW_DEVICE, **bad_field})
    assert response.status_code == 422


def test_only_simulated_driver_is_accepted_for_now(client):
    """Real drivers are designed for but not enabled. Update this test when they are."""
    response = client.post("/devices", json={**NEW_DEVICE, "driver": "hl7"})
    assert response.status_code == 422


def test_fhir_view_has_device_resource_shape(client, poll):
    poll()
    fhir = client.get("/devices/mon-icu-01/fhir").json()
    assert fhir["resourceType"] == "Device"
    assert fhir["id"] == "mon-icu-01"
    assert fhir["status"] == "active"
    assert fhir["location"]["display"] == "ICU"
    assert fhir["identifier"][0]["value"] == "mon-icu-01"
