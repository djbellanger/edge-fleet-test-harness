"""Local-only storage for devices the user adds themselves.

Everything is written to a single JSON file inside a data folder on the user's
own machine (default: ./local_data, which git ignores). Nothing is sent anywhere.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

from edgefleet.models import DeviceIn

DEFAULT_DATA_DIR = Path("local_data")


def data_dir_from_env() -> Path:
    """Allow the data folder to be moved with the EDGEFLEET_DATA_DIR variable."""
    return Path(os.environ.get("EDGEFLEET_DATA_DIR", DEFAULT_DATA_DIR))


class LocalStore:
    def __init__(self, data_dir: Path) -> None:
        self.path = Path(data_dir) / "my_devices.json"

    def load(self) -> list[DeviceIn]:
        if not self.path.exists():
            return []
        raw = json.loads(self.path.read_text(encoding="utf-8"))
        return [DeviceIn.model_validate(item) for item in raw]

    def save(self, devices: list[DeviceIn]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = [d.model_dump(mode="json") for d in devices]
        self.path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
