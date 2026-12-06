"""Personalised semester and long-term learning roadmap.

Planning procedure (deterministic, every step explained in the output):

1. **Targets** — the skill gap of the student's target career (O*NET), or, without a career goal,
   the skills the student wants to acquire.
2. **Candidates** — for each missing skill/technology, the courses and books that teach it
   (``AcademicRecommender.resources_for_skill``), plus the student's top personalised courses.
   Official university electives are preferred when an institution has imported its catalogue.
3. **Ordering** — evidence-based prerequisites first (MOOCCubeX concept-prerequisite edges between
   the selected courses), then by stated level (introductory/undergraduate before graduate), then by
   the importance of the skill they cover.
4. **Packing** — courses per semester = floor(weekly hours / ``hours_per_course_week``), at least 1,
   plus one reading (book) per semester. ``hours_per_course_week`` is a stated planning assumption
   (default 6 h/week per course, adjustable), not a measured course workload: the sources do not
   publish reliable workloads.

The roadmap is a suggestion to discuss with an academic advisor, not an official study plan.
"""

from __future__ import annotations

import math
from typing import Any

from recsys.inference.academic import COURSE_TYPES, LEVEL_ORDER, AcademicRecommender, Profile


def _level_rank(level: str | None) -> int:
    return LEVEL_ORDER.get(level or "", 1)


def build_roadmap(rec: AcademicRecommender, profile: Profile, career: str | None = None, semesters: int | None = None,
                  weekly_hours: float | None = None, max_targets: int = 10) -> dict[str, Any]:
    hours = float(weekly_hours or profile.weekly_hours or 10)
    per_course = rec.cfg.hours_per_course_week
    capacity = max(1, math.floor(hours / per_course))
    if semesters is None:
        current = profile.semester or 1
        semesters = max(2, min(4, 8 - current + 1))
    career = career or next((g for g in profile.career_goals if rec.has(g)), None)

    targets: list[dict[str, Any]] = []
    basis: str
    wanted = [{"name": s, "kind": "wanted", "importance": None} for s in profile.skills_want]
    if career:
        gap = rec.skill_gap(profile, career, top=40)
        missing = [g for g in gap["required"] if not g["have"]]
        skills = sorted((g for g in missing if g["kind"] != "technology"), key=lambda g: -(g["importance"] or 0))
        tech = [g for g in missing if g["kind"] == "technology" and g.get("hot_technology")]
        # The student's own wishes first, then the career gap: skills by importance interleaved with hot technologies.
        interleaved = [x for pair in zip(skills, tech, strict=False) for x in pair] + skills[len(tech):] + tech[len(skills):]
        have = {w["name"].lower() for w in wanted}
        targets = wanted + [g for g in interleaved if g["name"].lower() not in have]
        basis = f"skills you want to acquire + skill gap for “{gap['title']}” (O*NET)" if wanted else             f"skill gap for “{gap['title']}” (O*NET)"
    else:
        targets = wanted
        basis = "skills you want to acquire"
    targets = targets[:max_targets]

    have_uni = bool((rec.types == "university_course").any())
    course_types = ("university_course",) + tuple(t for t in COURSE_TYPES if t != "university_course") \
        if have_uni else COURSE_TYPES
    chosen: dict[str, dict[str, Any]] = {}
    books: list[dict[str, Any]] = []
    for prio, t in enumerate(targets):
        for rank, r in enumerate(rec.resources_for_skill(t["name"], profile, k=2, types=course_types,
                                                          strict_language=True)):
            entry = chosen.setdefault(r["resource_id"], {"resource_id": r["resource_id"], "covers": [],
                                                         "priority": prio, "rank": rank, "reasons": r["reasons"]})
            entry["covers"].append(t["name"])
            entry["priority"] = min(entry["priority"], prio)
            entry["rank"] = min(entry["rank"], rank)
        for r in rec.resources_for_skill(t["name"], profile, k=1, types=("book",), strict_language=True):
            if all(b["resource_id"] != r["resource_id"] for b in books):
                books.append({"resource_id": r["resource_id"], "covers": [t["name"]], "reasons": r["reasons"]})
    for r in rec.recommend(profile, None, None, k=capacity * semesters)[: capacity * semesters]:
        row = rec.row(r["resource_id"])
        if profile.languages and row["language"] and row["language"] not in profile.languages:
            continue
        if row["resource_type"] in COURSE_TYPES and r["resource_id"] not in chosen:
            chosen[r["resource_id"]] = {"resource_id": r["resource_id"], "covers": [], "priority": len(targets),
                                        "rank": 2, "reasons": r["reasons"]}

    # The same course can exist twice (e.g. two OCW runs of one subject): keep the first by priority.
    seen_titles: dict[str, str] = {}
    for rid in sorted(chosen, key=lambda r: chosen[r]["priority"]):
        title = " ".join(str(rec.row(rid)["title"]).lower().split())
        if title in seen_titles:
            chosen[seen_titles[title]]["covers"] = sorted(set(chosen[seen_titles[title]]["covers"]) | set(chosen[rid]["covers"]))
            del chosen[rid]
        else:
            seen_titles[title] = rid

    # Ordering: prerequisite edges among chosen MOOCCubeX courses, then breadth (every target's best course
    # before any target's second course), then level, then priority.
    ids = list(chosen)
    src = {rid: rec.row(rid)["source_id"] for rid in ids if rec.row(rid)["source"] == "mooccubex"}
    before: dict[str, set[str]] = {rid: set() for rid in ids}
    if not rec.prereq.empty and src:
        inv = {v: k for k, v in src.items()}
        sub = rec.prereq[rec.prereq["from_course"].isin(inv) & rec.prereq["to_course"].isin(inv)]
        for e in sub.itertuples(index=False):
            before[inv[e.to_course]].add(inv[e.from_course])
            chosen[inv[e.to_course]].setdefault("after", []).append(inv[e.from_course])
    remaining = set(ids)
    ordered: list[str] = []
    while remaining:
        ready = [r for r in remaining if not (before[r] & remaining)] or list(remaining)  # break cycles
        ready.sort(key=lambda r: (chosen[r]["rank"], _level_rank(rec.row(r)["level"]), chosen[r]["priority"], r))
        ordered.append(ready[0])
        remaining.remove(ready[0])

    plan = []
    for s in range(semesters):
        items = ordered[s * capacity:(s + 1) * capacity]
        reading = books[s] if s < len(books) else None
        plan.append({"semester": (profile.semester or 1) + s, "courses": [chosen[i] for i in items],
                     "reading": reading, "skills": sorted({c for i in items for c in chosen[i]["covers"]})})
    later = [chosen[i] for i in ordered[semesters * capacity:]] + books[semesters:]
    covered = {c for p in plan for c in p["skills"]} | {c for p in plan if p["reading"] for c in p["reading"]["covers"]}
    return {
        "career": career, "basis": basis, "semesters": plan, "later": later[:12],
        "targets": targets, "uncovered_targets": [t["name"] for t in targets if t["name"] not in covered],
        "assumptions": {"weekly_hours": hours, "hours_per_course_week": per_course, "courses_per_semester": capacity,
                        "official_electives_available": have_uni},
        "note": "Suggested plan built from real catalogue data and O*NET requirements. Workload per course is a "
                "planning assumption. Discuss it with your academic advisor; MIT OCW and MOOCCubeX courses are "
                "external materials, not electives of your university.",
    }
