"""The fleet service: the core logic, with no web code in it.

It polls every device through its driver, decides which devices are online,
and opens or resolves alerts. The clock is passed in, so tests can move time
forward instantly instead of sleeping.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from datetime import datetime, timedelta, timezone
from importlib import resources

from edgefleet.drivers import DeviceDriver, DeviceUnreachable
from edgefleet.models import Alert, AlertKind, Device, DeviceIn, DeviceStatus
from edgefleet.store import LocalStore
from edgefleet.thresholds import DEFAULT_THRESHOLDS, Thresholds

Clock = Callable[[], datetime]


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def load_sample_fleet() -> list[DeviceIn]:
    """The fictional devices that ship with the repo."""
    text = resources.files("edgefleet.data").joinpath("sample_fleet.json").read_text("utf-8")
    return [DeviceIn.model_validate(item) for item in json.loads(text)]


class DuplicateDevice(Exception):
    pass


class UnknownDevice(Exception):
    pass


class FleetService:
    def __init__(
        self,
        drivers: dict[str, DeviceDriver],
        store: LocalStore | None = None,
        clock: Clock = utc_now,
        thresholds: Thresholds = DEFAULT_THRESHOLDS,
        include_samples: bool = True,
    ) -> None:
        self.drivers = drivers
        self.store = store
        self.clock = clock
        self.thresholds = thresholds
        self._devices: dict[str, Device] = {}
        self._user_device_ids: list[str] = []
        self._alerts: list[Alert] = []

        if include_samples:
            for d in load_sample_fleet():
                self._devices[d.id] = Device(**d.model_dump())
        if store is not None:
            for d in store.load():
                self._devices[d.id] = Device(**d.model_dump())
                self._user_device_ids.append(d.id)

    # ---- devices -------------------------------------------------------

    def list_devices(self) -> list[Device]:
        return list(self._devices.values())

    def get_device(self, device_id: str) -> Device:
        try:
            return self._devices[device_id]
        except KeyError:
            raise UnknownDevice(device_id) from None

    def add_device(self, new: DeviceIn) -> Device:
        if new.id in self._devices:
            raise DuplicateDevice(new.id)
        device = Device(**new.model_dump())
        self._devices[device.id] = device
        self._user_device_ids.append(device.id)
        if self.store is not None:
            user_devices = [DeviceIn(**self._devices[i].model_dump()) for i in self._user_device_ids]
            self.store.save(user_devices)
        return device

    # ---- polling and health ------------------------------------------

    def poll(self) -> list[Alert]:
        """Check in with every device, update status, and return open alerts."""
        now = self.clock()
        for device in self._devices.values():
            driver = self.drivers[device.driver]
            try:
                reading = driver.read_health(device)
            except DeviceUnreachable:
                pass  # last_seen stays where it was, so the device ages toward offline
            else:
                device.last_seen = now
                device.battery_pct = reading.battery_pct
                device.signal_dbm = reading.signal_dbm
            self._evaluate(device, now)
        return self.open_alerts()

    def _evaluate(self, device: Device, now: datetime) -> None:
        t = self.thresholds
        if device.last_seen is None:
            device.status = DeviceStatus.UNKNOWN
            offline = False
        else:
            offline = now - device.last_seen > timedelta(seconds=t.heartbeat_timeout_s)
            device.status = DeviceStatus.OFFLINE if offline else DeviceStatus.ONLINE

        self._set_alert(device.id, AlertKind.OFFLINE, offline, now)
        # Battery and signal readings are stale while offline, so only judge them when online.
        online = device.status == DeviceStatus.ONLINE
        low_battery = online and device.battery_pct is not None and device.battery_pct <= t.low_battery_pct
        weak_signal = online and device.signal_dbm is not None and device.signal_dbm <= t.weak_signal_dbm
        self._set_alert(device.id, AlertKind.LOW_BATTERY, low_battery, now)
        self._set_alert(device.id, AlertKind.WEAK_SIGNAL, weak_signal, now)

    # ---- alerts --------------------------------------------------------

    def _set_alert(self, device_id: str, kind: AlertKind, active: bool, now: datetime) -> None:
        """Open an alert if the problem is new, resolve it if the problem is gone.

        At most one open alert exists per device and kind. Repeating the same
        alert on every poll is what causes alarm fatigue, so this prevents it.
        """
        existing = next(
            (a for a in self._alerts if a.device_id == device_id and a.kind == kind and a.is_open),
            None,
        )
        if active and existing is None:
            self._alerts.append(Alert(id=len(self._alerts) + 1, device_id=device_id, kind=kind, opened_at=now))
        elif not active and existing is not None:
            existing.resolved_at = now

    def open_alerts(self) -> list[Alert]:
        return [a for a in self._alerts if a.is_open]

    def all_alerts(self) -> list[Alert]:
        return list(self._alerts)
