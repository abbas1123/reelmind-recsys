"""Academic recommender, skill gap and roadmap on a tiny, clearly synthetic catalogue.

These rows exist only inside the test process (never written to data/); they check ranking logic, filters,
feedback handling and prerequisite ordering, not recommendation quality.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from sklearn.feature_extraction.text import TfidfVectorizer

from recsys.inference.academic import AcademicRecommender, Feedback, Profile
from recsys.inference.roadmap import build_roadmap


def _row(rid, rtype, title, subjects=(), departments=("Other",), technologies=(), level=None, source="test",
         source_id=None, popularity=1.0, extra=None):
    return {"resource_id": rid, "resource_type": rtype, "source": source, "source_id": source_id or rid,
            "title": title, "description": "", "language": "en", "subjects": list(subjects),
            "departments": list(departments), "level": level, "formats": [], "authors": [], "year": None,
            "url": None, "license": None, "popularity": popularity, "popularity_kind": None, "extra": extra or {},
            "provenance": {}, "technologies": list(technologies)}


@pytest.fixture
def rec(settings):
    rows = [
        _row("c:py", "mooc_course", "Python programming basics", ["Programming"], ["Computer Science"], ["Python"],
             level="introductory", source="mooccubex", source_id="C_1"),
        _row("c:ml", "mooc_course", "Machine learning with Python", ["Machine Learning"], ["Computer Science"],
             ["Python"], level="advanced", source="mooccubex", source_id="C_2"),
        _row("c:poem", "mooc_course", "Classical poetry appreciation", ["Literature"],
             ["Humanities & Social Sciences"], level="introductory"),
        _row("o:calc", "ocw_course", "Calculus", ["Mathematics"], ["Mathematics"], level="undergraduate"),
        _row("b:py", "book", "Learning Python", ["Programming"], ["Computer Science"], ["Python"]),
        _row("b:math", "book", "Mathematics for everyone", ["Mathematics"], ["Mathematics"]),
        _row("p:dl", "paper", "Deep learning", ["Machine Learning"], ["Computer Science"]),
        _row("onet:ds", "career", "Data Scientists", ["Mathematics", "Programming"], ["Data Science"],
             source="onet", source_id="15-2051.00"),
        _row("onet:poet", "career", "Poets and Writers", ["Literature"], ["Humanities & Social Sciences"],
             source="onet", source_id="27-3043.00"),
        _row("tech:py", "technology", "Python", ["Programming"], ["Computer Science"], extra={"hot_technology": True}),
        _row("skill:math", "skill", "Mathematics", ["Mathematics"], ["Mathematics"]),
    ]
    cat = pd.DataFrame(rows)
    cat["text"] = cat["title"] + ". " + cat["subjects"].map(" ".join)
    vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4))
    matrix = vec.fit_transform(cat["text"]).astype(np.float32).tocsr()
    req = pd.DataFrame([
        {"soc_code": "15-2051.00", "kind": "knowledge", "element_id": "2.C.4.a", "element": "Mathematics",
         "importance": 4.5, "level": 5.0, "hot": False, "in_demand": False},
        {"soc_code": "15-2051.00", "kind": "skill", "element_id": "2.A.1.a", "element": "Reading Comprehension",
         "importance": 2.0, "level": 3.0, "hot": False, "in_demand": False},
        {"soc_code": "15-2051.00", "kind": "technology", "element_id": "t1", "element": "Python",
         "importance": np.nan, "level": np.nan, "hot": True, "in_demand": True},
    ])
    prereq = pd.DataFrame([{"from_course": "C_1", "to_course": "C_2", "support": 5, "reverse_support": 0}])
    return AcademicRecommender(settings, cat, None, req, prereq, None, vec, matrix)


def test_profile_from_dict_ignores_unknown_keys():
    p = Profile.from_dict({"department": "Computer Science", "interests": ["AI"], "password": "x", "semester": None})
    assert p.department == "Computer Science" and p.interests == ["AI"] and p.semester is None


def test_feedback_polarity():
    assert Feedback("a", "accepted").positive and Feedback("a", "rated", 5).positive
    assert Feedback("a", "rejected").negative and Feedback("a", "rated", 1).negative
    assert not Feedback("a", "rated", 3).positive and not Feedback("a", "rated", 3).negative


def test_recommend_filters_type_and_ranks_matching_interest_first(rec):
    p = Profile(department="Computer Science", interests=["Programming"], skills_want=["Python"])
    out = rec.recommend(p, resource_type="mooc_course", k=3)
    ids = [r["resource_id"] for r in out]
    assert set(ids) <= {"c:py", "c:ml", "c:poem"}
    assert ids.index("c:poem") == len(ids) - 1
    assert all(r["reasons"] for r in out)


def test_recommend_excludes_items_with_feedback(rec):
    p = Profile(interests=["Programming"])
    fb = [Feedback("c:py", "rejected"), Feedback("c:ml", "completed")]
    ids = [r["resource_id"] for r in rec.recommend(p, fb, "mooc_course", k=5)]
    assert "c:py" not in ids and "c:ml" not in ids


def test_department_filter(rec):
    ids = [r["resource_id"] for r in rec.recommend(Profile(), None, None, k=10, department="Mathematics")]
    assert ids and all("Mathematics" in rec.row(i)["departments"] for i in ids)


def test_skill_gap_uses_onet_importance_threshold(rec):
    p = Profile(skills_have=[{"name": "Python", "level": 3}])
    gap = rec.skill_gap(p, "onet:ds")
    names = {g["name"]: g for g in gap["required"]}
    assert "Reading Comprehension" not in names          # importance 2.0 < 3.0
    assert names["Python"]["have"] and names["Python"]["your_level"] == 3
    assert not names["Mathematics"]["have"]
    assert gap["coverage"] == 0.5


def test_careers_carry_skill_match(rec):
    out = rec.recommend_careers(Profile(interests=["Mathematics"]), k=2)
    assert {r["resource_id"] for r in out} == {"onet:ds", "onet:poet"}
    ds = next(r for r in out if r["resource_id"] == "onet:ds")
    assert "Mathematics" in ds["skill_match"]["missing"]


def test_recommend_skills_lists_missing_career_skills(rec):
    out = rec.recommend_skills(Profile(career_goals=["onet:ds"]), k=5)
    assert [r["resource_id"] for r in out] == ["skill:math"]


def test_keyword_search_and_type_filter(rec):
    hits = rec.search("python", "keyword", k=10)
    assert hits and hits[0][0] in {"c:py", "b:py", "tech:py", "c:ml"}
    assert [rid for rid, _ in rec.search("python", "keyword", "book")] == ["b:py"]


def test_prerequisites_from_graph(rec):
    out = rec.prerequisites_for("c:ml")
    assert [e["resource_id"] for e in out["from_graph"]] == ["c:py"]


def test_roadmap_capacity_and_prerequisite_order(rec):
    p = Profile(career_goals=["onet:ds"], skills_want=["Python"], weekly_hours=12, semester=3)
    plan = build_roadmap(rec, p, semesters=3)
    assert plan["assumptions"]["courses_per_semester"] == 2       # floor(12 / 6)
    assert [s["semester"] for s in plan["semesters"]] == [3, 4, 5]
    order = [c["resource_id"] for s in plan["semesters"] for c in s["courses"]] + \
            [x["resource_id"] for x in plan["later"]]
    if "c:py" in order and "c:ml" in order:
        assert order.index("c:py") < order.index("c:ml")
    assert all(len(s["courses"]) <= 2 for s in plan["semesters"])


def test_resources_for_skill_lists_each_title_once(rec):
    # A second run of the same course (same title, other id) must not fill a second slot.
    dup = rec.catalog[rec.catalog["resource_id"] == "c:py"].assign(resource_id="c:py2", source_id="C_9")
    cat = pd.concat([rec.catalog, dup], ignore_index=True)
    vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4))
    matrix = vec.fit_transform(cat["text"]).astype(np.float32).tocsr()
    rec2 = AcademicRecommender(rec.settings, cat, None, rec.requirements, rec.prereq, None, vec, matrix)
    out = rec2.resources_for_skill("Python", Profile(), k=3, types=("mooc_course",))
    titles = [rec2.row(r["resource_id"])["title"] for r in out]
    assert "Python programming basics" in titles
    assert len(titles) == len(set(titles))


def test_skill_gap_flags_occupation_without_skill_ratings(rec):
    gap = rec.skill_gap(Profile(), "onet:ds")
    assert gap["skills_rated"] is True
    tech_only = rec.requirements[rec.requirements["kind"] == "technology"].assign(soc_code="27-3043.00")
    rec2 = AcademicRecommender(rec.settings, rec.catalog, None, pd.concat([rec.requirements, tech_only]),
                               rec.prereq, None, rec.tfidf, rec.tfidf_matrix)
    gap2 = rec2.skill_gap(Profile(), "onet:poet")
    assert gap2["skills_rated"] is False
    assert all(r["kind"] == "technology" for r in gap2["required"])
    assert "no skill/knowledge ratings" in gap2["basis"]
