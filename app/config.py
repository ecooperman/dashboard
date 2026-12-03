import os

HOST = "127.0.0.1"
PORT = 8090

# "local" (default) or "production" (set once, droplet-wide, via systemd's DefaultEnvironment -
# see DEPLOYMENT.md). Drives which shared-assets host the templates point at and whether the
# links to the other apps are the real addresses or localhost ports.
ENV = os.environ.get("APP_ENV", "local")
SHARED_ASSETS_BASE = "https://static.evancooperman.com" if ENV == "production" else "http://127.0.0.1:8070"

# Locally there is no sign-in unless a session exists, so requests are treated as coming from this
# address (never used in production). Same convention as the other apps.
DEV_USER_EMAIL = os.environ.get("DEV_USER_EMAIL", "dev@localhost.test").strip().lower()

# Administrators (comma-separated emails): they see every app on the landing page. Everyone else
# sees only the apps marked shared. Unset locally, the dev user is one.
ADMIN_EMAILS = {e.strip().lower() for e in os.environ.get("ADMIN_EMAILS", "").split(",") if e.strip()}
if ENV != "production":
    ADMIN_EMAILS.add(DEV_USER_EMAIL)

# THE CATALOG of apps. One entry per app, and nothing else in the dashboard (or its tests) needs to name an app: the landing page, the
# navigation, the Users page, the stats and trend pages and the feedback inbox all loop over this list, so a new app is one entry here.
#
# Every entry has: key (short id), name, host, port (its own process on this machine), icon (a name in shared-assets' icons.js),
# blurb (the one line on its tile) and `access`, which says who sees it:
#   "member" - the app has its own accounts: a person sees it only if THAT app says they have an account (asked over localhost with
#              their own session cookie, see app/access.py). A member app must also answer what the Users page and the stats pages ask
#              (see "A new member app" in the README), and its entry says where its data lives:
#                repo     - its folder name (the repos sit side by side), and
#                database - its SQLite file, which shared_python.directory reads for the Add-box suggestions in the other apps
#                           (shared_python/directory.py APP_DATABASES must agree; a test checks that);
#   "admin"  - a private app with no accounts (flights): only the administrators see it.
# Optional: `users` - where the Users page lists and adds people ("route") and how it removes one ("revoke": "action" apps have
#   POST <route>/{id}/revoke, "patch" apps PATCH <route>/{id} with a status); the default is /api/users and "patch".
#   `api_base` - where this machine reaches the app (default http://127.0.0.1:<port>; <KEY>_API_BASE in the environment overrides it).
#   `hidden`   - Administrators see every app, except one marked `"hidden": True`: that app keeps running and keeps its address (and may
#                still use the shared menu), but is left off the landing page and every menu's apps list for everyone (flights, which
#                Evan does not use).
# `catalog_problems()` below says what is wrong with an entry; tests/test_catalog.py fails on any.
APPS = [
    {"key": "lists", "name": "Lists", "host": "lists.evancooperman.com", "port": 8030, "icon": "list",
     "blurb": "Gift ideas, shopping lists, anything worth keeping track of.", "access": "member",
     "repo": "lists", "database": "gifts.db", "users": {"route": "/api/admin/users", "revoke": "action"}},
    {"key": "trips", "name": "Trips", "host": "trips.evancooperman.com", "port": 8060, "icon": "compass",
     "blurb": "Plan trips: places, activities, stays and the days between.", "access": "member",
     "repo": "trip-planning", "database": "trips.db", "users": {"route": "/api/admin/users", "revoke": "action"}},
    {"key": "time", "name": "Time", "host": "time.evancooperman.com", "port": 8010, "icon": "calendar",
     "blurb": "Time management.", "access": "member", "repo": "time-management", "database": "tasks.db"},
    {"key": "plans", "name": "Plans", "host": "plans.evancooperman.com", "port": 8020, "icon": "users",
     "blurb": "Places and ideas to do, saved from around the web.", "access": "member", "repo": "social-planning", "database": "ideas.db"},
    {"key": "finances", "name": "Finances", "host": "finances.evancooperman.com", "port": 8080, "icon": "wallet",
     "blurb": "The household budget.", "access": "member", "repo": "finances", "database": "finances.db"},
    # Jobs is the resume repo's ADMIN app (8041), not the public resume site (8040).
    {"key": "resume", "name": "Jobs", "host": "jobs.evancooperman.com", "port": 8041, "icon": "briefcase",
     "blurb": "Collect jobs, see how well each fits you, and get a resume and cover letter made for each.", "access": "member",
     "repo": "resume", "database": "access.db"},
    {"key": "sales", "name": "Sales", "host": "sell.evancooperman.com", "port": 8100, "icon": "tag",
     "blurb": "What is for sale, who asked first, and when they pick it up.", "access": "member", "repo": "sales", "database": "sales.db"},
    {"key": "bookmarks", "name": "Bookmarks", "host": "bookmarks.evancooperman.com", "port": 8110, "icon": "link",
     "blurb": "Every bookmark from every browser and profile, in one place.", "access": "member", "repo": "bookmarks",
     "database": "bookmarks.db"},
    {"key": "flights", "name": "Flights", "host": "flights.evancooperman.com", "port": 8050, "icon": "plane",
     "blurb": "Flight market agents.", "access": "admin", "hidden": True},
]

DEFAULT_USERS = {"route": "/api/users", "revoke": "patch"}
for _app in APPS:  # fill in what an entry leaves out, so the rest of the code can read every field
    _app.setdefault("api_base", os.environ.get(f"{_app['key'].upper()}_API_BASE", f"http://127.0.0.1:{_app['port']}"))
    if _app["access"] == "member":
        _app.setdefault("users", dict(DEFAULT_USERS))

# Where the dashboard asks a "member" app whether someone has an account: the app's own process on this machine
# (never through the internet).
APP_API_BASE = {a["key"]: a["api_base"] for a in APPS if a["access"] == "member"}


def catalog_problems(apps=None) -> list:
    """What is wrong with the catalog, as plain sentences (an empty list means it is fine). Run by tests/test_catalog.py, so a bad
    entry stops the deploy instead of showing up as a broken tile."""
    from urllib.parse import urlparse

    apps = APPS if apps is None else apps
    problems = []
    for field in ("key", "name", "host", "port", "icon", "blurb", "access"):
        for a in apps:
            if not a.get(field):
                problems.append(f"{a.get('key') or a.get('name') or '(an entry)'} has no {field}")
    for field in ("key", "name", "host", "port"):
        seen = {}
        for a in apps:
            value = a.get(field)
            if value in seen:
                problems.append(f"{a.get('key')} and {seen[value]} share the same {field} ({value})")
            seen.setdefault(value, a.get("key"))
    for a in apps:
        who = a.get("key")
        if a.get("access") not in ("member", "admin"):
            problems.append(f"{who}: access must be 'member' or 'admin', not {a.get('access')!r}")
        if not isinstance(a.get("port"), int):
            problems.append(f"{who}: port must be a number")
        if "/" in str(a.get("host", "")) or ":" in str(a.get("host", "")):
            problems.append(f"{who}: host is a bare hostname (no scheme, port or path)")
        if a.get("access") != "member":
            continue
        if not a.get("repo") or not a.get("database"):
            problems.append(f"{who}: a member app needs its repo folder and its database file (for the Add-box suggestions)")
        users = a.get("users") or {}
        if not str(users.get("route", "")).startswith("/api/") or users.get("revoke") not in ("patch", "action"):
            problems.append(f"{who}: users needs a route under /api/ and revoke of 'patch' or 'action'")
        if urlparse(a.get("api_base") or "").hostname not in ("127.0.0.1", "localhost"):
            problems.append(f"{who}: api_base must be on this machine (the person's cookie is sent there), not {a.get('api_base')}")
    return problems


# How often (at most) the administrator is told about new requests for access: one message for everything asked since the last
# one, instead of one per request. The Users page and the home page's count are always up to date regardless.
REQUEST_DIGEST_MINUTES = max(1, int(os.environ.get("REQUEST_DIGEST_MINUTES", "5")))
APP_CHECK_TIMEOUT = 2  # seconds; an app that does not answer in time is left off the page


def nav_origins() -> set:
    """The pages allowed to read GET /api/apps from the browser (cross-origin, with the person's cookie): the apps' own addresses and the
    dashboard's. Never a wildcard: the answer is about the signed-in person, so only our own pages may read it."""
    hosts = {a["host"] for a in APPS} | {"dashboard.evancooperman.com"}
    if ENV == "production":
        return {f"https://{h}" for h in hosts}
    ports = {a["port"] for a in APPS} | {8090}
    return {f"http://{name}:{port}" for port in ports for name in ("localhost", "127.0.0.1")}


def visible_apps() -> list:
    """The apps to show anyone (see `hidden` above)."""
    return [a for a in APPS if not a.get("hidden")]


def app_url(app: dict) -> str:
    return f"https://{app['host']}/" if ENV == "production" else f"http://localhost:{app['port']}/"


# The central Users page (app/people.py) drives each member app's own administrator routes, as the signed-in administrator
# (their own session cookie, sent to the fixed localhost addresses above and nowhere else): each entry's `users` in the catalog.
APP_USERS = {a["key"]: a["users"] for a in APPS if a["access"] == "member"}
APP_CALL_TIMEOUT = 10  # seconds, for changes (a slow app is reported, not waited on forever)

# First and last names (the dashboard is where they live; the apps' Add-box suggestions read this file read-only). Never
# needed to sign in. Kept in the dashboard's own folder so shared_python.directory finds it next to the other apps.
PEOPLE_DB = os.environ.get("PEOPLE_DB") or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "people.db")

# Where the email tells a newly added person to go.
DASHBOARD_URL = "https://dashboard.evancooperman.com/" if ENV == "production" else f"http://localhost:{PORT}/"
