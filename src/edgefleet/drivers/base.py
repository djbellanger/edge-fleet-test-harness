"""The driver port: the one interface the fleet uses to talk to any device.

This is the "port" in a ports-and-adapters design. The fleet service only ever
calls these methods, so it never knows or cares whether a device is simulated
or real. A real driver later is a new class that implements this interface.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from edgefleet.models import Device, HealthReading


class DeviceUnreachable(Exception):
    """Raised by a driver when a device does not answer a health check."""


class DeviceDriver(ABC):
    name: str

    @abstractmethod
    def read_health(self, device: Device) -> HealthReading:
        """Ask the device for its current health.

        Returns a HealthReading on success, or raises DeviceUnreachable.
        """
