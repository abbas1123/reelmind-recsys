"""MOOCCubeX (Yu et al., CIKM 2021) — primary behavioural dataset.

Repository: https://github.com/THU-KEG/MOOCCubeX · paper: https://doi.org/10.1145/3459637.3482010
Files are served from ``https://lfs.aminer.cn/misc/moocdata/data/mooccube2/``.

What is used (inspected sizes in ``FILES``; the full repository is > 30 GB):

* ``entities/course.json`` — courses: name, about, field, prerequisites text, resources (videos/exercises).
* ``entities/user.json``   — students: ``course_order`` + ``enroll_time`` = Student -> Course enrolment events.
* ``relations/course-field.json`` — human-annotated discipline labels.
* ``relations/concept-course.txt`` — Course -> Concept links (concept ids embed the discipline).
* ``prerequisites/{cs,math}.json`` — Concept -> Concept prerequisite pairs; only the human labels
  (``ground_truth == 1``) are used, never the model predictions stored next to them.
* ``entities/school.json``, ``entities/teacher.json`` + relations — course provider metadata.

Not used by default (documented in the dataset report): ``user-video.json`` (3.0 GB),
``user-problem.json`` (21 GB), comments, ``paper.json`` (6.9 GB). Video watching and exercise
records would allow graded implicit feedback; the adapter keeps a single, well-understood signal
instead: **an enrolment means the student chose the course**. It does not mean they liked or
completed it, so it is treated as binary implicit feedback (value 1), never as a rating.

Privacy: ``user.json`` contains names, gender, birth year and school. Only the pseudonymous user
id, the course id and the enrolment time are read; nothing else is stored.
"""

from __future__ import annotations

import hashlib
import json
import logging
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from recsys.data.sources.base import (
    Provenance,
    catalog_row,
    http_client,
    iter_jsonl,
    read_fetch_manifest,
    remote_size,
    stream_download,
    write_fetch_manifest,
)
from recsys.data.sources.taxonomy import MOE_FIELD_EN, moe_field_departments

log = logging.getLogger(__name__)

NAME = "mooccubex"
BASE_URL = "https://lfs.aminer.cn/misc/moocdata/data/mooccube2"
REPO_URL = "https://github.com/THU-KEG/MOOCCubeX"
LICENSE = "MOOCCubeX research data (THU-KEG); academic research use, cite Yu et al. 2021"
VERSION = "MOOCCubeX (CIKM 2021 release, files dated 2021-06/11)"
FILES = (
    "entities/course.json", "entities/user.json", "entities/school.json", "entities/teacher.json",
    "relations/course-field.json", "relations/concept-course.txt", "relations/course-school.txt",
    "relations/course-teacher.txt", "prerequisites/cs.json", "prerequisites/math.json",
)
_NO_PREREQ = {"", "无", "无。", "暂无", "没有", "无要求", "无特殊要求", "none", "None"}


def source_dir(raw_dir: Path) -> Path:
    return raw_dir / NAME


def download(raw_dir: Path, force: bool = False) -> dict[str, Any]:
    d = source_dir(raw_dir)
    sizes: dict[str, int | None] = {}
    with http_client(timeout=600) as client:
        for rel in FILES:
            url = f"{BASE_URL}/{rel}"
            expected = remote_size(client, url)
            dest = d / rel
            if force and dest.exists():
                dest.unlink()
            sizes[rel] = stream_download(client, url, dest, expected)
    info = {"source": NAME, "base_url": BASE_URL, "files": sizes, "version": VERSION, "license": LICENSE}
    write_fetch_manifest(d, info)
    return info


def course_key(raw_id: Any) -> str:
    """Course ids appear as 'C_584313' (entities) and 584313 (user.json, course-field.json)."""
    s = str(raw_id)
    return s if s.startswith("C_") else f"C_{s}"


# ------------------------------------------------------------------ catalog
def _concepts_by_course(d: Path) -> dict[str, list[str]]:
    out: dict[str, list[str]] = defaultdict(list)
    with (d / "relations/concept-course.txt").open(encoding="utf-8") as fh:
        for line in fh:
            parts = line.rstrip("\n").split("\t")
            if len(parts) == 2:
                out[parts[1]].append(parts[0])
    return out


def _concept_field(concept_id: str) -> str | None:
    """'K_晶体三极管组态放大器_电子科学与技术' -> '电子科学与技术' (format documented by MOOCCubeX)."""
    parts = concept_id.split("_")
    return parts[-1] if len(parts) >= 3 else None


def _concept_name(concept_id: str) -> str:
    parts = concept_id.split("_")
    return "_".join(parts[1:-1]) if len(parts) >= 3 else concept_id


def _lookup(path: Path, key_field: str = "id") -> dict[str, dict[str, Any]]:
    return {r[key_field]: r for r in iter_jsonl(path)} if path.exists() else {}


def _pairs(path: Path) -> dict[str, list[str]]:
    out: dict[str, list[str]] = defaultdict(list)
    if path.exists():
        with path.open(encoding="utf-8") as fh:
            for line in fh:
                a, _, b = line.rstrip("\n").partition("\t")
                if b and b not in out[a]:
                    out[a].append(b)
    return out


def build_catalog(raw_dir: Path, max_concepts: int = 40, min_field_share: float = 0.3) -> pd.DataFrame:
    d = source_dir(raw_dir)
    if not (d / "entities/course.json").exists():
        raise FileNotFoundError(f"MOOCCubeX files missing in {d}. Run `uv run recsys download --source mooccubex`.")
    annotated = {course_key(r["course_id"]): r["field"] for r in iter_jsonl(d / "relations/course-field.json")}
    concepts = _concepts_by_course(d)
    schools, teachers = _lookup(d / "entities/school.json"), _lookup(d / "entities/teacher.json")
    course_school, course_teacher = _pairs(d / "relations/course-school.txt"), _pairs(d / "relations/course-teacher.txt")

    rows = []
    for c in iter_jsonl(d / "entities/course.json"):
        cid = course_key(c["id"])
        transformations = []
        fields = list(dict.fromkeys(c.get("field") or annotated.get(cid) or []))
        field_source = "annotated"
        if not fields and concepts.get(cid):
            counts = Counter(f for f in map(_concept_field, concepts[cid]) if f)
            total = sum(counts.values())
            fields = [f for f, n in counts.most_common(3) if n / total >= min_field_share]
            field_source = "derived from linked concepts"
            transformations.append(f"field derived: concept disciplines with share >= {min_field_share}")
        if not fields:
            field_source = "none"
        resources = c.get("resource") or []
        n_video = sum(1 for r in resources if str(r.get("resource_id", "")).startswith("V_"))
        n_ex = sum(1 for r in resources if str(r.get("resource_id", "")).startswith("Ex_"))
        chapters = list(dict.fromkeys(t[0] for r in resources if (t := r.get("titles")) and t[0]))[:30]
        prereq = (c.get("prerequisites") or "").strip()
        concept_names = list(dict.fromkeys(_concept_name(k) for k in concepts.get(cid, [])))[:max_concepts]
        school_names = [schools[s].get("name_en") or schools[s].get("name") for s in course_school.get(cid, [])
                        if s in schools]
        teacher_names = [teachers[t].get("name_en") or teachers[t].get("name") for t in course_teacher.get(cid, [])
                         if t in teachers]
        departments = sorted({dep for f in fields for dep in moe_field_departments(f)}) or ["Other"]
        rows.append(catalog_row(
            resource_id=f"{NAME}:{cid}", resource_type="mooc_course", source=NAME, source_id=cid,
            title=str(c.get("name") or "").strip(), description=" ".join(str(c.get("about") or "").split()),
            language="zh", subjects=[MOE_FIELD_EN.get(f, f) for f in fields], departments=departments,
            level=None, formats=[f for f, n in (("video", n_video), ("exercises", n_ex)) if n],
            authors=[x for x in [*school_names[:2], *teacher_names[:3]] if x], year=None, url=None,
            license=LICENSE, popularity=float("nan"), popularity_kind="enrollments",
            extra={"fields_zh": fields, "field_source": field_source,
                   "prerequisites_text": None if prereq in _NO_PREREQ else prereq,
                   "n_videos": n_video, "n_exercises": n_ex, "chapters": chapters, "concepts": concept_names,
                   "schools": school_names, "platform": "XuetangX"},
            provenance=Provenance(NAME, cid, REPO_URL, LICENSE, VERSION,
                                  transformations=["discipline labels translated to English for display",
                                                   "disciplines mapped to project departments (rules)",
                                                   *transformations]).as_dict(),
        ))
    df = pd.DataFrame(rows)
    df = df[df["title"].str.len() > 0].drop_duplicates("resource_id").reset_index(drop=True)
    log.info("MOOCCubeX catalog: %d courses (%d annotated fields, %d derived)", len(df),
             int(df["extra"].map(lambda e: e["field_source"] == "annotated").sum()),
             int(df["extra"].map(lambda e: e["field_source"].startswith("derived")).sum()))
    return df


# ----------------------------------------------------------------- behaviour
def enrollments_cache(interim_dir: Path) -> Path:
    return interim_dir / NAME / "enrollments.parquet"


def extract_enrollments(raw_dir: Path, interim_dir: Path, force: bool = False) -> pd.DataFrame:
    """Stream user.json once and keep only (user, course, enrol time). Cached as parquet."""
    cache = enrollments_cache(interim_dir)
    if cache.exists() and not force:
        return pd.read_parquet(cache)
    path = source_dir(raw_dir) / "entities/user.json"
    if not path.exists():
        raise FileNotFoundError(f"{path} missing. Run `uv run recsys download --source mooccubex`.")
    users, courses, times = [], [], []
    stats = Counter()
    with path.open(encoding="utf-8") as fh:
        for line in fh:
            if not line.strip():
                continue
            u = json.loads(line)
            stats["users"] += 1
            order, enrol = u.get("course_order") or [], u.get("enroll_time") or []
            if len(order) != len(enrol):
                stats["users_length_mismatch"] += 1
                continue
            uid = int(str(u["id"]).removeprefix("U_"))
            for c, t in zip(order, enrol, strict=True):
                users.append(uid)
                courses.append(int(c))
                times.append(t)
            if stats["users"] % 500_000 == 0:
                log.info("  user.json: %d users read", stats["users"])
    df = pd.DataFrame({"user_id": np.asarray(users, dtype=np.int64), "course_num": np.asarray(courses, dtype=np.int64),
                       "enroll_time": times})
    # Enrolment times are local platform times (XuetangX, China, UTC+8) without a zone marker.
    ts = pd.to_datetime(df["enroll_time"], errors="coerce", format="%Y-%m-%d %H:%M:%S")
    stats["unparseable_times"] = int(ts.isna().sum())
    # Unit-independent epoch seconds (pandas 3 stores datetimes in microseconds, older versions in nanoseconds).
    epoch = pd.Timestamp("1970-01-01", tz="UTC")
    df["ts"] = (ts.dt.tz_localize("Asia/Shanghai").dt.tz_convert("UTC") - epoch) // pd.Timedelta(seconds=1)
    df = df.drop(columns="enroll_time").dropna(subset=["ts"]).astype({"ts": np.int64})
    cache.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(cache, index=False)
    (cache.parent / "enrollments_stats.json").write_text(json.dumps(dict(stats), indent=2), encoding="utf-8")
    log.info("MOOCCubeX enrolments: %d rows from %d users (%s)", len(df), stats["users"], dict(stats))
    return df


def stable_fraction(ids: np.ndarray, seed: int) -> np.ndarray:
    """Deterministic pseudo-random number in [0, 1) per id (seeded hash), for reproducible sampling."""
    return np.array([int(hashlib.sha256(f"{seed}:{i}".encode()).hexdigest()[:12], 16) / 16**12 for i in ids])


def prerequisite_course_edges(raw_dir: Path, course_ids: set[str], max_concept_courses: int = 30,
                              min_support: int = 3) -> pd.DataFrame:
    """Course -> course prerequisite edges derived from human-labelled concept prerequisites.

    For every labelled pair (a is a prerequisite of b) and every course pair (A covers a, B covers b),
    support(A -> B) += 1. Concepts linked to more than ``max_concept_courses`` courses are too generic
    to order courses and are skipped. An edge is kept when support >= ``min_support`` and the forward
    support exceeds the backward one. The result is evidence for ordering a roadmap, not a curriculum rule.
    """
    d = source_dir(raw_dir)
    by_name: dict[str, set[str]] = defaultdict(set)
    for cid, ks in _concepts_by_course(d).items():
        if cid in course_ids:
            for k in ks:
                by_name[_concept_name(k)].add(cid)
    support: Counter = Counter()
    labelled = 0
    for fname in ("prerequisites/cs.json", "prerequisites/math.json"):
        path = d / fname
        if not path.exists():
            log.warning("%s missing; skipped", path)
            continue
        for r in iter_jsonl(path):
            if r.get("ground_truth") != 1:
                continue
            labelled += 1
            a, b = by_name.get(r["c1"], set()), by_name.get(r["c2"], set())
            if not a or not b or len(a) > max_concept_courses or len(b) > max_concept_courses:
                continue
            for x in a:
                for y in b:
                    if x != y:
                        support[(x, y)] += 1
    rows = [(x, y, n, support.get((y, x), 0)) for (x, y), n in support.items()
            if n >= min_support and n > support.get((y, x), 0)]
    edges = pd.DataFrame(rows, columns=["from_course", "to_course", "support", "reverse_support"])
    log.info("Prerequisite edges: %d course pairs from %d human-labelled concept pairs", len(edges), labelled)
    return edges


def fetched_info(raw_dir: Path) -> dict[str, Any]:
    return read_fetch_manifest(source_dir(raw_dir))
