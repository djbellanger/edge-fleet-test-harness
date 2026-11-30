"""Thresholds: battery and signal limits, tested right at the boundaries."""

import pytest

from conftest import open_alert_kinds
from edgefleet.thresholds import DEFAULT_THRESHOLDS as T

DEVICE = "pump-icu-01"


@pytest.mark.parametrize(
    ("battery_pct", "expect_alert"),
    [
        (100, False),
        (T.low_battery_pct + 1, False),  # one above the limit
        (T.low_battery_pct, True),  # exactly at the limit
        (0, True),
    ],
)
def test_low_battery_alert(client, poll, battery_pct, expect_alert):
    client.post(f"/sim/devices/{DEVICE}", json={"battery_pct": battery_pct})
    alerts = poll()
    assert ("low_battery" in open_alert_kinds(alerts, DEVICE)) is expect_alert


@pytest.mark.parametrize(
    ("signal_dbm", "expect_alert"),
    [
        (-40, False),
        (T.weak_signal_dbm + 1, False),
        (T.weak_signal_dbm, True),
        (-100, True),
    ],
)
def test_weak_signal_alert(client, poll, signal_dbm, expect_alert):
    client.post(f"/sim/devices/{DEVICE}", json={"signal_dbm": signal_dbm})
    alerts = poll()
    assert ("weak_signal" in open_alert_kinds(alerts, DEVICE)) is expect_alert


@pytest.mark.parametrize("bad_update", [{"battery_pct": 101}, {"battery_pct": -1}, {"signal_dbm": 5}])
def test_impossible_sim_values_are_rejected(client, bad_update):
    response = client.post(f"/sim/devices/{DEVICE}", json=bad_update)
    assert response.status_code == 422


def test_battery_and_signal_are_not_judged_while_offline(client, poll, clock):
    """Readings go stale when a device is offline, so only the offline alert should show."""
    client.post(f"/sim/devices/{DEVICE}", json={"battery_pct": 5})
    poll()
    client.post(f"/sim/devices/{DEVICE}", json={"reachable": False})
    clock.advance(T.heartbeat_timeout_s + 1)
    alerts = poll()
    assert open_alert_kinds(alerts, DEVICE) == {"offline"}
