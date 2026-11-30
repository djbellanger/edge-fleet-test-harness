# Walkthrough

A file-by-file tour, in the order a request flows through the system, plus the
questions an interviewer is likely to ask.

## The 30 second pitch

"It's a test harness for a simulated fleet of hospital devices. A mock REST API
tracks device check-ins, decides what's online, and raises alerts for outages,
low battery and weak signal. The pytest suite tests all of that, including exact
boundaries, a full unit outage and recovery, and alert deduplication. Playwright
tests drive a small dashboard in a real browser. CI runs it all on three Python
versions on every push. It mirrors the edge hardware fleet work
I do day to day, moved into healthcare with fictional data."

## Source files (`src/edgefleet/`)

### `models.py`
The shapes of the data, using Pydantic. Pydantic validates input automatically,
which is why a bad device type returns a 422 without any extra code.
- `DeviceIn` is what a user sends. `Device` adds observed health fields.
- `driver: DriverName` where `DriverName = Literal["simulated"]`. This is the
  switch for real drivers later: widen the Literal and register a new driver.
- `to_fhir()` returns the device in FHIR's `Device` resource shape. FHIR is the
  standard for exchanging healthcare data.

### `drivers/base.py`
The **port**. `DeviceDriver` is an abstract class with one method,
`read_health(device)`. It returns a reading or raises `DeviceUnreachable`.

### `drivers/simulated.py`
The **adapter**. Keeps a `SimState` per device (reachable, battery, signal) that
the `/sim` endpoints change. A real driver would make a network call here instead.

### `drivers/__init__.py`
`default_drivers()` is the registry. Real drivers get added in this one place.

### `thresholds.py`
All the limits in one frozen dataclass: 60 second heartbeat timeout, battery
alert at 20 percent or below, signal alert at -80 dBm or below. Tests import
these values, so changing a limit can't silently break tests.

### `store.py`
Saves user-added devices to `local_data/my_devices.json`. Sample devices are
never written there. The folder is in `.gitignore`.

### `fleet.py`
The core. No web code in it.
- `poll()` asks every device's driver for health. On success it updates
  `last_seen`. On `DeviceUnreachable` it does nothing, so the device ages.
- `_evaluate()` decides status: never seen is `unknown`, silent longer than the
  timeout is `offline`, otherwise `online`. Battery and signal are only judged
  while online because readings go stale when a device is offline.
- `_set_alert()` opens an alert only if no open one exists for that device and
  kind, and resolves it when the problem clears. That is the alarm fatigue guard.
- The clock is passed in, so tests control time.

### `api.py`
A thin FastAPI layer. `create_app(fleet)` takes the fleet as a parameter
(dependency injection), which is how tests hand it a fleet with a fake clock.

| Endpoint | Purpose |
|---|---|
| `GET /health` | Service is up |
| `GET /devices`, `GET /devices/{id}` | List (filter by `unit`) and look up |
| `GET /devices/{id}/fhir` | FHIR-shaped view |
| `POST /devices` | Add a device (201, or 409 duplicate, or 422 invalid) |
| `POST /fleet/poll` | Run one check-in cycle, returns open alerts |
| `GET /alerts` | Open alerts, or all with `include_resolved=true` |
| `POST /sim/devices/{id}` | Change a simulated device (reachable, battery, signal) |
| `POST /sim/units/{unit}/outage` and `/recover` | Cut or restore a whole unit |

### `static/dashboard.html`
A small page served at `/`. Plain JavaScript that calls the same API, groups
devices by unit, shows status badges and alerts, and has Poll, Simulate outage and
Recover buttons. Elements carry `data-testid` attributes as stable test hooks, and
every value is HTML-escaped before display.

## Tests (`tests/`)

- `conftest.py`: fixtures. `FakeClock` with `advance(seconds)`. Each test gets a
  fresh fleet and its own temp data folder (`tmp_path`), so tests are isolated
  and can run in any order.
- `test_devices_api.py`: status codes, validation (parametrized bad inputs),
  the driver lock, and the FHIR shape.
- `test_heartbeats.py`: boundary testing. At exactly 60 seconds the device is
  still online; at 61 it is offline.
- `test_thresholds.py`: boundary values for battery and signal (above, at, below).
- `test_outage_recovery.py`: ICU outage leaves 4 West untouched, then recovers
  and all 4 offline alerts resolve.
- `test_alerts.py`: no duplicates, original open time kept, a new alert if the
  problem returns.
- `test_privacy.py`: local-only storage, restart persistence, and a test that
  blocks all outbound sockets and runs the app anyway.
- `test_drivers.py`: proves a different driver can plug into the port.
- `ui/test_dashboard.py`: 5 Playwright browser tests of the dashboard, including
  an XSS security check. `ui/conftest.py` starts the real server per test. See
  `docs/PLAYWRIGHT.md`.

## CI (`.github/workflows/tests.yml`)
Runs on every push and pull request, across Python 3.11, 3.12 and 3.13. Installs
Chromium for Playwright, and uploads JUnit XML results plus screenshots and traces
from any failed browser test.

## Proving the tests work
Two bugs were injected on purpose before the first push:
1. Changing the timeout check from `>` to `>=` (an off-by-one) failed
   `test_device_stays_online_right_up_to_the_timeout`.
2. Removing the dedupe check failed `test_repeated_polls_do_not_duplicate_an_alert`.

This is a manual form of mutation testing: a test suite is only useful if it
fails when the code is wrong.

## Likely interview questions

**Why a fake clock instead of `time.sleep`?** Sleeping makes tests slow and flaky.
Injecting the clock makes time deterministic. The 48 API tests run in under a second.

**Why test at the exact boundary?** Off-by-one errors live at boundaries. Testing
59, 60 and 61 catches them; testing 10 and 1000 does not.

**Why is the fleet logic separate from the API?** So it can be tested without
HTTP, and the API can't hide business rules. It also keeps the API file small.

**How would you add a real device?** Write a class implementing `DeviceDriver`,
register it in `default_drivers()`, widen `DriverName`, and update the test that
locks drivers to simulated. Then add contract tests that run against both drivers.

**What would you add next?** Cross-browser Playwright runs with network mocking,
data delivery rate checks, and contract tests shared by every driver.

**How did you use AI?** As a pair programmer. I set the scope, design and test
strategy, reviewed every file, and verified the tests catch real bugs.
