"""Heartbeats: devices that check in are online, devices that go quiet go offline."""

from conftest import open_alert_kinds


def test_first_poll_marks_reachable_devices_online(client, poll):
    poll()
    devices = client.get("/devices").json()
    assert all(d["status"] == "online" for d in devices)
    assert all(d["last_seen"] is not None for d in devices)


def test_device_stays_online_right_up_to_the_timeout(client, poll, clock, thresholds):
    poll()
    client.post("/sim/devices/mon-4w-01", json={"reachable": False})
    clock.advance(thresholds.heartbeat_timeout_s)  # exactly at the limit: still online
    alerts = poll()
    assert client.get("/devices/mon-4w-01").json()["status"] == "online"
    assert "offline" not in open_alert_kinds(alerts, "mon-4w-01")


def test_device_goes_offline_just_past_the_timeout(client, poll, clock, thresholds):
    poll()
    client.post("/sim/devices/mon-4w-01", json={"reachable": False})
    clock.advance(thresholds.heartbeat_timeout_s + 1)
    alerts = poll()
    assert client.get("/devices/mon-4w-01").json()["status"] == "offline"
    assert "offline" in open_alert_kinds(alerts, "mon-4w-01")


def test_one_silent_device_does_not_affect_the_others(client, poll, clock, thresholds):
    poll()
    client.post("/sim/devices/mon-4w-01", json={"reachable": False})
    clock.advance(thresholds.heartbeat_timeout_s + 1)
    poll()
    others = [d for d in client.get("/devices").json() if d["id"] != "mon-4w-01"]
    assert all(d["status"] == "online" for d in others)


def test_device_that_never_checked_in_is_unknown_not_offline(client, poll, clock, thresholds):
    client.post("/sim/devices/mon-4w-01", json={"reachable": False})
    clock.advance(thresholds.heartbeat_timeout_s * 10)
    alerts = poll()
    assert client.get("/devices/mon-4w-01").json()["status"] == "unknown"
    assert open_alert_kinds(alerts, "mon-4w-01") == set()
