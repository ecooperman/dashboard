"""The app catalog (app/config.py APPS) as the tests need it, so no test types the list of apps by hand: adding an app to the catalog
changes these and nothing else. A test that is about ONE app (Lists, Trips) still names it; only what means 'every app' comes from here."""
from app import config

MEMBERS = [a for a in config.APPS if a["access"] == "member"]
MEMBER_KEYS = [a["key"] for a in MEMBERS]
VISIBLE_MEMBERS = [a for a in MEMBERS if not a.get("hidden")]
NAMES = {a["key"]: a["name"] for a in config.APPS}
PORTS = {f":{a['port']}": a["key"] for a in MEMBERS}  # ":8030" -> "lists", for fakes that tell the apps apart by address


def names(*, without=()):
    """The tile names of every visible member app, in catalog order, minus the apps (by key) named in `without`."""
    return [a["name"] for a in VISIBLE_MEMBERS if a["key"] not in without]


def keys(*, without=()):
    return [a["key"] for a in VISIBLE_MEMBERS if a["key"] not in without]


def api_me_urls():
    """What asking every member app 'does this person have an account?' calls, sorted as a test would sort the calls it saw."""
    return sorted(f"{a['api_base']}/api/me" for a in MEMBERS)
