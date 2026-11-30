"""The simulated driver: the only adapter that exists today.

It keeps a small in-memory state per device that tests and the demo can change,
for example to cut a device off the network or drain its battery.
"""

from __future__ import annotations

from dataclasses import dataclass

from edgefleet.drivers.base import DeviceDriver, DeviceUnreachable
from edgefleet.models import Device, HealthReading


@dataclass
class SimState:
    reachable: bool = True
    battery_pct: int = 100
    signal_dbm: int = -50


class SimulatedDriver(DeviceDriver):
    name = "simulated"

    def __init__(self) -> None:
        self._state: dict[str, SimState] = {}

    def state_for(self, device_id: str) -> SimState:
        """Get (or create with healthy defaults) the simulated state of a device."""
        return self._state.setdefault(device_id, SimState())

    def read_health(self, device: Device) -> HealthReading:
        state = self.state_for(device.id)
        if not state.reachable:
            raise DeviceUnreachable(device.id)
        return HealthReading(battery_pct=state.battery_pct, signal_dbm=state.signal_dbm)
