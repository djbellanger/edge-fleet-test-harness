"""Outage and recovery: a whole unit loses network, then comes back."""

from edgefleet.thresholds import DEFAULT_THRESHOLDS as T


def statuses(client, unit=None):
    params = {"unit": unit} if unit else None
    return {d["id"]: d["status"] for d in client.get("/devices", params=params).json()}


def test_unit_outage_takes_only_that_unit_offline(client, poll, clock):
    poll()
    client.post("/sim/units/ICU/outage")
    clock.advance(T.heartbeat_timeout_s + 1)
    poll()
    assert set(statuses(client, "ICU").values()) == {"offline"}
    assert set(statuses(client, "4 West").values()) == {"online"}


def test_unit_recovers_after_outage(client, poll, clock):
    poll()
    client.post("/sim/units/ICU/outage")
    clock.advance(T.heartbeat_timeout_s + 1)
    poll()
    client.post("/sim/units/ICU/recover")
    clock.advance(5)
    poll()
    assert set(statuses(client).values()) == {"online"}


def test_recovery_resolves_offline_alerts(client, poll, clock):
    poll()
    client.post("/sim/units/ICU/outage")
    clock.advance(T.heartbeat_timeout_s + 1)
    assert len(poll()) == 4  # one offline alert per ICU device
    client.post("/sim/units/ICU/recover")
    assert poll() == []
    resolved = client.get("/alerts", params={"include_resolved": True}).json()
    assert len(resolved) == 4
    assert all(a["resolved_at"] is not None for a in resolved)


def test_outage_on_unknown_unit_returns_404(client):
    assert client.post("/sim/units/Basement/outage").status_code == 404
