"""Careers, skills and technologies from the O*NET 31.0 Database (U.S. Department of Labor).

Source: https://www.onetcenter.org/database.html (text release, ``db_31_0_text.zip``).
Licence: CC BY 4.0. Required attribution: "This site incorporates information from O*NET 31.0
Database by the U.S. Department of Labor, Employment and Training Administration (USDOL/ETA).
Used under the CC BY 4.0 license. USDOL/ETA has not approved, endorsed, or tested these
modifications."

Produces three resource types plus one relation table:

* ``career``     — one row per O*NET-SOC occupation (title, description, job zone, core tasks).
* ``skill``      — Essential and Transferable skills and Knowledge areas (O*NET content model).
* ``technology`` — technologies named in "Software Skills" (``Workplace Example``) used by at least
                   ``min_occupations`` occupations or flagged Hot Technology.
* ``requirements`` (side table) — occupation x element with O*NET importance (1-5) / level (0-7)
  ratings and the Hot Technology / In Demand flags. Used for skill-gap analysis.

O*NET describes the U.S. labour market; that limitation is stated in the dataset report and in the UI.
"""

from __future__ import annotations

import io
import logging
import zipfile
from pathlib import Path
from typing import Any

import pandas as pd

from recsys.data.sources.base import (
    Provenance,
    catalog_row,
    http_client,
    read_fetch_manifest,
    stream_download,
    write_fetch_manifest,
)
from recsys.data.sources.taxonomy import onet_departments

log = logging.getLogger(__name__)

NAME = "onet"
VERSION = "31.0"
ZIP_NAME = "db_31_0_text.zip"
URL = f"https://www.onetcenter.org/dl_files/database/{ZIP_NAME}"
LICENSE = "CC BY 4.0 (O*NET 31.0 Database, USDOL/ETA)"
ATTRIBUTION = ("This site incorporates information from O*NET 31.0 Database by the U.S. Department of Labor, "
               "Employment and Training Administration (USDOL/ETA). Used under the CC BY 4.0 license. USDOL/ETA "
               "has not approved, endorsed, or tested these modifications.")


def source_dir(raw_dir: Path) -> Path:
    return raw_dir / NAME


def download(raw_dir: Path, force: bool = False) -> dict[str, Any]:
    dest = source_dir(raw_dir) / ZIP_NAME
    if force and dest.exists():
        dest.unlink()
    with http_client() as client:
        size = stream_download(client, URL, dest)
    info = {"source": NAME, "url": URL, "version": VERSION, "bytes": size, "license": LICENSE}
    write_fetch_manifest(source_dir(raw_dir), info)
    return info


class _Zip:
    def __init__(self, path: Path):
        self.zf = zipfile.ZipFile(path)
        self.prefix = ZIP_NAME.removesuffix(".zip")

    def table(self, name: str) -> pd.DataFrame:
        with self.zf.open(f"{self.prefix}/{name}.txt") as fh:
            return pd.read_csv(io.TextIOWrapper(fh, encoding="utf-8"), sep="\t", dtype=str)


def _ratings(z: _Zip, table: str, kind: str) -> pd.DataFrame:
    df = z.table(table)
    df["Data Value"] = pd.to_numeric(df["Data Value"], errors="coerce")
    df = df[df.get("Recommend Suppress", "N").ne("Y")]
    wide = df.pivot_table(index=["O*NET-SOC Code", "Element ID", "Element Name"], columns="Scale ID",
                          values="Data Value", aggfunc="first").reset_index()
    wide = wide.rename(columns={"O*NET-SOC Code": "soc_code", "Element ID": "element_id", "Element Name": "element",
                                "IM": "importance", "LV": "level"})
    wide["kind"] = kind
    return wide[["soc_code", "kind", "element_id", "element", "importance", "level"]]


def build(raw_dir: Path, min_occupations: int = 3, top_tasks: int = 6) -> tuple[pd.DataFrame, pd.DataFrame]:
    path = source_dir(raw_dir) / ZIP_NAME
    if not path.exists():
        raise FileNotFoundError(f"{path} missing. Run `uv run recsys download --source onet`.")
    fetched = read_fetch_manifest(source_dir(raw_dir)).get("fetched_at", "unknown")
    version = f"O*NET {VERSION} text release (downloaded {fetched})"
    z = _Zip(path)

    occ = z.table("Occupation Data").rename(columns={"O*NET-SOC Code": "soc_code", "Title": "title",
                                                     "Description": "description"})
    zones = z.table("Job Zones").rename(columns={"O*NET-SOC Code": "soc_code", "Job Zone": "job_zone"})
    zone_ref = z.table("Job Zone Reference")
    zone_name = dict(zip(zone_ref["Job Zone"], zone_ref["Name"], strict=False))
    tasks = z.table("Task Statements")
    tasks = tasks[tasks["Task Type"].eq("Core")]
    related = z.table("Related Occupations")
    software = z.table("Software Skills").rename(columns={"O*NET-SOC Code": "soc_code", "Workplace Example": "tech",
                                                          "Element Name": "category"})
    content = z.table("Content Model Reference")
    element_desc = dict(zip(content["Element ID"], content["Description"], strict=False))

    skills = pd.concat([_ratings(z, "Essential Skills", "skill"), _ratings(z, "Transferable Skills", "skill"),
                        _ratings(z, "Knowledge", "knowledge")], ignore_index=True)
    tech_req = software.assign(kind="technology", element_id=software["tech"], element=software["tech"],
                               importance=float("nan"), level=float("nan"),
                               hot=software["Hot Technology"].eq("Y"), in_demand=software["In Demand"].eq("Y"))
    requirements = pd.concat([skills.assign(hot=False, in_demand=False),
                              tech_req[["soc_code", "kind", "element_id", "element", "importance", "level", "hot",
                                        "in_demand"]]], ignore_index=True)

    rows: list[dict[str, Any]] = []
    occ_title = dict(zip(occ["soc_code"], occ["title"], strict=True))
    zone_of = dict(zip(zones["soc_code"], zones["job_zone"], strict=False))
    tasks_of = tasks.groupby("O*NET-SOC Code")["Task"].apply(list).to_dict()
    related_of = related.groupby("O*NET-SOC Code")["Related O*NET-SOC Code"].apply(list).to_dict()
    tech_of = software.sort_values("Hot Technology", ascending=False).groupby("soc_code")["tech"].apply(
        lambda s: list(dict.fromkeys(s))).to_dict()
    top_skills = (skills[skills["importance"] >= 3.0].sort_values("importance", ascending=False)
                  .groupby("soc_code")["element"].apply(list).to_dict())
    for r in occ.itertuples(index=False):
        code = r.soc_code
        url = f"https://www.onetonline.org/link/summary/{code}"
        zone = zone_of.get(code)
        rows.append(catalog_row(
            resource_id=f"{NAME}:career:{code}", resource_type="career", source=NAME, source_id=code,
            title=r.title, description=r.description or "", language="en",
            subjects=top_skills.get(code, [])[:10], departments=onet_departments(code, r.title),
            level=None, formats=[], authors=["O*NET (USDOL/ETA)"], url=url, license=LICENSE,
            popularity=float("nan"), popularity_kind=None,
            extra={"soc_code": code, "job_zone": int(zone) if zone else None,
                   "job_zone_name": zone_name.get(zone) if zone else None,
                   "core_tasks": tasks_of.get(code, [])[:top_tasks],
                   "technologies": tech_of.get(code, [])[:25],
                   "related_occupations": [{"soc_code": c, "title": occ_title.get(c)} for c in
                                           related_of.get(code, [])[:10]],
                   "attribution": ATTRIBUTION},
            provenance=Provenance(NAME, code, url, LICENSE, version,
                                  transformations=["core tasks truncated", "SOC group mapped to departments (rules)",
                                                   "skills with importance >= 3.0 listed as subjects"]).as_dict(),
        ))

    elements = skills.groupby(["element_id", "element", "kind"]).agg(
        n_important=("importance", lambda s: int((s >= 3.5).sum()))).reset_index()
    for r in elements.itertuples(index=False):
        url = "https://www.onetcenter.org/content.html"
        rows.append(catalog_row(
            resource_id=f"{NAME}:{r.kind}:{r.element_id}", resource_type="skill", source=NAME, source_id=r.element_id,
            title=r.element, description=element_desc.get(r.element_id, ""), language="en",
            subjects=["Knowledge area" if r.kind == "knowledge" else "Skill"], departments=["Other"],
            url=url, license=LICENSE, popularity=float(r.n_important), popularity_kind="occupations",
            extra={"element_kind": r.kind, "occupations_rating_important": r.n_important, "attribution": ATTRIBUTION},
            provenance=Provenance(NAME, r.element_id, url, LICENSE, version,
                                  transformations=["popularity = occupations rating it >= 3.5 importance"]).as_dict(),
        ))

    tech = software.groupby("tech").agg(
        n_occ=("soc_code", "nunique"), hot=("Hot Technology", lambda s: bool((s == "Y").any())),
        in_demand=("In Demand", lambda s: bool((s == "Y").any())),
        categories=("category", lambda s: sorted(set(s))), socs=("soc_code", lambda s: sorted(set(s)))).reset_index()
    tech = tech[(tech["n_occ"] >= min_occupations) | tech["hot"]]
    for r in tech.itertuples(index=False):
        departments = sorted({d for c in r.socs for d in onet_departments(c, occ_title.get(c, ""))
                              if d != "Other"}) or ["Other"]
        sid = r.tech
        url = "https://www.onetcenter.org/dictionary/31.0/text/software_skills.html"
        rows.append(catalog_row(
            resource_id=f"{NAME}:technology:{sid}", resource_type="technology", source=NAME, source_id=sid,
            title=sid, description="", language="en", subjects=list(r.categories), departments=departments,
            url=url, license=LICENSE, popularity=float(r.n_occ), popularity_kind="occupations",
            extra={"hot_technology": r.hot, "in_demand": r.in_demand, "n_occupations": int(r.n_occ),
                   "example_occupations": [occ_title.get(c) for c in r.socs[:12]], "attribution": ATTRIBUTION},
            provenance=Provenance(NAME, sid, url, LICENSE, version,
                                  transformations=[f"kept if used by >= {min_occupations} occupations or Hot Technology",
                                                   "departments = union over occupations using it (rules)"]).as_dict(),
        ))

    df = pd.DataFrame(rows)
    requirements = requirements[requirements["soc_code"].isin(occ["soc_code"])].reset_index(drop=True)
    log.info("O*NET catalog: %s; requirements rows: %d", df["resource_type"].value_counts().to_dict(),
             len(requirements))
    return df, requirements
