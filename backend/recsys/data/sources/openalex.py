"""Academic papers from OpenAlex (https://openalex.org), CC0 metadata.

Subset rule (recorded in the fetch manifest): for each OpenAlex *subfield* in ``SUBFIELDS``
we take the most-cited works of type article/review that have an abstract — once over all years
(foundational papers) and once for works published from ``recent_from`` on (current research).
Abstracts are rebuilt from OpenAlex's inverted index exactly as published; nothing is generated.

No API key is used: OpenAlex grants a small shared daily budget to keyless requests, and this
download needs about 50 requests. MOOCCubeX's own ``paper.json`` (6.9 GB) was inspected but not
used: its size is impractical locally and it overlaps OpenAlex for the English literature.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import pandas as pd

from recsys.data.sources.base import (
    Provenance,
    catalog_row,
    get_json,
    http_client,
    iter_jsonl,
    read_fetch_manifest,
    write_fetch_manifest,
    write_jsonl,
)
from recsys.data.sources.taxonomy import openalex_departments

log = logging.getLogger(__name__)

NAME = "openalex"
API_URL = "https://api.openalex.org/works"
LICENSE = "CC0 1.0 (OpenAlex metadata); full text under each paper's own licence"
SELECT = ("id,doi,title,publication_year,cited_by_count,primary_topic,authorships,open_access,language,"
          "abstract_inverted_index,primary_location,type,keywords")

#: OpenAlex subfield id -> label (ids from https://api.openalex.org/subfields).
SUBFIELDS: dict[int, str] = {
    1702: "Artificial Intelligence", 1707: "Computer Vision and Pattern Recognition", 1710: "Information Systems",
    1712: "Software", 1705: "Computer Networks and Communications", 1708: "Hardware and Architecture",
    1709: "Human-Computer Interaction", 1703: "Computational Theory and Mathematics",
    1706: "Computer Science Applications", 1711: "Signal Processing", 2613: "Statistics and Probability",
    1802: "Information Systems and Management", 1404: "Management Information Systems",
    1408: "Strategy and Management", 1406: "Marketing", 2003: "Finance", 2002: "Economics and Econometrics",
    2604: "Applied Mathematics", 2208: "Electrical and Electronic Engineering", 2210: "Mechanical Engineering",
}


def source_dir(raw_dir: Path) -> Path:
    return raw_dir / NAME


def download(raw_dir: Path, per_slice: int = 100, recent_from: int = 2019, force: bool = False) -> dict[str, Any]:
    d = source_dir(raw_dir)
    out = d / "works.jsonl"
    if out.exists() and not force:
        log.info("OpenAlex snapshot exists (%s); use --force to refresh", out)
        return read_fetch_manifest(d)
    rows: list[dict[str, Any]] = []
    with http_client() as client:
        for sid, label in SUBFIELDS.items():
            for slice_name, extra in (("all_time", ""), ("recent", f",publication_year:>{recent_from - 1}")):
                params = {"filter": f"primary_topic.subfield.id:{sid},type:article|review,has_abstract:true{extra}",
                          "sort": "cited_by_count:desc", "per_page": per_slice, "select": SELECT}
                page = get_json(client, API_URL, params, pause=0.2)
                for w in page.get("results", []):
                    rows.append({"query_subfield": label, "slice": slice_name, **w})
                log.info("OpenAlex: %-42s %-8s %d works", label, slice_name, len(page.get("results", [])))
    write_jsonl(out, rows)
    info = {"source": NAME, "url": API_URL, "subfields": SUBFIELDS, "per_slice": per_slice,
            "recent_from": recent_from, "filters": "type:article|review, has_abstract:true",
            "sort": "cited_by_count:desc", "records": len(rows), "license": LICENSE}
    write_fetch_manifest(d, info)
    return info


def rebuild_abstract(inverted: dict[str, list[int]] | None) -> str:
    """OpenAlex stores abstracts as {word: [positions]}; restore the original word order."""
    if not inverted:
        return ""
    positions: dict[int, str] = {}
    for word, idxs in inverted.items():
        for i in idxs:
            positions[i] = word
    return " ".join(positions[i] for i in sorted(positions))


def build(raw_dir: Path) -> pd.DataFrame:
    d = source_dir(raw_dir)
    path = d / "works.jsonl"
    if not path.exists():
        raise FileNotFoundError(f"{path} missing. Run `uv run recsys download --source openalex`.")
    manifest = read_fetch_manifest(d)
    version = f"OpenAlex API snapshot {manifest.get('fetched_at', 'unknown')}"
    seen: dict[str, dict[str, Any]] = {}
    for w in iter_jsonl(path):
        wid = str(w["id"]).rsplit("/", 1)[-1]
        if wid in seen:
            seen[wid]["slices"].add(w["slice"])
            continue
        seen[wid] = {**w, "slices": {w["slice"]}}

    rows = []
    for wid, w in seen.items():
        topic = w.get("primary_topic") or {}
        field = (topic.get("field") or {}).get("display_name")
        subfield = (topic.get("subfield") or {}).get("display_name")
        loc = w.get("primary_location") or {}
        venue = (loc.get("source") or {}).get("display_name")
        oa = w.get("open_access") or {}
        url = w.get("doi") or oa.get("oa_url") or w["id"]
        title = " ".join(str(w.get("title") or "").split())
        if not title:
            continue
        keywords = [k.get("display_name") for k in (w.get("keywords") or []) if k.get("display_name")]
        rows.append(catalog_row(
            resource_id=f"{NAME}:{wid}",
            resource_type="paper",
            source=NAME,
            source_id=wid,
            title=title,
            description=rebuild_abstract(w.get("abstract_inverted_index")),
            language=w.get("language"),
            subjects=[s for s in [topic.get("display_name"), subfield, field] if s] + keywords[:8],
            departments=openalex_departments(field, subfield),
            formats=["paper"],
            authors=[a.get("author", {}).get("display_name") for a in (w.get("authorships") or [])[:6]
                     if a.get("author", {}).get("display_name")],
            year=int(w["publication_year"]) if w.get("publication_year") else None,
            url=url,
            license=loc.get("license") or LICENSE,
            popularity=float(w.get("cited_by_count") or 0),
            popularity_kind="citations",
            extra={"venue": venue, "doi": w.get("doi"), "open_access": bool(oa.get("is_oa")),
                   "oa_url": oa.get("oa_url"), "type": w.get("type"), "slices": sorted(w["slices"]),
                   "openalex_id": w["id"]},
            provenance=Provenance(NAME, wid, w["id"], LICENSE, version,
                                  transformations=["abstract rebuilt from inverted index",
                                                   "OpenAlex field/subfield mapped to departments (rules)"]).as_dict(),
        ))
    df = pd.DataFrame(rows)
    log.info("OpenAlex catalog: %d papers", len(df))
    return df
