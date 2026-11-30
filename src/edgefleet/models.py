"""Data models for the device fleet.

All devices and locations in this project are fictional. No patient data exists
anywhere in the system: it tracks the health of devices, never of people.
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field


class DeviceType(str, Enum):
    """The kinds of bedside and unit devices the fleet can hold."""

    PATIENT_MONITOR = "patient_monitor"
    INFUSION_PUMP = "infusion_pump"
    NURSE_CALL = "nurse_call"
    BED_SENSOR = "bed_sensor"


class DeviceStatus(str, Enum):
    ONLINE = "online"
    OFFLINE = "offline"
    UNKNOWN = "unknown"  # registered, but never checked in yet


class AlertKind(str, Enum):
    OFFLINE = "offline"
    LOW_BATTERY = "low_battery"
    WEAK_SIGNAL = "weak_signal"


# Only "simulated" is accepted for now. The driver field exists so real drivers
# (for example an HL7 or FHIR integration) can be added later without changing
# the API shape. Widening this Literal is the single switch that turns that on.
DriverName = Literal["simulated"]


class DeviceIn(BaseModel):
    """What a user sends to register a device."""

    id: str = Field(min_length=1, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")
    name: str = Field(min_length=1, max_length=100)
    type: DeviceType
    unit: str = Field(min_length=1, max_length=50, description="Hospital unit, e.g. '4 West'")
    driver: DriverName = "simulated"


class Device(DeviceIn):
    """A registered device plus the health data the fleet has observed."""

    status: DeviceStatus = DeviceStatus.UNKNOWN
    last_seen: datetime | None = None
    battery_pct: int | None = None
    signal_dbm: int | None = None

    def to_fhir(self) -> dict:
        """Return this device shaped like a FHIR R4 Device resource.

        FHIR is the standard format healthcare systems use to exchange data.
        This is a simplified subset, enough to show the mapping.
        """
        return {
            "resourceType": "Device",
            "id": self.id,
            "identifier": [{"system": "urn:edgefleet:device-id", "value": self.id}],
            "status": "active" if self.status == DeviceStatus.ONLINE else "inactive",
            "deviceName": [{"name": self.name, "type": "user-friendly-name"}],
            "type": {"text": self.type.value},
            "location": {"display": self.unit},
        }


class HealthReading(BaseModel):
    """One successful check-in from a device, as returned by a driver."""

    battery_pct: int = Field(ge=0, le=100)
    signal_dbm: int = Field(le=0)


class Alert(BaseModel):
    id: int
    device_id: str
    kind: AlertKind
    opened_at: datetime
    resolved_at: datetime | None = None

    @property
    def is_open(self) -> bool:
        return self.resolved_at is None
