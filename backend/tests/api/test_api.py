"""API tests against the real catalogue / trained artifacts and a temporary SQLite database."""

from __future__ import annotations

import io

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from recsys.config import PathsConfig, Settings

pytestmark = pytest.mark.real_data


@pytest.fixture(scope="module")
def client(tmp_path_factory, settings):
    serving = settings.p.models_dir / "serving"
    if not (serving / "manifest.json").exists() or not (serving / "catalog_index.json").exists():
        pytest.skip("serving artifacts not found (run `uv run recsys pipeline`)")
    tmp = tmp_path_factory.mktemp("api")
    # The university import writes under raw_dir: point it at a temporary copy-free directory whose other
    # sources are read from the real raw_dir would be complex, so the import test only checks validation.
    test_settings = Settings(**{**settings.model_dump(), "paths": PathsConfig(**{**settings.paths.model_dump(),
                                                                                  "db_path": tmp / "test.db"})})
    with TestClient(create_app(test_settings)) as c:
        yield c


@pytest.fixture(scope="module")
def options(client):
    r = client.get("/api/meta/options")
    assert r.status_code == 200
    return r.json()


def _new_user(client, name="Test student") -> dict:
    r = client.post("/api/users", json={"display_name": name})
    assert r.status_code == 201, r.text
    return r.json()


def _career(options, word: str) -> str:
    for c in options["careers"]:
        rid, title = c.split("|", 1)
        if word.lower() in title.lower():
            return rid
    pytest.skip(f"no O*NET career containing {word!r}")


@pytest.fixture(scope="module")
def student(client, options):
    user = _new_user(client, "CS student")
    profile = {
        "university": "Test University", "department": "Computer Science", "degree_program": "BSc Computer Science",
        "academic_year": 2, "semester": 3, "interests": ["machine learning", "data analysis"],
        "skills_have": [{"name": "Python", "level": 3}], "skills_want": ["statistics", "SQL"],
        "career_goals": [_career(options, "data scientist")], "weekly_hours": 12, "languages": ["en"],
    }
    r = client.put(f"/api/users/{user['id']}/profile?complete=true", json=profile)
    assert r.status_code == 200, r.text
    assert r.json()["onboarding_done"]
    return r.json()


def test_health(client):
    body = client.get("/api/health").json()
    assert body["status"] == "ok", body
    assert body["engine_loaded"] and body["catalog_loaded"] and body["n_resources"] > 1000


def test_options_come_from_data(options):
    assert "Computer Science" in options["departments"]
    assert {"mooc_course", "ocw_course", "book", "paper", "career", "technology", "skill"} <= set(
        options["resource_types"])
    assert "Python" in options["technologies"]


def test_user_crud_and_validation(client):
    user = _new_user(client, "Aysel")
    assert client.get(f"/api/users/{user['id']}").json()["display_name"] == "Aysel"
    assert any(u["id"] == user["id"] for u in client.get("/api/users").json())
    assert client.post("/api/users", json={"display_name": ""}).status_code == 422
    assert client.post("/api/users", json={"display_name": "   "}).status_code == 422
    assert client.get("/api/users/999999").status_code == 404
    bad = client.put(f"/api/users/{user['id']}/profile", json={"career_goals": ["onet:00-0000.00"]})
    assert bad.status_code == 422
    assert client.put(f"/api/users/{user['id']}/profile", json={"semester": 99}).status_code == 422
    assert client.delete(f"/api/users/{user['id']}").status_code == 204
    assert client.get(f"/api/users/{user['id']}").status_code == 404


@pytest.mark.parametrize("rtype", ["ocw_course", "mooc_course", "book", "paper", "career", "technology", "skill"])
def test_recommendations_per_type(client, student, rtype):
    r = client.get(f"/api/users/{student['id']}/recommendations", params={"type": rtype, "k": 6})
    assert r.status_code == 200, r.text
    recs = r.json()
    assert recs, rtype
    assert all(x["resource"]["resource_type"] == rtype for x in recs)
    assert len({x["resource"]["resource_id"] for x in recs}) == len(recs)
    assert all(x["reasons"] for x in recs)


def test_dashboard_marks_missing_university_catalogue(client, student):
    body = client.get(f"/api/users/{student['id']}/dashboard", params={"k": 3}).json()
    sections = {s["type"]: s for s in body["sections"]}
    status = client.get("/api/university/status").json()["status"]
    if status == "awaiting_official_data":
        assert sections["university_course"]["status"] == "awaiting_official_data"
        assert sections["university_course"]["items"] == []
    assert sections["ocw_course"]["status"] == "ok" and sections["ocw_course"]["items"]


def test_feedback_changes_recommendations(client, student):
    url = f"/api/users/{student['id']}"
    first = client.get(f"{url}/recommendations", params={"type": "book", "k": 5}).json()
    rejected = first[0]["resource"]["resource_id"]
    r = client.put(f"{url}/feedback", json={"resource_id": rejected, "status": "rejected"})
    assert r.status_code == 200 and r.json()["status"] == "rejected"
    after = client.get(f"{url}/recommendations", params={"type": "book", "k": 5}).json()
    assert rejected not in {x["resource"]["resource_id"] for x in after}
    assert any(f["resource"]["resource_id"] == rejected for f in client.get(f"{url}/feedback").json())
    assert client.put(f"{url}/feedback", json={"resource_id": "nope:1", "status": "accepted"}).status_code == 404
    assert client.put(f"{url}/feedback", json={"resource_id": rejected, "rating": 9}).status_code == 422
    assert client.delete(f"{url}/feedback", params={"resource_id": rejected}).status_code == 204


def test_skill_gap_and_roadmap(client, student):
    url = f"/api/users/{student['id']}"
    career = student["profile"]["career_goals"][0]
    gap = client.get(f"{url}/skill-gap", params={"career": career}).json()
    assert gap["required"] and 0 <= gap["coverage"] <= 1
    assert any(g["name"] == "Python" and g["have"] for g in gap["required"])
    plan = client.get(f"{url}/roadmap", params={"semesters": 3}).json()
    assert len(plan["semesters"]) == 3
    assert plan["assumptions"]["courses_per_semester"] == 2
    assert all(len(s["courses"]) <= 2 for s in plan["semesters"])
    assert any(s["courses"] for s in plan["semesters"])
    assert client.get(f"{url}/skill-gap", params={"career": "ocw:nope"}).status_code == 404


def test_search_resource_detail_and_similar(client):
    hits = client.get("/api/search", params={"q": "linear algebra", "type": "ocw_course"}).json()["results"]
    assert hits and all(h["resource"]["resource_type"] == "ocw_course" for h in hits)
    rid = hits[0]["resource"]["resource_id"]
    detail = client.get("/api/resource", params={"id": rid}).json()
    assert detail["provenance"]["source"] == "mit_ocw"
    assert "CC BY-NC-SA" in detail["license"]
    sims = client.get("/api/resource/similar", params={"id": rid, "k": 5}).json()
    assert len(sims) == 5 and rid not in {s["resource"]["resource_id"] for s in sims}
    assert client.get("/api/resource", params={"id": "nope:1"}).status_code == 404


def test_browse_filters(client):
    rows = client.get("/api/resources", params={"type": "paper", "department": "Computer Science",
                                                "limit": 10}).json()
    assert rows and all(r["resource_type"] == "paper" and "Computer Science" in r["departments"] for r in rows)
    assert client.get("/api/resources", params={"department": "Astrology"}).status_code == 422


def test_reports_are_served_unchanged(client, settings):
    import json

    for path, name in [("/api/model/evaluation", "model_comparison.json"),
                       ("/api/datasets/report", "dataset_report.json"),
                       ("/api/analytics/oulad", "oulad_analytics.json")]:
        file = settings.p.reports_dir / name
        if not file.exists():
            continue
        assert client.get(path).json() == json.loads(file.read_text(encoding="utf-8"))


def test_university_template_and_rejected_upload(client):
    t = client.get("/api/university/template")
    assert t.status_code == 200 and t.text.startswith("university_id,")
    assert t.text.strip().count("\n") == 0                     # header only, no example courses
    bad = client.post("/api/university/import", files={"file": ("x.txt", io.BytesIO(b"a"), "text/plain")})
    assert bad.status_code == 422
    empty = client.post("/api/university/import",
                        files={"file": ("c.csv", io.BytesIO(t.text.encode()), "text/csv")})
    assert empty.status_code == 422
