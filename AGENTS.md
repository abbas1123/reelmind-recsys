# AGENTS.md — install & run guide for AI coding agents

You were probably given only this repository's URL and asked to "install it" or "run it".
Follow the steps below in order. Every step has a check — verify it before moving on.
Human-oriented docs (in Azerbaijani) are in `README.md` and `docs/`.

**What this is:** a fully local Academic & Career Recommendation System for university students
(Python/FastAPI backend in `backend/`, React/Vite frontend in `frontend/`). It recommends university electives,
academic courses (MIT OCW), online courses (MOOCCubeX), books (Open Library), papers (OpenAlex), skills,
technologies and career paths (O*NET), with skill-gap analysis and semester roadmaps. Collaborative models are
trained and evaluated on real MOOCCubeX enrolments; an OULAD early-risk model is a separate analytics task.
The repository contains code and reports only: datasets, trained models and the database are **not** committed
(licences and size) and are recreated by the commands below.

## Requirements

| Tool | Version | Check |
|---|---|---|
| git | any | `git --version` |
| uv (Python manager) | ≥ 0.5 — install: https://docs.astral.sh/uv/getting-started/installation/ | `uv --version` |
| Python | 3.11–3.13 (uv downloads one automatically if missing) | — |
| Node.js + npm | Node ≥ 22.22 | `node --version` |

Resources: ~8 GB free RAM, ~4 GB disk, internet for the one-time downloads (~1.1 GB datasets, ~470 MB embedding
model, API snapshots of MIT OCW / Open Library / OpenAlex). CPU only; no GPU, Docker, API keys or accounts.
Ports: 8010 (backend) and 5173 (frontend).

## Steps

Run backend commands inside `backend/` and frontend commands inside `frontend/`.

1. **Clone** (on Windows into a short path, e.g. `C:\src` — see "If something fails")
   ```bash
   git clone https://github.com/abbas1123/reelmind-recsys
   cd reelmind-recsys
   ```

2. **Backend dependencies** (`backend/`)
   ```bash
   uv sync --extra embeddings
   ```
   Check: `uv run recsys --help` lists `download`, `preprocess`, `build-catalog`, `index-catalog`, `train`, `analytics`, `serve`.

3. **Data, models, catalogue, training, analytics, database** (`backend/`, ~40–60 min on a laptop CPU, mostly downloads)
   ```bash
   uv run recsys pipeline
   ```
   Checks:
   - the log contains `Preprocessing finished: 99785 users, 3781 items, 1246590 interactions`;
   - the log contains `Catalogue written: 14476 resources` (API-sourced counts can drift slightly with later snapshots);
   - the training log ends with `Selected model: …`;
   - `uv run recsys evaluate` ends with `"ok": true`.
   Quick smoke test: `uv run recsys pipeline --quick` (one configuration per model; the report is marked "quick mode").

4. **Backend tests** (`backend/`)
   ```bash
   uv run pytest -q
   ```
   Expected: all pass after a full (non-quick) `pipeline`. Without data, only `tests/unit` run (real-data tests skip).

5. **Frontend dependencies** (`frontend/`)
   ```bash
   npm install
   ```

6. **Run the app** — two terminals:
   ```bash
   # terminal 1, in backend/
   uv run recsys serve
   # terminal 2, in frontend/
   npm run dev
   ```
   On Windows `powershell -ExecutionPolicy Bypass -File scripts\dev.ps1` starts both.
   Checks: `http://127.0.0.1:8010/api/health` returns `"status":"ok"`; open `http://127.0.0.1:5173`.

7. **Optional**
   - Import an official university elective catalogue: `uv run recsys catalog-template` (header-only CSV), fill it, then
     `uv run recsys import-catalog FILE.csv` (or the "University catalogue" page). Until then electives show "Awaiting official data".
   - End-to-end tests (`frontend/`, stop the dev backend on 8010 first): `npx playwright test` (uses installed Microsoft Edge;
     elsewhere `npx playwright install chromium` and `PW_CHANNEL=chromium`).

## If something fails

| Symptom | Fix |
|---|---|
| `Port 8010 is already in use` / `5173` | `uv run recsys serve --port 8020`, then `VITE_API_PROXY=http://127.0.0.1:8020 npm run dev` (PowerShell: `$env:VITE_API_PROXY="http://127.0.0.1:8020"; npm run dev`). |
| `SSL: CERTIFICATE_VERIFY_FAILED` during download | Corporate proxy. The code already uses the OS trust store; see `docs/TROUBLESHOOTING.md`. Do **not** disable TLS verification. |
| OULAD official site does not answer | Expected; the UCI mirror of the same files is used automatically. |
| Embedding model download fails | The pipeline continues with keyword (TF-IDF) matching; retry later with `uv run recsys download-models`, then `uv run recsys index-catalog`. |
| `FileNotFoundError` from `transformers` (Windows) | Clone path too long for the 260-character limit. Clone into e.g. `C:\src\reelmind-recsys`, delete `backend\.venv`, repeat from step 2. |
| `UnicodeEncodeError` printing Chinese text (Windows) | `$env:PYTHONIOENCODING="utf-8"` |
| `failed to remove file ... recsys.exe` (Windows) | A running `recsys` process holds the file: stop it or use `uv run --no-sync ...`. |
| API returns 503 / health `degraded` | Pipeline not finished: run step 3. `detail` names the missing artifact. |

## Rules for agents working in this repo

- Never commit `data/`, `artifacts/models/`, `artifacts/embeddings/`, `artifacts/hf_cache/` or `.db` files (git-ignored for licence and size reasons).
- Never invent courses, books, ratings, datasets or metrics. Every number in the UI and docs comes from `artifacts/reports/*.json`
  (`model_comparison.json`, `dataset_report.json`, `eda.json`, `oulad_analytics.json`).
- Never present MIT OCW or MOOCCubeX courses as electives of the student's university; electives exist only after an official import.
- Never merge identities across datasets (MOOCCubeX, OULAD, app users). Do not read personal fields of MOOCCubeX `user.json`.
- Keep TLS verification as it is.
- Gates before proposing a change: `uv run ruff check recsys app tests` and `uv run pytest -q` in `backend/`; `npx tsc -b --noEmit` in `frontend/`.
