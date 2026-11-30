"""Device drivers. The registry below is the only place drivers are listed."""

from edgefleet.drivers.base import DeviceDriver, DeviceUnreachable
from edgefleet.drivers.simulated import SimulatedDriver


def default_drivers() -> dict[str, DeviceDriver]:
    """Build the driver registry. Add real drivers here when they exist."""
    return {SimulatedDriver.name: SimulatedDriver()}


__all__ = ["DeviceDriver", "DeviceUnreachable", "SimulatedDriver", "default_drivers"]
