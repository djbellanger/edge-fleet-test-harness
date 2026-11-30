"""The driver port: the fleet only talks to devices through DeviceDriver."""

import pytest

from edgefleet.drivers import DeviceDriver, DeviceUnreachable, SimulatedDriver, default_drivers
from edgefleet.fleet import FleetService
from edgefleet.models import Device, HealthReading


def test_only_the_simulated_driver_is_registered():
    assert set(default_drivers()) == {"simulated"}


def test_simulated_driver_implements_the_port():
    assert isinstance(SimulatedDriver(), DeviceDriver)


def test_unreachable_simulated_device_raises():
    driver = SimulatedDriver()
    device = Device(id="x", name="x", type="bed_sensor", unit="ICU")
    driver.state_for("x").reachable = False
    with pytest.raises(DeviceUnreachable):
        driver.read_health(device)


def test_fleet_works_with_any_driver_that_implements_the_port(clock):
    """Proves a future real driver can plug in: here a stand-in replaces the simulator."""

    class FixedDriver(DeviceDriver):
        name = "simulated"  # registered under the name the devices use

        def read_health(self, device):
            return HealthReading(battery_pct=15, signal_dbm=-60)

    fleet = FleetService(drivers={"simulated": FixedDriver()}, clock=clock)
    alerts = fleet.poll()
    assert {a.kind.value for a in alerts} == {"low_battery"}
    assert len(alerts) == len(fleet.list_devices())
