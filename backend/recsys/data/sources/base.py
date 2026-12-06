"""Shared contract for every external data source.

A *source* is one real dataset or catalogue (MOOCCubeX, OULAD, MIT OpenCourseWare, Open Library,
OpenAlex, O*NET, a university elective catalogue). Each source module provides

* ``download(raw_dir, ...)`` — fetches the raw files or API pages once into ``data/raw/<source>/``
  and writes ``_fetch_manifest.json`` (URLs, parameters, sizes, timestamps). Builds never touch the
  network, so they are reproducible from the stored raw snapshot.
* ``build(raw_dir, ...)`` — turns the raw snapshot into rows of the canonical **catalog** schema
  below (plus source-specific side tables).

Every catalog row keeps its provenance: source dataset, original identifier, source URL,
licence, import timestamp, data version and the list of transformations applied to it.
Nothing is invented: a field the source does not provide stays empty (None / []).
"""

from __future__ import annotations

import json
import logging
import ssl
import time
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx

log = logging.getLogger(__name__)

#: Canonical catalog columns (one row per recommendable resource).
CATALOG_COLUMNS = [
    "resource_id",      # "<source>:<original id>", unique across sources
    "resource_type",    # see RESOURCE_TYPES
    "source",           # source key, e.g. "mit_ocw"
    "source_id",        # identifier inside the source
    "title",
    "description",      # may be empty when the source has none
    "language",         # ISO 639-1 code when known ("en", "zh", ...), else None
    "subjects",         # list[str]: subject / topic labels given by the source
    "departments",      # list[str]: project department taxonomy (rule-based mapping, see taxonomy.py)
    "level",            # undergraduate | graduate | introductory | intermediate | advanced | None (only as stated)
    "formats",          # list[str]: video, exercises, lecture_notes, book, paper, ...
    "authors",          # list[str]: authors / instructors / institutions
    "year",             # Int64 or None
    "url",
    "license",
    "popularity",       # float: the source's own popularity signal (see popularity_kind), NaN if none
    "popularity_kind",  # enrollments | editions | citations | views | occupations | None
    "extra",            # dict: source-specific facts (JSON-serialisable)
    "provenance",       # dict: see Provenance
]

RESOURCE_TYPES = {
    "mooc_course": "External online course (MOOC)",
    "ocw_course": "Academic course materials (MIT OpenCourseWare)",
    "university_course": "University elective (official catalogue)",
    "book": "Book",
    "paper": "Academic paper",
    "career": "Career path / occupation",
    "technology": "Programming language or technology",
    "skill": "Professional skill or knowledge area",
}

USER_AGENT = "academic-career-recsys/0.1 (university AI course project; non-commercial)"


@dataclass
class Provenance:
    source: str
    source_id: str
    source_url: str | None
    license: str | None
    data_version: str | None
    imported_at: str = field(default_factory=lambda: datetime.now(UTC).isoformat(timespec="seconds"))
    transformations: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {
            "source": self.source, "source_id": self.source_id, "source_url": self.source_url,
            "license": self.license, "data_version": self.data_version, "imported_at": self.imported_at,
            "transformations": list(self.transformations),
        }


def catalog_row(**values: Any) -> dict[str, Any]:
    """Fill every canonical column (missing ones become empty) and reject unknown keys."""
    unknown = set(values) - set(CATALOG_COLUMNS)
    if unknown:
        raise KeyError(f"Unknown catalog columns: {sorted(unknown)}")
    defaults: dict[str, Any] = {
        "description": "", "language": None, "subjects": [], "departments": [], "level": None, "formats": [],
        "authors": [], "year": None, "url": None, "license": None, "popularity": float("nan"),
        "popularity_kind": None, "extra": {},
    }
    row = {**defaults, **values}
    missing = [c for c in CATALOG_COLUMNS if c not in row]
    if missing:
        raise KeyError(f"Missing catalog columns: {missing}")
    if row["resource_type"] not in RESOURCE_TYPES:
        raise ValueError(f"Unknown resource_type {row['resource_type']!r}")
    return {c: row[c] for c in CATALOG_COLUMNS}


# ----------------------------------------------------------------------- HTTP
def http_client(timeout: float = 60.0) -> httpx.Client:
    """httpx client that verifies TLS with the OS trust store (works behind corporate proxies)."""
    try:
        import truststore

        ctx: ssl.SSLContext | bool = truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    except ImportError:  # pragma: no cover
        ctx = True
    return httpx.Client(timeout=timeout, follow_redirects=True, verify=ctx, headers={"User-Agent": USER_AGENT})


def get_json(client: httpx.Client, url: str, params: dict[str, Any] | None = None, retries: int = 4,
             pause: float = 0.0) -> Any:
    """GET with exponential back-off on 429/5xx and network errors."""
    delay = 2.0
    for attempt in range(retries + 1):
        try:
            resp = client.get(url, params=params)
            if resp.status_code in (429, 500, 502, 503, 504):
                raise httpx.HTTPStatusError(f"HTTP {resp.status_code}", request=resp.request, response=resp)
            resp.raise_for_status()
            if pause:
                time.sleep(pause)
            return resp.json()
        except (httpx.HTTPStatusError, httpx.TransportError) as exc:
            status = getattr(getattr(exc, "response", None), "status_code", None)
            if attempt == retries or (status is not None and status < 500 and status != 429):
                raise
            log.warning("GET %s failed (%s); retry %d/%d in %.0fs", url, exc, attempt + 1, retries, delay)
            time.sleep(delay)
            delay *= 2
    raise RuntimeError("unreachable")


def stream_download(client: httpx.Client, url: str, dest: Path, expected_size: int | None = None) -> int:
    """Download ``url`` to ``dest`` atomically (``.part`` file, then rename). Skips complete files."""
    if dest.exists() and (expected_size is None or dest.stat().st_size == expected_size):
        log.info("Already downloaded: %s (%d bytes)", dest.name, dest.stat().st_size)
        return dest.stat().st_size
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    log.info("Downloading %s -> %s", url, dest)
    with client.stream("GET", url) as resp:
        resp.raise_for_status()
        with tmp.open("wb") as fh:
            for chunk in resp.iter_bytes(1 << 20):
                fh.write(chunk)
    size = tmp.stat().st_size
    if expected_size is not None and size != expected_size:
        tmp.unlink(missing_ok=True)
        raise OSError(f"Size mismatch for {url}: got {size}, expected {expected_size}")
    tmp.replace(dest)
    return size


def remote_size(client: httpx.Client, url: str) -> int | None:
    resp = client.head(url)
    if resp.status_code >= 400:
        return None
    value = resp.headers.get("content-length")
    return int(value) if value else None


# ------------------------------------------------------------------ manifests
def write_fetch_manifest(source_dir: Path, info: dict[str, Any]) -> None:
    source_dir.mkdir(parents=True, exist_ok=True)
    info = {"fetched_at": datetime.now(UTC).isoformat(timespec="seconds"), **info}
    (source_dir / "_fetch_manifest.json").write_text(json.dumps(info, indent=2, ensure_ascii=False), encoding="utf-8")


def read_fetch_manifest(source_dir: Path) -> dict[str, Any]:
    path = source_dir / "_fetch_manifest.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def iter_jsonl(path: Path) -> Iterator[dict[str, Any]]:
    with path.open(encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                yield json.loads(line)


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
