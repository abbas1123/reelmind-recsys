"""Profile-aware academic & career recommender over the multi-source catalogue.

Signals combined for a candidate resource i (each scaled to [0, 1] within its resource type):

    semantic   cos(profile embedding, resource embedding)   multilingual E5, query/passage prefixes
    overlap    share of the student's declared terms (interests, wanted skills, department, career skills)
               found in the resource's subjects / departments / technologies
    behavior   MOOC courses: collaborative score from the trained model (fold-in of the student's accepted /
               completed MOOCCubeX courses); other types: similarity to resources the student accepted,
               completed, saved or rated highly
    popularity the source's own signal (enrolments, citations, editions, views, occupations), log-scaled

    score = w_sem*semantic + w_overlap*overlap + w_beh*behavior + w_pop*popularity
            + boost * max sim(positive feedback) - penalty * max sim(rejected)
            + small preference boosts (department, language, format, level)

Weights live in ``configs/default.yaml -> academic``. They are a documented heuristic: no public
dataset links free-text student profiles to books, papers or occupations, so they cannot be fitted.
The parts that *can* be evaluated are evaluated offline (collaborative models and content fold-in on
MOOCCubeX, see the model report). Results are diversified with MMR on the embeddings.
Every recommendation carries human-readable reasons derived from the signals that produced it.
"""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass, field
from functools import cached_property
from typing import Any

import joblib
import numpy as np
import pandas as pd

from recsys.config import Settings
from recsys.data.catalog import detect_technologies, load_catalog
from recsys.inference.engine import ArtifactsMissing, RecommendationEngine

log = logging.getLogger(__name__)

POSITIVE = {"accepted", "completed", "saved"}
NEGATIVE = {"rejected"}
COURSE_TYPES = ("university_course", "ocw_course", "mooc_course")
LEARNING_TYPES = ("university_course", "ocw_course", "mooc_course", "book", "paper")
LEVEL_ORDER = {"introductory": 0, "undergraduate": 1, "intermediate": 1, "advanced": 2, "graduate": 3}
_TOKEN = re.compile(r"[\w+#.]+", re.UNICODE)
# E5 cosine similarities are compressed (unrelated texts still score ~0.75-0.8), so "strongly similar"
# thresholds sit high; feedback similarity is rescaled from [SIM_FLOOR, 1] to [0, 1].
SIM_FLOOR = 0.80
SIM_STRONG = 0.88


@dataclass
class Profile:
    """Academic learning profile collected during onboarding (all fields optional)."""

    university: str | None = None
    faculty: str | None = None
    department: str | None = None
    degree_program: str | None = None
    academic_year: int | None = None
    semester: int | None = None
    completed_courses: list[str] = field(default_factory=list)
    current_courses: list[str] = field(default_factory=list)
    academic_interests: list[str] = field(default_factory=list)
    interests: list[str] = field(default_factory=list)
    skills_have: list[dict[str, Any]] = field(default_factory=list)  # {"name": str, "level": 1..5}
    skills_want: list[str] = field(default_factory=list)
    career_goals: list[str] = field(default_factory=list)  # career resource ids or free text
    preferred_formats: list[str] = field(default_factory=list)
    languages: list[str] = field(default_factory=list)
    weekly_hours: float | None = None
    preferred_level: str | None = None

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> Profile:
        known = {k: v for k, v in d.items() if k in cls.__dataclass_fields__ and v is not None}
        return cls(**known)

    def skill_names(self) -> list[str]:
        return [s["name"] if isinstance(s, dict) else str(s) for s in self.skills_have]

    def query_text(self) -> str:
        parts = []
        if self.degree_program or self.department:
            parts.append(f"University student of {self.degree_program or ''} {self.department or ''}".strip())
        if self.interests or self.academic_interests:
            parts.append("Interested in " + ", ".join([*self.academic_interests, *self.interests]))
        if self.skills_want:
            parts.append("Wants to learn " + ", ".join(self.skills_want))
        if self.career_goals:
            parts.append("Career goal: " + ", ".join(g for g in self.career_goals if ":" not in g))
        if self.skill_names():
            parts.append("Already knows " + ", ".join(self.skill_names()))
        if self.current_courses:
            parts.append("Currently studying " + ", ".join(self.current_courses))
        return ". ".join(parts)

    def terms(self) -> list[str]:
        return [t for t in [*self.interests, *self.academic_interests, *self.skills_want] if t]


@dataclass
class Feedback:
    resource_id: str
    action: str           # accepted | rejected | completed | saved | rated | viewed
    value: float | None = None

    @property
    def positive(self) -> bool:
        return self.action in POSITIVE or (self.action == "rated" and (self.value or 0) >= 4)

    @property
    def negative(self) -> bool:
        return self.action in NEGATIVE or (self.action == "rated" and (self.value or 5) <= 2)


def _minmax(v: np.ndarray) -> np.ndarray:
    v = np.asarray(v, dtype=np.float64)
    finite = np.isfinite(v)
    if not finite.any():
        return np.zeros_like(v)
    lo, hi = v[finite].min(), v[finite].max()
    out = np.zeros_like(v) if hi <= lo else (v - lo) / (hi - lo)
    out[~finite] = 0.0
    return out


def _norm(s: str) -> str:
    return " ".join(_TOKEN.findall(s.lower()))


class AcademicRecommender:
    def __init__(self, settings: Settings, catalog: pd.DataFrame, embeddings: np.ndarray | None,
                 requirements: pd.DataFrame | None, prerequisites: pd.DataFrame | None,
                 behavior: RecommendationEngine | None, tfidf: Any | None = None, tfidf_matrix: Any | None = None):
        self.settings = settings
        self.cfg = settings.academic
        self.catalog = catalog.reset_index(drop=True)
        self.emb = embeddings
        self.requirements = requirements if requirements is not None else pd.DataFrame()
        self.prereq = prerequisites if prerequisites is not None else pd.DataFrame()
        self.behavior = behavior
        self.tfidf, self.tfidf_matrix = tfidf, tfidf_matrix
        self.idx = {rid: i for i, rid in enumerate(self.catalog["resource_id"])}
        self.types = self.catalog["resource_type"].to_numpy()
        pop = self.catalog["popularity"].astype(float).to_numpy()
        self.pop_scaled = np.zeros(len(pop))
        for t in np.unique(self.types):
            m = self.types == t
            self.pop_scaled[m] = _minmax(np.log1p(np.nan_to_num(pop[m], nan=0.0)))
        self._doc_terms = [
            {_norm(x) for x in [*r.subjects, *r.departments, *r.technologies]}
            for r in self.catalog[["subjects", "departments", "technologies"]].itertuples(index=False)]
        self._lang = self.catalog["language"].fillna("").to_numpy()
        is_mooc = self.catalog["source"].eq("mooccubex")
        self._mooc_rid = dict(zip(self.catalog.loc[is_mooc, "source_id"], self.catalog.loc[is_mooc, "resource_id"],
                                  strict=True))
        self._mooc_item_of: dict[str, int] = {}
        if behavior is not None:
            for item_id, ext in zip(behavior.items["item_id"], behavior.items["external_ids"], strict=True):
                e = json.loads(ext) if isinstance(ext, str) else ext
                self._mooc_item_of[e["resource_id"]] = int(item_id)

    # ------------------------------------------------------------------ loading
    @classmethod
    def load(cls, settings: Settings, behavior: RecommendationEngine | None = None) -> AcademicRecommender:
        cdir, sdir = settings.p.catalog_dir, settings.p.models_dir / "serving"
        catalog = load_catalog(cdir)
        manifest_path = sdir / "catalog_index.json"
        if not manifest_path.exists():
            raise ArtifactsMissing(f"No catalogue index in {sdir}. Run `uv run recsys index-catalog`.")
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        order = manifest["resource_ids"]
        if list(catalog["resource_id"]) != order:
            catalog = catalog.set_index("resource_id").loc[order].reset_index()
        emb = np.load(sdir / manifest["embeddings_file"]) if manifest.get("embeddings_file") else None
        tf = joblib.load(sdir / "catalog_tfidf.joblib") if (sdir / "catalog_tfidf.joblib").exists() else None
        req = pd.read_parquet(cdir / "requirements.parquet") if (cdir / "requirements.parquet").exists() else None
        pre = pd.read_parquet(cdir / "prerequisites.parquet") if (cdir / "prerequisites.parquet").exists() else None
        return cls(settings, catalog, emb, req, pre, behavior, tf["vectorizer"] if tf else None,
                   tf["matrix"] if tf else None)

    # ------------------------------------------------------------------ helpers
    def has(self, rid: str) -> bool:
        return rid in self.idx

    def row(self, rid: str) -> pd.Series:
        return self.catalog.iloc[self.idx[rid]]

    @property
    def semantic_available(self) -> bool:
        from recsys.models import embeddings as E

        return self.emb is not None and E.is_available(self.settings)

    def embed_query(self, text: str) -> np.ndarray | None:
        if not text.strip() or not self.semantic_available:
            return None
        from recsys.models import embeddings as E

        return E.encode([text], self.settings, kind="query")[0]

    def _keyword_scores(self, text: str) -> np.ndarray:
        if self.tfidf is None or not text.strip():
            return np.zeros(len(self.catalog))
        q = self.tfidf.transform([text])
        return np.asarray((self.tfidf_matrix @ q.T).toarray()).ravel()

    def _profile_vector(self, profile: Profile) -> tuple[np.ndarray, str]:
        text = profile.query_text()
        q = self.embed_query(text)
        if q is not None:
            return self.emb @ q, "semantic"
        return self._keyword_scores(text), "keyword"

    def _overlap(self, profile: Profile, extra_terms: list[str] | None = None) -> tuple[np.ndarray, list[list[str]]]:
        terms = [t for t in [*profile.terms(), *(extra_terms or [])] if t]
        if profile.department:
            terms.append(profile.department)
        normed = {_norm(t): t for t in terms if _norm(t)}
        tech = {_norm(x): x for x in detect_technologies(" ; ".join(terms))}
        normed.update(tech)
        scores = np.zeros(len(self.catalog))
        matched: list[list[str]] = [[] for _ in range(len(self.catalog))]
        if not normed:
            return scores, matched
        for i, doc in enumerate(self._doc_terms):
            hits = [orig for n, orig in normed.items() if n in doc or any(n in d for d in doc if len(n) >= 4)]
            if hits:
                scores[i] = len(hits) / len(normed)
                matched[i] = hits
        return scores, matched

    def _feedback_sims(self, feedback: list[Feedback]) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        n = len(self.catalog)
        pos = [self.idx[f.resource_id] for f in feedback if f.positive and f.resource_id in self.idx]
        neg = [self.idx[f.resource_id] for f in feedback if f.negative and f.resource_id in self.idx]
        if self.emb is None:
            return np.zeros(n), np.full(n, -1), np.zeros(n), np.full(n, -1)

        def sims(rows: list[int]) -> tuple[np.ndarray, np.ndarray]:
            if not rows:
                return np.zeros(n), np.full(n, -1)
            S = self.emb @ self.emb[rows].T
            best = np.clip((S.max(axis=1) - SIM_FLOOR) / (1 - SIM_FLOOR), 0, 1)
            return best, np.asarray(rows)[S.argmax(axis=1)]

        ps, parg = sims(pos)
        ns, narg = sims(neg)
        return ps, parg, ns, narg

    def _behavior_scores(self, feedback: list[Feedback]) -> tuple[np.ndarray, dict[int, str]]:
        """Collaborative scores for MOOCCubeX courses by fold-in of the student's positive MOOC feedback."""
        out = np.zeros(len(self.catalog))
        reasons: dict[int, str] = {}
        if self.behavior is None:
            return out, reasons
        history = [(self._mooc_item_of[f.resource_id], 1.0) for f in feedback
                   if f.positive and f.resource_id in self._mooc_item_of]
        if not history:
            return out, reasons
        recs = self.behavior.recommend(history, k=200, strategy="hybrid")
        id_to_rid = {v: k for k, v in self._mooc_item_of.items()}
        scores = np.array([r.score for r in recs]) if recs else np.array([])
        scaled = _minmax(scores) if len(scores) else scores
        for r, s in zip(recs, scaled, strict=False):
            rid = id_to_rid.get(r.item_id)
            if rid in self.idx:
                out[self.idx[rid]] = s
                reasons[self.idx[rid]] = r.reason
        return out, reasons

    # ------------------------------------------------------------- recommend
    def recommend(self, profile: Profile, feedback: list[Feedback] | None = None, resource_type: str | None = None,
                  k: int = 12, department: str | None = None, language: str | None = None,
                  exclude: set[str] | None = None, career: str | None = None) -> list[dict[str, Any]]:
        feedback = feedback or []
        types = (resource_type,) if resource_type else LEARNING_TYPES
        cand = np.isin(self.types, types)
        if department:
            cand &= np.array([department in d for d in self.catalog["departments"]])
        if language:
            cand &= self._lang == language
        acted = {f.resource_id for f in feedback if f.action in POSITIVE | NEGATIVE | {"rated"}}
        for rid in acted | (exclude or set()):
            if rid in self.idx:
                cand[self.idx[rid]] = False
        if not cand.any():
            return []

        career_terms = self.career_skill_terms(career or self._first_career(profile))
        raw_sem, sem_kind = self._profile_vector(profile)
        overlap, matched = self._overlap(profile, career_terms[:15])
        ps, parg, ns, narg = self._feedback_sims(feedback)
        beh, beh_reason = self._behavior_scores(feedback)

        c = self.cfg
        score = np.full(len(self.catalog), -np.inf)
        sem = np.zeros(len(self.catalog))
        for t in types:
            m = cand & (self.types == t)
            if not m.any():
                continue
            sem[m] = _minmax(raw_sem[m])
            behaviour = beh[m] if t == "mooc_course" and beh[m].any() else ps[m]
            w_beh = c.w_behavior if (behaviour.any()) else 0.0
            w_total = c.w_semantic + c.w_interest_overlap + w_beh + c.w_popularity
            s = (c.w_semantic * sem[m] + c.w_interest_overlap * overlap[m] + w_beh * behaviour
                 + c.w_popularity * self.pop_scaled[m]) / w_total
            s += c.feedback_similarity_boost * ps[m]
            s -= c.rejected_similarity_penalty * ns[m]
            score[m] = s
        score += self._preference_boosts(profile)
        score[~cand] = -np.inf

        top = self._mmr(score, k)
        return [self._explain(i, score[i], sem[i], sem_kind, matched[i], ps[i], parg[i], beh_reason.get(i), profile)
                for i in top]

    def _first_career(self, profile: Profile) -> str | None:
        for g in profile.career_goals:
            if g in self.idx:
                return g
        return None

    def _preference_boosts(self, profile: Profile) -> np.ndarray:
        b = np.zeros(len(self.catalog))
        if profile.department:
            b += 0.05 * np.array([profile.department in d for d in self.catalog["departments"]])
        if profile.languages:
            known = self._lang != ""
            b -= 0.15 * (known & ~np.isin(self._lang, profile.languages))
        if profile.preferred_formats:
            fmts = set(profile.preferred_formats)
            b += 0.04 * np.array([bool(fmts & set(f)) for f in self.catalog["formats"]])
        if profile.preferred_level:
            b += 0.03 * (self.catalog["level"].fillna("") == profile.preferred_level).to_numpy()
        return b

    def _mmr(self, score: np.ndarray, k: int, pool: int = 150) -> list[int]:
        finite = np.flatnonzero(np.isfinite(score))
        if not len(finite):
            return []
        cand = finite[np.argsort(-score[finite], kind="stable")[:pool]]
        if self.emb is None or len(cand) <= 1:
            return cand[:k].tolist()
        lam = self.cfg.mmr_lambda
        rel = _minmax(score[cand])
        E = self.emb[cand]
        chosen: list[int] = []
        max_sim = np.zeros(len(cand))
        avail = np.ones(len(cand), dtype=bool)
        for _ in range(min(k, len(cand))):
            mmr = lam * rel - (1 - lam) * max_sim
            mmr[~avail] = -np.inf
            j = int(np.argmax(mmr))
            chosen.append(int(cand[j]))
            avail[j] = False
            max_sim = np.maximum(max_sim, E @ E[j])
        return chosen

    def _explain(self, i: int, score: float, sem: float, sem_kind: str, matched: list[str], pos_sim: float,
                 pos_arg: int, beh_reason: str | None, profile: Profile) -> dict[str, Any]:
        r = self.catalog.iloc[i]
        reasons = []
        if beh_reason:
            reasons.append(beh_reason)
        if matched:
            reasons.append("Matches your " + ", ".join(matched[:3]))
        if pos_sim > 0.4 and pos_arg >= 0:
            reasons.append(f"Similar to “{self.catalog.iloc[int(pos_arg)]['title']}” you liked")
        if sem > 0.7:
            reasons.append("Close to your profile" + (" (semantic match)" if sem_kind == "semantic" else ""))
        if r["technologies"]:
            reasons.append("Mentions " + ", ".join(r["technologies"][:3]))
        if np.isfinite(r["popularity"]) and r["popularity"] > 0 and r["popularity_kind"]:
            reasons.append(f"{int(r['popularity']):,} {r['popularity_kind']}")
        if profile.department and profile.department in r["departments"]:
            reasons.append(f"Relevant to {profile.department}")
        return {"resource_id": r["resource_id"], "score": round(float(score), 5), "reasons": reasons[:4] or
                ["Popular in this category"], "signals": {"semantic": round(float(sem), 4),
                                                          "interest_overlap": len(matched),
                                                          "feedback_similarity": round(float(pos_sim), 4)}}

    # ------------------------------------------------------------- careers
    def career_skill_terms(self, career_rid: str | None, min_importance: float = 3.5) -> list[str]:
        if not career_rid or career_rid not in self.idx or self.requirements.empty:
            return []
        soc = self.row(career_rid)["source_id"]
        req = self.requirements[self.requirements["soc_code"] == soc]
        skills = req[(req["kind"] != "technology") & (req["importance"] >= min_importance)].sort_values(
            "importance", ascending=False)["element"].tolist()
        tech = req[req["kind"] == "technology"].sort_values("hot", ascending=False)["element"].tolist()
        return [*tech[:10], *skills[:10]]

    def recommend_careers(self, profile: Profile, feedback: list[Feedback] | None = None, k: int = 10,
                          department: str | None = None) -> list[dict[str, Any]]:
        recs = self.recommend(profile, feedback, "career", k=k, department=department)
        for rec in recs:
            gap = self.skill_gap(profile, rec["resource_id"], top=50)
            have = [g["name"] for g in gap["required"] if g["have"]]
            rec["skill_match"] = {"have": have[:8], "missing": [g["name"] for g in gap["required"] if not g["have"]][:8],
                                  "coverage": gap["coverage"]}
            if have:
                rec["reasons"] = [f"You already have {', '.join(have[:3])}", *rec["reasons"]][:4]
        return recs

    def _user_skill_set(self, profile: Profile) -> set[str]:
        names = profile.skill_names()
        out = {_norm(n) for n in names}
        out |= {_norm(t) for t in detect_technologies(" ; ".join(names))}
        return out

    def skill_gap(self, profile: Profile, career_rid: str, top: int = 25, min_importance: float = 3.0
                  ) -> dict[str, Any]:
        if career_rid not in self.idx or self.requirements.empty:
            raise KeyError(career_rid)
        soc = self.row(career_rid)["source_id"]
        req = self.requirements[self.requirements["soc_code"] == soc]
        have = self._user_skill_set(profile)
        levels = {_norm(s["name"]): s.get("level") for s in profile.skills_have if isinstance(s, dict)}
        rows = []
        # O*NET has a skill and a knowledge area with the same name (e.g. "Mathematics"): keep the more important one.
        skills = req[(req["kind"] != "technology") & (req["importance"] >= min_importance)].sort_values(
            "importance", ascending=False).drop_duplicates("element")
        for r in skills.itertuples(index=False):
            n = _norm(r.element)
            rows.append({"name": r.element, "kind": r.kind, "importance": round(float(r.importance), 2),
                         "required_level": round(float(r.level), 2) if pd.notna(r.level) else None,
                         "have": n in have, "your_level": levels.get(n)})
        tech = req[req["kind"] == "technology"].drop_duplicates("element").sort_values(["hot", "in_demand"],
                                                                                      ascending=False)
        for r in tech.itertuples(index=False):
            rows.append({"name": r.element, "kind": "technology", "importance": None, "required_level": None,
                         "hot_technology": bool(r.hot), "in_demand": bool(r.in_demand),
                         "have": _norm(r.element) in have, "your_level": levels.get(_norm(r.element))})
        rows = rows[:top]
        n_have = sum(1 for r in rows if r["have"])
        basis = ("O*NET importance (1-5) >= 3.0 for skills/knowledge; technologies listed by O*NET "
                 "for the occupation (Hot Technology first)")
        # Some O*NET occupations (e.g. newer SOC codes) have technology lists but no skill/knowledge ratings.
        skills_rated = bool((req["kind"] != "technology").any())
        if not skills_rated:
            basis = "O*NET has no skill/knowledge ratings for this occupation, so only its technologies are listed"
        return {"career": career_rid, "title": self.row(career_rid)["title"], "required": rows,
                "coverage": round(n_have / len(rows), 3) if rows else 0.0, "skills_rated": skills_rated,
                "basis": basis}

    def resources_for_skill(self, skill: str, profile: Profile, k: int = 5,
                            types: tuple[str, ...] = (*COURSE_TYPES, "book"),
                            strict_language: bool = False) -> list[dict[str, Any]]:
        """Courses/books that teach a skill: keyword rule match on technologies + semantic similarity.

        ``strict_language`` keeps only resources in the student's languages (used by the roadmap) when any exist.
        """
        cand = np.isin(self.types, types)
        if strict_language and profile.languages:
            in_lang = cand & np.isin(self._lang, profile.languages)
            if in_lang.any():
                cand = in_lang
        tech = set(detect_technologies(skill)) | ({skill} if skill in self.idx else set())
        tagged = np.array([bool(tech & set(t)) for t in self.catalog["technologies"]]) if tech else \
            np.zeros(len(self.catalog), dtype=bool)
        q = self.embed_query(f"Learn {skill}")
        sem = self.emb @ q if q is not None else self._keyword_scores(skill)
        if q is not None:
            # Only strong semantic matches (or rule-tagged resources) count as "teaches this skill":
            # better to report a skill as uncovered than to fill the list with loosely related items.
            cand &= tagged | (sem >= SIM_STRONG)
        score = 0.6 * _minmax(np.where(cand, sem, -np.inf)) + 0.3 * tagged + 0.1 * self.pop_scaled
        score = score + self._preference_boosts(profile)
        score[~cand] = -np.inf
        top = np.argsort(-score, kind="stable")[: k * 4]
        out = []
        seen_titles: set[str] = set()
        for i in top:
            if len(out) == k or not np.isfinite(score[i]):
                break
            r = self.catalog.iloc[i]
            # The same course/book can exist twice (another run or edition): list one of them.
            title = _norm(r["title"])
            if title in seen_titles:
                continue
            seen_titles.add(title)
            why = [f"Mentions {', '.join(sorted(tech & set(r['technologies'])))}"] if tagged[i] else []
            why.append(f"Semantically related to “{skill}”")
            out.append({"resource_id": r["resource_id"], "score": round(float(score[i]), 4), "reasons": why})
        return out

    # --------------------------------------------------------- technologies
    def recommend_technologies(self, profile: Profile, k: int = 12) -> list[dict[str, Any]]:
        career = self._first_career(profile)
        recs = self.recommend(profile, None, "technology", k=k * 3)
        have = self._user_skill_set(profile)
        req_tech: set[str] = set()
        if career and not self.requirements.empty:
            soc = self.row(career)["source_id"]
            req_tech = set(self.requirements[(self.requirements["soc_code"] == soc) &
                                             (self.requirements["kind"] == "technology")]["element"])
        out = []
        for rec in recs:
            r = self.row(rec["resource_id"])
            if _norm(r["title"]) in have:
                continue
            boost = 0.3 if r["title"] in req_tech else 0.0
            boost += 0.1 if r["extra"].get("hot_technology") else 0.0
            rec["score"] = round(rec["score"] + boost, 5)
            if r["title"] in req_tech:
                rec["reasons"] = [f"Used by your target career “{self.row(career)['title']}”", *rec["reasons"]][:4]
            if r["extra"].get("hot_technology"):
                rec["reasons"].append("O*NET Hot Technology")
            out.append(rec)
        out.sort(key=lambda x: -x["score"])
        return out[:k]

    def recommend_skills(self, profile: Profile, k: int = 12) -> list[dict[str, Any]]:
        career = self._first_career(profile)
        if career:
            gap = self.skill_gap(profile, career, top=60)
            missing = [g for g in gap["required"] if not g["have"] and g["kind"] != "technology"]
            by_title = {r["title"]: r["resource_id"] for _, r in self.catalog[self.types == "skill"].iterrows()}
            out = []
            for g in missing[:k]:
                rid = by_title.get(g["name"])
                if rid:
                    out.append({"resource_id": rid, "score": g["importance"] / 5,
                                "reasons": [f"Importance {g['importance']}/5 for “{gap['title']}” (O*NET)"]})
            if out:
                return out
        return self.recommend(profile, None, "skill", k=k)

    # --------------------------------------------------------- prerequisites
    def prerequisites_for(self, rid: str, profile: Profile | None = None, k: int = 6) -> dict[str, Any]:
        """Evidence-based prerequisites: MOOCCubeX concept-prerequisite edges and explicit prerequisite text."""
        r = self.row(rid)
        out: dict[str, Any] = {"resource_id": rid, "from_graph": [], "from_text": [], "text": None}
        if r["source"] == "mooccubex" and not self.prereq.empty:
            inc = self.prereq[self.prereq["to_course"] == r["source_id"]].sort_values("support", ascending=False)
            for e in inc.head(k).itertuples(index=False):
                pid = self._mooc_rid.get(e.from_course)
                if pid is not None:
                    out["from_graph"].append({"resource_id": pid, "support": int(e.support),
                                              "reason": f"{int(e.support)} human-labelled concept prerequisite pairs"})
        text = r["extra"].get("prerequisites_text") or "; ".join(r["extra"].get("prerequisites") or [])
        if text:
            out["text"] = text
            q = self.embed_query(text)
            if q is not None:
                cand = np.isin(self.types, COURSE_TYPES)
                s = np.where(cand, self.emb @ q, -np.inf)
                s[self.idx[rid]] = -np.inf
                for i in np.argsort(-s)[:k]:
                    if np.isfinite(s[i]) and s[i] > SIM_STRONG:
                        out["from_text"].append({"resource_id": self.catalog.iloc[i]["resource_id"],
                                                 "similarity": round(float(s[i]), 3),
                                                 "reason": "Matches the stated prerequisite text"})
        return out

    # --------------------------------------------------------- search
    def search(self, query: str, mode: str = "keyword", resource_type: str | None = None, k: int = 30,
               department: str | None = None, language: str | None = None) -> list[tuple[str, float]]:
        if mode == "semantic":
            q = self.embed_query(query)
            if q is None:
                raise ArtifactsMissing("Semantic search needs the cached embedding model (`recsys download-models`).")
            s = self.emb @ q
        else:
            s = self._keyword_scores(query)
            titles = self.catalog["title"].str.lower().str.contains(query.lower().strip(), regex=False).to_numpy()
            # character n-grams also match unrelated words weakly: keep hits within 30% of the best match
            weak = s < max(0.3 * float(s.max(initial=0.0)), 1e-9)
            s = s + 1.0 * titles + 0.05 * self.pop_scaled
            s[weak & ~titles] = -np.inf
        mask = np.ones(len(s), dtype=bool)
        if resource_type:
            mask &= self.types == resource_type
        if department:
            mask &= np.array([department in d for d in self.catalog["departments"]])
        if language:
            mask &= self._lang == language
        s = np.where(mask, s, -np.inf)
        top = np.argsort(-s, kind="stable")[:k]
        return [(self.catalog.iloc[i]["resource_id"], float(s[i])) for i in top if np.isfinite(s[i])]

    def similar(self, rid: str, k: int = 8, resource_type: str | None = None) -> list[tuple[str, float]]:
        i = self.idx[rid]
        if self.emb is not None:
            s = self.emb @ self.emb[i]
        else:
            s = np.asarray((self.tfidf_matrix @ self.tfidf_matrix[i].T).toarray()).ravel()
        s[i] = -np.inf
        if resource_type:
            s[self.types != resource_type] = -np.inf
        top = np.argsort(-s, kind="stable")[:k]
        return [(self.catalog.iloc[j]["resource_id"], float(s[j])) for j in top if np.isfinite(s[j])]

    @cached_property
    def vocab(self) -> dict[str, list[str]]:
        """Suggestion lists for onboarding, taken from the data (never hard-coded fake options)."""
        subj = pd.Series([s for t, ss in zip(self.types, self.catalog["subjects"], strict=True)
                          if t in ("ocw_course", "paper") for s in ss]).value_counts()
        tech = self.catalog[self.types == "technology"].sort_values("popularity", ascending=False)["title"].tolist()
        skills = self.catalog[self.types == "skill"]["title"].tolist()
        careers = self.catalog[self.types == "career"][["resource_id", "title"]]
        return {"interests": subj.head(150).index.tolist(), "technologies": tech[:300], "skills": sorted(skills),
                "careers": [f"{r.resource_id}|{r.title}" for r in careers.itertuples(index=False)]}


def build_catalog_index(settings: Settings) -> dict[str, Any]:
    """Embed every catalogue resource (multilingual model) and fit the keyword index; save to serving/."""
    from sklearn.feature_extraction.text import TfidfVectorizer

    from recsys.models import embeddings as E

    cat = load_catalog(settings.p.catalog_dir)
    out = settings.p.models_dir / "serving"
    out.mkdir(parents=True, exist_ok=True)
    texts = cat["text"].tolist()
    vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4), min_df=2, sublinear_tf=True, max_features=300_000)
    matrix = vec.fit_transform(texts).astype(np.float32).tocsr()
    joblib.dump({"vectorizer": vec, "matrix": matrix}, out / "catalog_tfidf.joblib", compress=3)
    emb_file = None
    if E.is_available(settings):
        emb = _incremental_embeddings(texts, settings)
        emb_file = "catalog_embeddings.npy"
        np.save(out / emb_file, emb)
    else:
        log.warning("Embedding model not cached: semantic matching disabled, keyword fallback only.")
    manifest = {"resource_ids": cat["resource_id"].tolist(), "embeddings_file": emb_file,
                "embedding_model": settings.embeddings.model_name if emb_file else None, "n": len(cat)}
    (out / "catalog_index.json").write_text(json.dumps(manifest), encoding="utf-8")
    log.info("Catalogue index: %d resources, embeddings=%s", len(cat), bool(emb_file))
    return {k: v for k, v in manifest.items() if k != "resource_ids"}


def _incremental_embeddings(texts: list[str], settings: Settings) -> np.ndarray:
    """Encode catalogue documents, reusing vectors of unchanged texts (keyed by a hash of text + model setup).

    Re-indexing after a university catalogue import therefore encodes only the new rows.
    """
    import hashlib

    from recsys.models import embeddings as E

    cfg = settings.embeddings
    setup = f"{cfg.model_name}|{cfg.passage_prefix}|{cfg.max_seq_length}"
    keys = np.array([hashlib.sha256(f"{setup}\n{t}".encode()).hexdigest()[:24] for t in texts])
    cache_path = settings.p.embeddings_dir / "catalog_cache.npz"
    cache: dict[str, np.ndarray] = {}
    if cache_path.exists():
        with np.load(cache_path) as z:
            cache = dict(zip(z["keys"].tolist(), z["vectors"], strict=True))
    missing = sorted({k for k in keys if k not in cache})
    if missing:
        todo = {k: t for k, t in zip(keys, texts, strict=True) if k in set(missing)}
        log.info("Encoding %d new catalogue documents with %s (%d cached)", len(todo), cfg.model_name, len(cache))
        vecs = E.encode(list(todo.values()), settings, kind="passage")
        cache.update(zip(todo.keys(), vecs, strict=True))
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        live = set(keys)
        kept = [k for k in cache if k in live]
        np.savez(cache_path, keys=np.array(kept), vectors=np.stack([cache[k] for k in kept]).astype(np.float32))
    return np.stack([cache[k] for k in keys]).astype(np.float32)
