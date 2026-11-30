"""The mock REST API. A thin layer: it only translates HTTP to FleetService calls.

Run it with:  uvicorn edgefleet.api:app --reload
Then open http://127.0.0.1:8000 for the dashboard,
or http://127.0.0.1:8000/docs for interactive API docs.
"""

from __future__ import annotations

from importlib import resources

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from edgefleet import __version__
from edgefleet.drivers import SimulatedDriver, default_drivers
from edgefleet.fleet import DuplicateDevice, FleetService, UnknownDevice
from edgefleet.models import Alert, Device, DeviceIn
from edgefleet.store import LocalStore, data_dir_from_env


class SimUpdate(BaseModel):
    """Test-only controls that change how a simulated device behaves."""

    reachable: bool | None = None
    battery_pct: int | None = Field(default=None, ge=0, le=100)
    signal_dbm: int | None = Field(default=None, le=0)


def create_app(fleet: FleetService) -> FastAPI:
    app = FastAPI(title="edgefleet", version=__version__, description="Simulated hospital device fleet.")

    def _device_or_404(device_id: str) -> Device:
        try:
            return fleet.get_device(device_id)
        except UnknownDevice:
            raise HTTPException(status_code=404, detail=f"Device '{device_id}' not found") from None

    def _sim_driver() -> SimulatedDriver:
        return fleet.drivers["simulated"]  # type: ignore[return-value]

    # ---- dashboard ---------------------------------------------------

    @app.get("/", response_class=HTMLResponse, include_in_schema=False)
    def dashboard() -> str:
        """A small web page over this same API, used by the Playwright UI tests."""
        return resources.files("edgefleet").joinpath("static/dashboard.html").read_text("utf-8")

    # ---- service health --------------------------------------------

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok", "version": __version__}

    # ---- devices -----------------------------------------------------

    @app.get("/devices", response_model=list[Device])
    def list_devices(unit: str | None = None) -> list[Device]:
        devices = fleet.list_devices()
        return [d for d in devices if unit is None or d.unit == unit]

    @app.get("/devices/{device_id}", response_model=Device)
    def get_device(device_id: str) -> Device:
        return _device_or_404(device_id)

    @app.get("/devices/{device_id}/fhir")
    def get_device_fhir(device_id: str) -> dict:
        return _device_or_404(device_id).to_fhir()

    @app.post("/devices", response_model=Device, status_code=201)
    def add_device(new: DeviceIn) -> Device:
        try:
            return fleet.add_device(new)
        except DuplicateDevice:
            raise HTTPException(status_code=409, detail=f"Device '{new.id}' already exists") from None

    # ---- polling and alerts -----------------------------------------

    @app.post("/fleet/poll", response_model=list[Alert])
    def poll() -> list[Alert]:
        """Check in with every device now and return the open alerts."""
        return fleet.poll()

    @app.get("/alerts", response_model=list[Alert])
    def alerts(include_resolved: bool = False) -> list[Alert]:
        return fleet.all_alerts() if include_resolved else fleet.open_alerts()

    # ---- simulation controls (for tests and demos) ------------------

    @app.post("/sim/devices/{device_id}", response_model=Device)
    def sim_update(device_id: str, update: SimUpdate) -> Device:
        device = _device_or_404(device_id)
        state = _sim_driver().state_for(device_id)
        for field, value in update.model_dump(exclude_none=True).items():
            setattr(state, field, value)
        return device

    @app.post("/sim/units/{unit}/outage")
    def sim_unit_outage(unit: str) -> dict:
        """Simulate a network outage: every device in the unit stops answering."""
        return _set_unit_reachable(unit, reachable=False)

    @app.post("/sim/units/{unit}/recover")
    def sim_unit_recover(unit: str) -> dict:
        return _set_unit_reachable(unit, reachable=True)

    def _set_unit_reachable(unit: str, reachable: bool) -> dict:
        ids = [d.id for d in fleet.list_devices() if d.unit == unit]
        if not ids:
            raise HTTPException(status_code=404, detail=f"Unit '{unit}' has no devices")
        for device_id in ids:
            _sim_driver().state_for(device_id).reachable = reachable
        return {"unit": unit, "reachable": reachable, "devices": ids}

    return app


def build_default_app() -> FastAPI:
    fleet = FleetService(drivers=default_drivers(), store=LocalStore(data_dir_from_env()))
    return create_app(fleet)


app = build_default_app()
