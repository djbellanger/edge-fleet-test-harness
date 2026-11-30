"""Playwright UI tests: drive the dashboard in a real browser like a user would.

Locators find elements the way a user or a stable test hook would (by role,
text or data-testid), and expect() waits automatically until the page
catches up, so there are no sleeps anywhere.
"""

import pytest
from playwright.sync_api import Page, expect

from edgefleet.models import DeviceIn
from edgefleet.thresholds import DEFAULT_THRESHOLDS as T

pytestmark = pytest.mark.ui


def device(page: Page, device_id: str):
    return page.locator(f'[data-testid="device"][data-device-id="{device_id}"]')


def unit(page: Page, name: str):
    return page.locator(f'[data-testid="unit"][data-unit="{name}"]')


def test_dashboard_shows_every_unit_and_device(page: Page, app_url):
    page.goto(app_url)
    expect(page).to_have_title("Fleet Dashboard")
    expect(page.get_by_test_id("unit")).to_have_count(2)
    expect(page.get_by_test_id("device")).to_have_count(8)
    expect(page.get_by_test_id("no-alerts")).to_be_visible()


def test_devices_start_unknown_then_go_online_after_a_poll(page: Page, app_url):
    page.goto(app_url)
    expect(device(page, "mon-icu-01").get_by_test_id("status")).to_have_text("unknown")
    page.get_by_role("button", name="Poll devices").click()
    statuses = page.get_by_test_id("status")
    expect(statuses).to_have_text(["online"] * 8)


def test_unit_outage_shows_offline_devices_and_alerts(page: Page, app_url, clock):
    page.goto(app_url)
    page.get_by_role("button", name="Poll devices").click()
    unit(page, "ICU").get_by_role("button", name="Simulate outage").click()

    clock.advance(T.heartbeat_timeout_s + 1)
    page.get_by_role("button", name="Poll devices").click()

    expect(unit(page, "ICU").get_by_test_id("status")).to_have_text(["offline"] * 4)
    expect(unit(page, "4 West").get_by_test_id("status")).to_have_text(["online"] * 4)
    expect(page.get_by_test_id("alert-count")).to_have_text("4")
    expect(page.get_by_test_id("alert")).to_have_count(4)
    expect(page.get_by_test_id("no-alerts")).to_be_hidden()


def test_recovery_clears_alerts_on_screen(page: Page, app_url, clock):
    page.goto(app_url)
    page.get_by_role("button", name="Poll devices").click()
    unit(page, "ICU").get_by_role("button", name="Simulate outage").click()
    clock.advance(T.heartbeat_timeout_s + 1)
    page.get_by_role("button", name="Poll devices").click()
    expect(page.get_by_test_id("alert-count")).to_have_text("4")

    unit(page, "ICU").get_by_role("button", name="Recover").click()
    page.get_by_role("button", name="Poll devices").click()

    expect(page.get_by_test_id("alert-count")).to_have_text("0")
    expect(page.get_by_test_id("no-alerts")).to_be_visible()
    expect(unit(page, "ICU").get_by_test_id("status")).to_have_text(["online"] * 4)


def test_device_names_are_shown_as_text_not_run_as_code(page: Page, app_url, ui_fleet):
    """Security check: a device name containing HTML must not be injected into the page."""
    evil = '<img src=x onerror="window.hacked=1">'
    ui_fleet.add_device(DeviceIn(id="evil-01", name=evil, type="bed_sensor", unit="Lab"))

    page.goto(app_url)
    expect(device(page, "evil-01").locator(".name")).to_have_text(evil)
    assert page.evaluate("window.hacked") is None
