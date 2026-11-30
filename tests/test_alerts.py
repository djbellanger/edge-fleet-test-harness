"""Alerts: fire once per problem, resolve when fixed, fire again if it comes back.

Repeating the same alarm over and over causes "alarm fatigue", a known patient
safety problem, so these tests guard against duplicate alerts.
"""

from edgefleet.thresholds import DEFAULT_THRESHOLDS as T

DEVICE = "mon-4w-02"


def take_offline(client, poll, clock):
    client.post(f"/sim/devices/{DEVICE}", json={"reachable": False})
    clock.advance(T.heartbeat_timeout_s + 1)
    return poll()


def test_no_alerts_when_everything_is_healthy(poll):
    assert poll() == []


def test_repeated_polls_do_not_duplicate_an_alert(client, poll, clock):
    poll()
    take_offline(client, poll, clock)
    for _ in range(5):
        clock.advance(30)
        alerts = poll()
    assert len([a for a in alerts if a["device_id"] == DEVICE]) == 1


def test_alert_keeps_its_original_open_time(client, poll, clock):
    poll()
    first = take_offline(client, poll, clock)[0]
    clock.advance(300)
    later = poll()[0]
    assert later["id"] == first["id"]
    assert later["opened_at"] == first["opened_at"]


def test_problem_returning_opens_a_new_alert(client, poll, clock):
    poll()
    first = take_offline(client, poll, clock)[0]
    client.post(f"/sim/devices/{DEVICE}", json={"reachable": True})
    assert poll() == []
    second = take_offline(client, poll, clock)[0]
    assert second["id"] != first["id"]
    assert len(client.get("/alerts", params={"include_resolved": True}).json()) == 2


def test_one_device_can_have_different_alert_kinds_at_once(client, poll):
    client.post(f"/sim/devices/{DEVICE}", json={"battery_pct": 10, "signal_dbm": -90})
    kinds = {a["kind"] for a in poll() if a["device_id"] == DEVICE}
    assert kinds == {"low_battery", "weak_signal"}
