# edge-fleet-test-harness

A local-only smart home simulator with a mock REST API and a pytest test harness.

Your "home" is a fleet of edge devices: lights, plugs, speakers, cameras, a thermostat
and a door lock. The project simulates how those devices behave (check-ins, commands,
outages, alerts) and tests that behavior automatically.

> Work in progress. This README grows as the project does.

## Privacy

- The repo ships with **fictional sample devices only**.
- Devices you add yourself are stored **on your machine only**, in files that git ignores.
- The app makes **no outbound network calls** and collects nothing.

## Quick start

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
pytest
```
