"""Health limits for the fleet, kept in one place so tests and code agree.

Values are illustrative, not taken from any real hospital or vendor.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Thresholds:
    heartbeat_timeout_s: int = 60  # no check-in for longer than this means offline
    low_battery_pct: int = 20  # battery at or below this raises an alert
    weak_signal_dbm: int = -80  # signal at or below this raises an alert


DEFAULT_THRESHOLDS = Thresholds()
