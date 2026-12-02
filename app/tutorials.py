"""Which tutorials each person has finished, per app, kept once here so the checkmarks follow them to every device and browser.

The tutorials run in each app's pages (shared-assets' tutorial.js). When one is finished the page tells its own app, which passes it on
(shared_python.tutorial_progress -> /internal/tutorials/<app>, with the person's own session cookie), and the menu reads the same back.
Only names of tutorials and times are kept, never anything the person typed. A tutorial's id is unique within its app (Sales' "around"),
so a row is (person, app, tutorial)."""
import re
import sqlite3
import time
from contextlib import closing
from typing import Dict, Iterable, Optional

from . import config

DASHBOARD_KEY = "dashboard"
TUTORIAL_ID = re.compile(r"^[\w-]{1,60}$")
MAX_PER_APP = 200  # far more than any app will have; a bound so a broken page cannot fill the table


def app_keys() -> set:
    return {a["key"] for a in config.APPS} | {DASHBOARD_KEY}


def _connect() -> sqlite3.Connection:
    connection = sqlite3.connect(config.PEOPLE_DB, timeout=5)
    connection.row_factory = sqlite3.Row
    connection.execute(
        "CREATE TABLE IF NOT EXISTS tutorials_done (email TEXT NOT NULL, app TEXT NOT NULL, tutorial TEXT NOT NULL, done_at INTEGER NOT NULL, "
        "PRIMARY KEY (email, app, tutorial))"
    )
    return connection


def _check_app(app_key: str) -> str:
    if app_key not in app_keys():
        raise ValueError("That isn't an app.")
    return app_key


def _iso(seconds: int) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(seconds))


def done(email: str, app_key: str) -> Dict[str, str]:
    """{tutorial id: when it was first finished} for one person in one app."""
    _check_app(app_key)
    with closing(_connect()) as connection:
        rows = connection.execute(
            "SELECT tutorial, done_at FROM tutorials_done WHERE email = ? AND app = ? ORDER BY done_at", (email.strip().lower(), app_key)
        ).fetchall()
    return {row["tutorial"]: _iso(row["done_at"]) for row in rows}


def mark(email: str, app_key: str, tutorial_ids: Iterable[str], now: Optional[float] = None) -> Dict[str, str]:
    """Record these as finished (a repeat keeps the first time) and return everything finished in that app. ValueError for a bad id."""
    _check_app(app_key)
    ids = list(dict.fromkeys(tutorial_ids))
    for tutorial_id in ids:
        if not isinstance(tutorial_id, str) or not TUTORIAL_ID.match(tutorial_id):
            raise ValueError("That isn't a tutorial.")
    email = email.strip().lower()
    stamp = int(time.time() if now is None else now)
    with closing(_connect()) as connection:
        have = connection.execute("SELECT COUNT(*) FROM tutorials_done WHERE email = ? AND app = ?", (email, app_key)).fetchone()[0]
        if have + len(ids) > MAX_PER_APP:
            raise ValueError("That is more tutorials than this app has.")
        connection.executemany(
            "INSERT OR IGNORE INTO tutorials_done (email, app, tutorial, done_at) VALUES (?, ?, ?, ?)", [(email, app_key, t, stamp) for t in ids]
        )
        connection.commit()
    return done(email, app_key)


def reset(email: str, app_key: str) -> None:
    """Forget every checkmark this person has in one app (the menu's Reset checkmarks)."""
    _check_app(app_key)
    with closing(_connect()) as connection:
        connection.execute("DELETE FROM tutorials_done WHERE email = ? AND app = ?", (email.strip().lower(), app_key))
        connection.commit()
