"""Behavioural dataset adapter: MOOCCubeX Student -> Course enrolments.

Subset rule (all values in ``configs/default.yaml -> dataset`` and recorded in ``adapter_info``):

1. Read every enrolment (user, course, time) from ``user.json``; times are converted from UTC+8 to UTC.
2. Keep courses that exist in ``course.json``; keep a student's *first* enrolment per course.
3. Keep enrolments inside the validation time window.
4. Iterate until stable: students with >= ``min_user_courses`` courses, courses with >= ``min_item_users`` students.
5. If more than ``max_users`` students remain, keep the ``max_users`` with the smallest seeded hash of
   their id (deterministic, unbiased sample), then repeat step 4.

All records stay real; nothing is resampled with replacement or synthesised.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from recsys.data.adapters.base import DatasetAdapter, RawDataset, register
from recsys.data.sources import mooccubex as mcx

log = logging.getLogger(__name__)


def k_core(df: pd.DataFrame, min_user: int, min_item: int, max_iter: int = 20) -> tuple[pd.DataFrame, int]:
    for it in range(1, max_iter + 1):
        n = len(df)
        item_users = df.groupby("item_id")["user_id"].transform("size")
        df = df[item_users >= min_item]
        user_items = df.groupby("user_id")["item_id"].transform("size")
        df = df[user_items >= min_user]
        if len(df) == n:
            return df, it
    return df, max_iter


@register
class MOOCCubeXAdapter(DatasetAdapter):
    name = "mooccubex"
    domain = "mooc_course"

    def __init__(self, interim_dir: Path, seed: int = 42, min_user_courses: int = 3, min_item_users: int = 10,
                 max_users: int = 200_000, ts_min: str = "2015-01-01", ts_max: str = "2021-01-01",
                 max_concepts_per_item: int = 40, **_: Any) -> None:
        self.interim_dir = interim_dir
        self.seed = seed
        self.min_user, self.min_item, self.max_users = min_user_courses, min_item_users, max_users
        self.ts_min, self.ts_max = ts_min, ts_max
        self.max_concepts = max_concepts_per_item

    def load(self, raw_dir: Path) -> RawDataset:
        catalog = mcx.build_catalog(raw_dir, max_concepts=self.max_concepts)
        catalog["item_id"] = catalog["source_id"].str.removeprefix("C_").astype(np.int64)
        info: dict[str, Any] = {"source": mcx.NAME, "version": mcx.VERSION, "license": mcx.LICENSE,
                                "feedback": "binary implicit: 1 = student enrolled in the course",
                                "rules": {"min_user_courses": self.min_user, "min_item_users": self.min_item,
                                          "max_users": self.max_users, "ts_window": [self.ts_min, self.ts_max],
                                          "seed": self.seed}}

        enr = mcx.extract_enrollments(raw_dir, self.interim_dir).rename(columns={"course_num": "item_id"})
        steps = {"raw_enrolments": len(enr), "raw_users": int(enr["user_id"].nunique())}
        enr = enr[enr["item_id"].isin(set(catalog["item_id"]))]
        steps["in_course_catalog"] = len(enr)
        enr = enr.sort_values(["user_id", "item_id", "ts"], kind="mergesort").drop_duplicates(["user_id", "item_id"])
        steps["first_enrolment_per_pair"] = len(enr)
        lo = int(pd.Timestamp(self.ts_min, tz="UTC").timestamp())
        hi = int(pd.Timestamp(self.ts_max, tz="UTC").timestamp())
        enr = enr[(enr["ts"] >= lo) & (enr["ts"] < hi)]
        steps["in_time_window"] = len(enr)
        enr, iters = k_core(enr, self.min_user, self.min_item)
        steps["after_k_core"] = len(enr)
        steps["users_after_k_core"] = int(enr["user_id"].nunique())
        users = np.sort(enr["user_id"].unique())
        if len(users) > self.max_users:
            frac = mcx.stable_fraction(users, self.seed)
            keep = users[np.argsort(frac, kind="stable")[: self.max_users]]
            enr = enr[enr["user_id"].isin(set(keep.tolist()))]
            enr, iters2 = k_core(enr, self.min_user, self.min_item)
            iters += iters2
            steps["after_user_sample_and_k_core"] = len(enr)
        steps["k_core_iterations"] = iters
        steps["final_users"] = int(enr["user_id"].nunique())
        steps["final_items_with_interactions"] = int(enr["item_id"].nunique())
        info["filtering_steps"] = steps
        log.info("MOOCCubeX subset: %s", steps)

        items = pd.DataFrame({
            "item_id": catalog["item_id"],
            "domain": self.domain,
            "title": catalog["title"],
            "raw_title": catalog["title"],
            "year": pd.array([pd.NA] * len(catalog), dtype="Int64"),
            "categories": catalog["subjects"].map(list),
            "tags": catalog["extra"].map(lambda e: list(e.get("concepts", []))[:25]),
            "external_ids": [{"resource_id": r, "source_id": s} for r, s in
                             zip(catalog["resource_id"], catalog["source_id"], strict=True)],
        })
        items["text"] = [self.build_text(t, None, c, tg) + (f" {d}" if d else "")
                         for t, c, tg, d in zip(items["title"], items["categories"], items["tags"],
                                                catalog["description"], strict=True)]
        inter = enr.assign(rating=np.float32(1.0))[["user_id", "item_id", "rating", "ts"]].reset_index(drop=True)
        return RawDataset(items=items, interactions=inter, users=None, info=info)
