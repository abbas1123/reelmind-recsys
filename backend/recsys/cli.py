"""Command line entry point: ``uv run recsys --help``."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Annotated

import typer

from recsys.config import get_settings
from recsys.logging_utils import setup_logging

app = typer.Typer(help="Academic & Career Recommendation System: data, training, evaluation, serving.",
                  no_args_is_help=True)
log = logging.getLogger("recsys.cli")

ALL_SOURCES = ("mooccubex", "oulad", "onet", "mit_ocw", "openalex", "openlibrary")


@app.callback()
def _main(verbose: Annotated[bool, typer.Option("--verbose", "-v", help="Debug logging")] = False) -> None:
    setup_logging("DEBUG" if verbose else "INFO")


@app.command()
def version() -> None:
    """Print the package version."""
    from recsys import __version__

    typer.echo(__version__)


@app.command()
def download(
    source: Annotated[list[str] | None, typer.Option(help=f"Repeatable; default all: {', '.join(ALL_SOURCES)}")] = None,
    force: Annotated[bool, typer.Option(help="Re-download even if present")] = False,
) -> None:
    """Download the real datasets once into data/raw/<source>/ (with a fetch manifest each)."""
    from recsys.data.sources import mit_ocw, mooccubex, onet, openalex, openlibrary, oulad

    s = get_settings()
    raw, sc = s.p.raw_dir, s.sources
    jobs = {
        "mooccubex": lambda: mooccubex.download(raw, force=force),
        "oulad": lambda: oulad.download(raw, force=force),
        "onet": lambda: onet.download(raw, force=force),
        "mit_ocw": lambda: mit_ocw.download(raw, force=force),
        "openalex": lambda: openalex.download(raw, sc.openalex_per_slice, sc.openalex_recent_from, force=force),
        "openlibrary": lambda: openlibrary.download(raw, sc.openlibrary_per_subject, sc.openlibrary_descriptions,
                                                    force=force),
    }
    for name in source or ALL_SOURCES:
        if name not in jobs:
            raise typer.Exit(code=_fail(f"Unknown source {name}. Valid: {', '.join(ALL_SOURCES)}"))
        log.info("== download %s", name)
        info = jobs[name]()
        typer.echo(json.dumps({"source": name, **{k: v for k, v in info.items() if k in ("records", "bytes",
                                                                                     "api_count", "search_records",
                                                                                     "work_records")}}))


@app.command("download-models")
def download_models() -> None:
    """Cache the multilingual sentence-transformers model locally for offline use."""
    from recsys.models.embeddings import download_model

    download_model(get_settings())


@app.command()
def preprocess() -> None:
    """MOOCCubeX subset: validate, index, split (temporal), save; write the EDA report."""
    from recsys.data.preprocess import run_preprocess

    manifest = run_preprocess(get_settings())
    typer.echo(json.dumps({k: manifest[k] for k in ("n_users", "n_items", "n_interactions", "split_sizes")}))


@app.command("build-catalog")
def build_catalog() -> None:
    """Unify all sources into the catalogue (with provenance) and write the dataset report."""
    from recsys.data.catalog import build_catalog as run

    report = run(get_settings())
    typer.echo(json.dumps({"n_resources": report["n_resources"], "by_type": report["by_type"]}))


@app.command("index-catalog")
def index_catalog() -> None:
    """Embed every catalogue resource (multilingual E5) and fit the keyword index."""
    from recsys.inference.academic import build_catalog_index

    typer.echo(json.dumps(build_catalog_index(get_settings())))


@app.command()
def train(
    quick: Annotated[bool, typer.Option(help="One configuration per model (smoke test)")] = False,
    only: Annotated[list[str] | None, typer.Option(help="Restrict to these models (repeatable)")] = None,
) -> None:
    """Tune on validation, evaluate on test, fit and save serving models, write the report."""
    from recsys.training.train import run_training

    report = run_training(get_settings(), quick=quick, only=only)
    typer.echo(f"Selected model: {report['selection']['selected']}")


@app.command()
def analytics() -> None:
    """OULAD learning analytics: early-engagement risk model + insights report."""
    from recsys.analytics.oulad import run_analytics

    r = run_analytics(get_settings())
    typer.echo(json.dumps({"model": r["selected"]["model"], "test_roc_auc": round(r["test"]["roc_auc"], 4),
                           "ci95": [round(x, 4) for x in r["test"]["roc_auc_ci95"]]}))


@app.command()
def evaluate(check: Annotated[bool, typer.Option(help="Also verify the serving artifacts")] = True) -> None:
    """Print the stored comparison table and (by default) sanity-check the saved serving models."""
    from recsys.evaluation.report import write_markdown

    s = get_settings()
    path = s.p.reports_dir / "model_comparison.json"
    if not path.exists():
        raise typer.Exit(code=_fail("No report yet. Run `uv run recsys train`."))
    report = json.loads(path.read_text(encoding="utf-8"))
    write_markdown(report, s.p.reports_dir / "model_comparison.md")
    metric = report["protocol"]["primary_metric"]
    typer.echo(f"{'model':<18} {'val ' + metric:>12} {'test ' + metric:>12}")
    for row in report["selection"]["ranking"]:
        m = report["models"][row["model"]]
        typer.echo(f"{row['model']:<18} {m['val']['metrics'][metric]:>12.4f} {m['test']['metrics'][metric]:>12.4f}")
    typer.echo(f"Selected: {report['selection']['selected']}")
    if check:
        from recsys.inference.academic import AcademicRecommender, Profile
        from recsys.inference.engine import RecommendationEngine

        engine = RecommendationEngine.load(s)
        result = engine.self_check()
        rec = AcademicRecommender.load(s, engine)
        demo = Profile(department="Computer Science", interests=["machine learning", "data science"],
                       skills_want=["Python"], languages=["en"])
        recs = rec.recommend(demo, k=10)
        result["academic_ok"] = len(recs) == 10 and len({r["resource_id"] for r in recs}) == 10
        result["ok"] = bool(result["ok"] and result["academic_ok"])
        result["academic_example"] = [rec.row(r["resource_id"])["title"] for r in recs[:5]]
        typer.echo(json.dumps(result, indent=2, ensure_ascii=False))


@app.command()
def recommend(
    profile: Annotated[Path, typer.Option(help="JSON file with profile fields (see Profile dataclass)")],
    resource_type: Annotated[str | None, typer.Option("--type", help="Resource type filter")] = None,
    k: Annotated[int, typer.Option(help="How many items")] = 10,
) -> None:
    """Print recommendations for a profile JSON from the saved serving artifacts."""
    from recsys.inference.academic import AcademicRecommender, Profile
    from recsys.inference.engine import RecommendationEngine

    s = get_settings()
    rec = AcademicRecommender.load(s, RecommendationEngine.load(s))
    p = Profile.from_dict(json.loads(profile.read_text(encoding="utf-8")))
    for r in rec.recommend(p, resource_type=resource_type, k=k):
        row = rec.row(r["resource_id"])
        typer.echo(f"  {r['score']:6.3f}  [{row['resource_type']}] {row['title'][:60]:<60} {'; '.join(r['reasons'])}")


@app.command("catalog-template")
def catalog_template(path: Annotated[Path, typer.Argument()] = Path("university_catalog_template.csv")) -> None:
    """Write the empty CSV template (header only) for the official university elective catalogue."""
    from recsys.data.sources.university import write_template

    typer.echo(f"Template written to {write_template(path)}")


@app.command("import-catalog")
def import_catalog(path: Annotated[Path, typer.Argument(help="CSV or Excel file from the university")]) -> None:
    """Validate and import an official university elective catalogue, then rebuild the catalogue."""
    from recsys.data.sources.university import import_file

    s = get_settings()
    typer.echo(json.dumps(import_file(path, s.p.raw_dir), indent=2, default=str))
    build_catalog()
    index_catalog()


@app.command("seed-db")
def seed_db() -> None:
    """Create the SQLite app database."""
    from app.db import init_db

    s = get_settings()
    init_db(s)
    typer.echo(f"Database ready at {s.p.db_path}")


@app.command()
def serve(
    host: Annotated[str, typer.Option()] = "127.0.0.1",
    port: Annotated[int, typer.Option()] = 8010,
    reload: Annotated[bool, typer.Option()] = False,
) -> None:
    """Start the FastAPI server."""
    import uvicorn

    uvicorn.run("app.main:app", host=host, port=port, reload=reload)


@app.command()
def pipeline(
    quick: Annotated[bool, typer.Option(help="Quick training (smoke test)")] = False,
    skip_download: Annotated[bool, typer.Option(help="Use already downloaded files")] = False,
) -> None:
    """download -> download-models -> preprocess -> build-catalog -> index-catalog -> train -> analytics -> seed-db."""
    if not skip_download:
        download(source=None, force=False)
        try:
            download_models()
        except Exception as exc:  # embeddings are optional; the rest of the pipeline still works
            log.warning("Embedding model download failed (%s); continuing without semantic features.", exc)
    preprocess()
    build_catalog()
    index_catalog()
    train(quick=quick, only=None)
    analytics()
    build_catalog()  # refresh the dataset report with the analytics summary
    seed_db()


def _fail(msg: str) -> int:
    typer.secho(msg, fg=typer.colors.RED, err=True)
    return 1


if __name__ == "__main__":
    app()
