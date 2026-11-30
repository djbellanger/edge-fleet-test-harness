# edge-fleet-test-harness

[![tests](https://github.com/djbellanger/edge-fleet-test-harness/actions/workflows/tests.yml/badge.svg)](https://github.com/djbellanger/edge-fleet-test-harness/actions/workflows/tests.yml)

A test automation harness for a **simulated fleet of hospital devices**: patient monitors,
infusion pumps, nurse call stations and bed sensors. It includes a mock REST API, a small
web dashboard, a pytest suite (API tests plus Playwright browser tests), the same API checked
from Postman and from Java (JUnit 5 + RestAssured), and CI that runs all of it on every push.

Everything here is **fictional**. The system tracks the health of devices, never of patients,
and holds no patient data of any kind.

## What it tests

| Area | What is checked |
|---|---|
| Heartbeats | Devices that check in are online. A device silent past the timeout goes offline. Boundaries are tested exactly. |
| Thresholds | Low battery and weak signal alerts, tested one step above, at, and below each limit. |
| Outage and recovery | A whole unit loses network, only that unit goes offline, then everything recovers and alerts resolve. |
| Alerts | One alert per problem, no duplicates on repeated polls (guards against alarm fatigue), a new alert if the problem returns. |
| API contract | Status codes (201, 404, 409, 422), input validation, and a FHIR-shaped device view. |
| Privacy | User devices are stored only locally, survive a restart, and the app works with all outbound network blocked. |
| Driver port | Any class implementing `DeviceDriver` can replace the simulator without changing the fleet logic. |
| API from other clients | A Postman collection (14 requests, 20 assertions, run by Newman) and Java tests (JUnit 5 + RestAssured, 10 tests) check the live API from outside Python. |
| Dashboard (Playwright) | In a real browser: devices load, polling updates badges, an outage shows alerts, recovery clears them, and HTML in a device name is never executed. |

## Design

```
dashboard.html    small web page served at /, calls the same API
    |
HTTP request
    |
api.py            thin FastAPI layer, translates HTTP to service calls
    |
fleet.py          core logic: polling, online/offline, alerts (no web code)
    |
DeviceDriver      the "port": one interface for talking to any device
    |
SimulatedDriver   the only "adapter" today; real drivers plug in here later
```

Key decisions:

- **Ports and adapters.** The fleet only talks to devices through `DeviceDriver`. A real
  integration (for example HL7 or FHIR) would be a new driver class, with no change to the
  API or tests. Today the API only accepts `"simulated"`, and a test locks that in.
- **Injectable clock.** The fleet takes a clock function, so tests move time forward instantly
  instead of sleeping. The 48 API tests run in under a second.
- **Business logic separate from HTTP.** `fleet.py` has no web code, so it can be tested
  directly or through the API.
- **Alert deduplication.** At most one open alert per device and problem type.
- **Local-only data.** User devices go to `local_data/my_devices.json`, which git ignores.

## Run it

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -e ".[dev]"

pytest -v                        # run the API test suite
uvicorn edgefleet.api:app        # start the app
```

Then open http://127.0.0.1:8000 for the dashboard, or http://127.0.0.1:8000/docs for
interactive API docs.

### Browser tests (Playwright)

```bash
pip install -e ".[dev,ui]"
playwright install chromium      # one time
pytest tests/ui                  # add --headed --slowmo 500 to watch it run
```

Without the `ui` extras, the browser tests are skipped automatically.
See [docs/PLAYWRIGHT.md](docs/PLAYWRIGHT.md) for how they work.

### Postman and Java API tests

Both run against a live server, so start it first: `uvicorn edgefleet.api:app --port 8000`.

```bash
npx newman run postman/edgefleet.postman_collection.json   # Postman collection, from the command line
cd java-tests && mvn test                                   # Java 17+: JUnit 5 + RestAssured
```

You can also import `postman/edgefleet.postman_collection.json` into the Postman app and use
the Collection Runner. Set `BASE_URL` to point the Java tests at another address.

### Try a scenario

```bash
curl -X POST localhost:8000/fleet/poll                                  # everything online
curl -X POST localhost:8000/sim/devices/pump-icu-01 \
     -H 'content-type: application/json' -d '{"battery_pct": 12}'      # drain a battery
curl -X POST localhost:8000/fleet/poll                                  # low_battery alert
curl -X POST localhost:8000/sim/units/ICU/outage                        # cut ICU network
```

### Add your own devices

```bash
curl -X POST localhost:8000/devices -H 'content-type: application/json' \
     -d '{"id": "mon-5e-01", "name": "5 East Bed 1 Monitor", "type": "patient_monitor", "unit": "5 East"}'
```

They are saved to `local_data/` on your machine only. Set `EDGEFLEET_DATA_DIR` to use a
different folder.

## Privacy

- The repo ships with **fictional sample devices only**.
- Devices you add are stored **on your machine only**, in files git ignores.
- The app makes **no outbound network calls** and collects nothing. A test enforces this.

## Roadmap

- Cross-browser runs (Firefox and WebKit) and network mocking in the UI tests
- Data delivery rate checks (percent of expected readings received)
- A real driver behind the existing `DeviceDriver` port

## How this was built

Built with AI assistance (Claude). The design, scope and test strategy were directed and
reviewed by me, and I can walk through and change any part of it.
