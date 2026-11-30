# Playwright crash course

Notes from adding browser tests to this project.

## What it is

Playwright is a tool from Microsoft for **controlling a real web browser from code**.
A test opens a page, clicks buttons, types into forms, and checks what appears on
screen, the same way a person would, only automatically and in a second or two.

It drives Chromium (Chrome and Edge), Firefox and WebKit (Safari's engine). It has
official libraries for TypeScript/JavaScript, **Python**, Java and C#.

## Where it fits

| Layer | What it checks | In this repo |
|---|---|---|
| Unit | One function or class on its own | `test_drivers.py` |
| API | HTTP requests and responses, no browser | most of `tests/` |
| UI / end to end | A real user in a real browser | `tests/ui/` (Playwright) |

UI tests are the slowest and most fragile layer, so a good suite has **many API
tests and a few UI tests** that cover the main user journeys. This repo has 48 API
tests and 5 UI tests. That shape is called the test pyramid.

## The 4 ideas that matter

**1. Page.** A browser tab. `page.goto(url)` opens a page.

**2. Locators.** How you find an element. Prefer what a user sees, in this order:
```python
page.get_by_role("button", name="Poll devices")   # best: matches how users and screen readers see it
page.get_by_text("No open alerts.")
page.get_by_test_id("alert-count")                # a stable hook: data-testid="alert-count"
page.locator(".status.online")                    # CSS: last resort, breaks when styling changes
```
Locators can be chained to narrow the search:
`unit(page, "ICU").get_by_role("button", name="Simulate outage")` finds the button
*inside* the ICU section only.

**3. Actions.** `click()`, `fill("text")`, `check()`, `select_option()`, `press("Enter")`.
Before acting, Playwright **auto-waits** until the element is visible, enabled and
not moving. No `sleep()` needed.

**4. Web-first assertions.** `expect(locator).to_have_text("4")` keeps retrying until
it's true or a timeout (5 seconds by default) passes. That retry is what makes
Playwright tests reliable when the page updates a moment later.
```python
expect(page.get_by_test_id("alert-count")).to_have_text("4")
expect(page.get_by_test_id("no-alerts")).to_be_hidden()
expect(page.get_by_test_id("device")).to_have_count(8)
```

## Why teams pick it over Selenium

- **Auto-waiting** removes most flaky timing failures, which are Selenium's biggest pain.
- **Fast, isolated browser contexts**: each test gets a fresh, clean browser profile.
- **Tracing**: on failure it records a timeline with screenshots, the page's code
  and network calls, which you open with `playwright show-trace trace.zip`.
- **Codegen**: `playwright codegen <url>` records your clicks and writes the test code.
- **Built-in API testing** and network mocking.

Selenium is older and still common, especially in Java shops. The concepts transfer:
both have locators, actions and assertions.

## How it works in this repo

- `src/edgefleet/static/dashboard.html`: a small page served at `/` that calls the API.
- `tests/ui/conftest.py`: starts the real app on a free local port in a background
  thread for each test. The server shares memory with the test, so the test can
  still use the fake clock to jump time forward.
- `tests/ui/test_dashboard.py`: 5 tests. `page` is a fixture from the
  `pytest-playwright` plugin, so every test gets a fresh browser tab.

| Test | User journey |
|---|---|
| `test_dashboard_shows_every_unit_and_device` | Page loads with both units and all 8 devices |
| `test_devices_start_unknown_then_go_online_after_a_poll` | Click Poll, every badge turns online |
| `test_unit_outage_shows_offline_devices_and_alerts` | Cut ICU, poll, ICU goes red, 4 alerts show |
| `test_recovery_clears_alerts_on_screen` | Recover ICU, alerts clear |
| `test_device_names_are_shown_as_text_not_run_as_code` | Security: HTML in a name is shown, never executed (XSS) |

Proven to catch bugs: removing the HTML escaping failed the security test, and
breaking the "No open alerts" toggle failed the outage test.

## Run it

```bash
pip install -e ".[dev,ui]"
playwright install chromium      # one time: downloads the browser
pytest tests/ui                  # headless, invisible
pytest tests/ui --headed --slowmo 500    # watch it click, half a second per step
pytest -m "not ui"               # API tests only
```

## What to say in an interview

"I added Playwright UI tests on top of an API-heavy suite, following the test
pyramid. I use role and test-id locators rather than CSS, rely on auto-waiting and
web-first assertions instead of sleeps, and run headless Chromium in GitHub Actions
with screenshots and traces kept on failure. I also wrote a UI security test for
script injection. I'm still building depth: next I want to add network mocking and
cross-browser runs."

## Next steps to learn

1. Run `playwright codegen` against the dashboard and compare its code to the tests here.
2. Add `--browser firefox --browser webkit` to run every test in three browsers.
3. Mock an API failure with `page.route()` and test that the page shows an error.
4. Try the TypeScript version (`npm init playwright@latest`); most job postings use it.
