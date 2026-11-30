"""Smoke test: proves the package installs and imports.

If this fails, nothing else will work, so it is the first thing to check.
"""

import edgefleet


def test_package_imports_and_has_version():
    assert edgefleet.__version__ == "0.1.0"
