"""The app catalog is complete and consistent. Adding an app means adding ONE entry to config.APPS; this is what fails if the entry is
wrong or something else that must agree with it was forgotten."""
import re
from pathlib import Path

import pytest
from shared_python import directory

from app import config
from tests.catalog import MEMBERS


def test_the_catalog_has_no_problems():
    assert config.catalog_problems() == []


def test_every_member_app_is_known_to_the_people_directory():
    """shared_python.directory reads each member app's database for the Add-box suggestions in the other apps: it must list exactly the
    member apps, with the file the catalog says (the catalog is the source of truth; fix directory.APP_DATABASES to match it)."""
    assert directory.APP_DATABASES == {a["repo"]: a["database"] for a in MEMBERS}


def test_every_app_icon_exists_in_the_shared_icon_set():
    icons = Path(__file__).resolve().parents[2] / "shared-assets" / "static" / "icons.js"
    if not icons.is_file():
        pytest.skip("shared-assets is not next to the dashboard here")
    text = icons.read_text()
    for a in config.APPS:
        assert re.search(rf"^\s*{re.escape(a['icon'])}\s*:", text, re.M), f"{a['key']}: no icon called {a['icon']!r} in shared-assets/static/icons.js"


def test_the_derived_maps_follow_the_catalog():
    assert set(config.APP_USERS) == set(config.APP_API_BASE) == {a["key"] for a in MEMBERS}
    assert all(config.APP_API_BASE[a["key"]] == a["api_base"] and config.APP_USERS[a["key"]] == a["users"] for a in MEMBERS)


@pytest.mark.parametrize("change,expected", [
    ({"port": 8030}, "share the same port"),
    ({"key": "lists"}, "share the same key"),
    ({"host": "lists.evancooperman.com"}, "share the same host"),
    ({"icon": ""}, "has no icon"),
    ({"access": "everyone"}, "access must be"),
    ({"repo": ""}, "needs its repo folder"),
    ({"users": {"route": "/users", "revoke": "patch"}}, "users needs a route"),
    ({"users": {"route": "/api/users", "revoke": "delete"}}, "users needs a route"),
    ({"api_base": "https://example.com"}, "must be on this machine"),
    ({"host": "https://sell.evancooperman.com"}, "bare hostname"),
])
def test_the_check_catches_a_bad_entry(change, expected):
    """A new app copied from Sales with one thing wrong: the check names the problem."""
    sales = next(a for a in config.APPS if a["key"] == "sales")
    bad = {**sales, "key": "newapp", "name": "New", "host": "new.evancooperman.com", "port": 9999, **change}
    found = config.catalog_problems([a for a in config.APPS if a["key"] != "sales"] + [bad])
    assert any(expected in p for p in found), found
