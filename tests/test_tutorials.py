"""Finished tutorials, kept once on the dashboard per person and app, so the checkmarks follow a person to every device."""
import pytest

from app import tutorials
from tests.test_home import client, id_token, key, production  # noqa: F401 - fixtures


# --- keeping them ----------------------------------------------------------------------------------------------------------------


def test_finished_tutorials_are_kept_per_person_and_app_with_the_first_time():
    tutorials.mark("Ann@Example.com", "sales", ["around"], now=1_000_000)
    tutorials.mark("ann@example.com", "sales", ["around", "pickups"], now=2_000_000)  # a repeat keeps the first time
    tutorials.mark("ann@example.com", "lists", ["around"], now=3_000_000)
    tutorials.mark("bob@example.com", "sales", ["work-a-person"], now=4_000_000)
    assert tutorials.done("ann@example.com", "sales") == {"around": "1970-01-12T13:46:40Z", "pickups": "1970-01-24T03:33:20Z"}
    assert list(tutorials.done("ann@example.com", "lists")) == ["around"]  # the same id in another app is another tutorial
    assert list(tutorials.done("bob@example.com", "sales")) == ["work-a-person"]
    assert tutorials.done("carol@example.com", "sales") == {}


def test_reset_forgets_one_app_for_one_person_only():
    tutorials.mark("ann@example.com", "sales", ["around"])
    tutorials.mark("ann@example.com", "lists", ["around"])
    tutorials.mark("bob@example.com", "sales", ["around"])
    tutorials.reset("ann@example.com", "sales")
    assert tutorials.done("ann@example.com", "sales") == {}
    assert tutorials.done("ann@example.com", "lists") != {} and tutorials.done("bob@example.com", "sales") != {}


def test_bad_apps_ids_and_floods_are_refused():
    for app_key, ids in [("nowhere", ["around"]), ("sales", ["has space"]), ("sales", ["<script>"]), ("sales", ["x" * 61]), ("sales", [3])]:
        with pytest.raises(ValueError):
            tutorials.mark("ann@example.com", app_key, ids)
    with pytest.raises(ValueError):
        tutorials.mark("ann@example.com", "sales", [f"t{n}" for n in range(tutorials.MAX_PER_APP + 1)])
    assert tutorials.done("ann@example.com", "sales") == {}


# --- the routes an app calls (shared_python.tutorial_progress) --------------------------------------------------------------------


def test_an_app_reads_marks_and_resets_for_the_person_whose_cookie_it_forwards(production, key):  # noqa: F811
    production.cookies.set("oidc_session", id_token(key, "ann@example.com"))
    assert production.get("/internal/tutorials/sales").json() == {"done": {}}
    got = production.post("/internal/tutorials/sales", json={"done": ["around", "pickups"]})
    assert got.status_code == 200 and sorted(got.json()["done"]) == ["around", "pickups"]
    assert got.headers["cache-control"] == "no-store"
    assert sorted(production.get("/internal/tutorials/sales").json()["done"]) == ["around", "pickups"]
    production.cookies.set("oidc_session", id_token(key, "bob@example.com"))
    assert production.get("/internal/tutorials/sales").json() == {"done": {}}  # another person sees none of ann's
    production.cookies.set("oidc_session", id_token(key, "ann@example.com"))
    assert production.delete("/internal/tutorials/sales").json() == {"done": {}}
    assert production.get("/internal/tutorials/sales").json() == {"done": {}}


def test_the_routes_refuse_the_internet_strangers_and_bad_input(production, key):  # noqa: F811
    production.cookies.set("oidc_session", id_token(key, "ann@example.com"))
    internet = {"Cf-Connecting-Ip": "203.0.113.5"}
    assert production.get("/internal/tutorials/sales", headers=internet).status_code == 404
    assert production.post("/internal/tutorials/sales", json={"done": ["around"]}, headers=internet).status_code == 404
    assert production.delete("/internal/tutorials/sales", headers=internet).status_code == 404
    assert production.get("/internal/tutorials/nowhere").status_code == 400
    assert production.post("/internal/tutorials/sales", json={"done": ["no spaces please"]}).status_code == 400
    assert production.post("/internal/tutorials/sales", json={"done": [f"t{n}" for n in range(51)]}).status_code == 422  # one call, at most 50
    production.cookies.clear()
    assert production.get("/internal/tutorials/sales").status_code == 401
    assert production.post("/internal/tutorials/sales", json={"done": ["around"]}).status_code == 401
    assert tutorials.done("ann@example.com", "sales") == {}
