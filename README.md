# Academic & Career Recommendation System

Universitet tələbələri üçün **tam lokal** işləyən akademik və karyera tövsiyə sistemi. Sistem bunları tövsiyə edir:

- seçmə fənlər (universitetin rəsmi kataloqu idxal olunandan sonra);
- akademik kurslar (MIT OpenCourseWare) və onlayn kurslar (MOOCCubeX);
- kitablar, elmi məqalələr, bacarıqlar, texnologiyalar və karyera yolları;
- karyera üçün bacarıq boşluğu, prerequisite-lər və semestr roadmap-i.

Collaborative modellər real MOOCCubeX qeydiyyatları üzərində öyrədilir və qiymətləndirilir. OULAD datası ayrıca
erkən risk analitikası üçün istifadə olunur. Bulud, pullu API və ya xarici inference yoxdur: internet yalnız data
və embedding modelinin bir dəfə yüklənməsi üçün lazımdır.

> Universitet "Süni İntellekt" kursu üçün layihə. Heç bir kurs, kitab, reytinq, dataset və ya metrik uydurulmayıb.
> Sənəddəki və UI-dakı bütün rəqəmlər `artifacts/reports/*.json` hesabatlarından götürülür.

## Nə edir

**Onboarding (5 addım):** akademik məlumat (universitet, departament, semestr), maraqlar, mövcud və öyrənmək
istənilən bacarıqlar, karyera hədəfləri, öyrənmə üstünlükləri (dil, format, səviyyə, həftəlik saat).

**Dashboard:** hər resurs növü üçün ayrıca bölmə; hər tövsiyədə izah ("niyə") və feedback düymələri (qəbul et,
saxla, bitirdim, rədd et, 1–5 ulduz). Feedback növbəti sıralamanı dərhal dəyişir.

**Karyera:** O*NET 31.0 əsasında peşə uyğunluğu, bacarıq boşluğu və hər boşluq üçün resurslar.

**Roadmap:** prerequisite qrafı, səviyyə və həftəlik saata görə semestrlərə bölünmüş öyrənmə planı.

**Explore:** keyword və semantik axtarış, filtrlər, resurs səhifəsi (oxşar resurslar, prerequisite-lər, provenance
və lisenziya).

**Universitet kataloqu:** CSV/XLSX şablonu (yalnız başlıqlar), validasiya hesabatı, idxal. İdxala qədər seçmə fənn
bölməsi "Awaiting official data" göstərir. MIT OCW və MOOCCubeX kursları heç vaxt universitetin seçmə fənni kimi
təqdim olunmur.

**Insights:** model müqayisəsi, EDA qrafikləri, dataset hesabatı, OULAD analitikası.

## Datasetlər

| Mənbə | Rol | Həcm | Lisenziya |
|---|---|---|---|
| MOOCCubeX (THU-KEG) | Davranış datası, onlayn kurslar, prerequisite qrafı | 3 781 kurs; 99 785 tələbə, 1 246 590 qeydiyyat (alt-dəst) | Akademik tədqiqat |
| MIT OpenCourseWare | Akademik kurslar | 2 587 kurs | CC BY-NC-SA 4.0 |
| Open Library | Kitablar | 1 894 əsər | CC0 (metadata) |
| OpenAlex | Məqalələr | 3 896 məqalə | CC0 (metadata) |
| O*NET 31.0 | Peşə, bacarıq, texnologiya | 1 016 · 68 · 1 234 | CC BY 4.0 |
| OULAD | Yalnız learning analytics | 32 593 qeydiyyat | CC BY 4.0 |
| Universitet kataloqu | Rəsmi seçmə fənlər | idxal gözlənilir | İnstitusional |

Kataloq cəmi: **14 476 resurs**, hər biri provenance ilə (`source`, `source_id`, `source_url`, `license`,
`data_version`, `imported_at`, `transformations`). Ətraflı: [docs/DATASET.md](docs/DATASET.md).

Datasetlər, modellər və DB git-də saxlanılmır (lisenziya və ölçü); aşağıdakı komandalar onları yenidən yaradır.

## Tələblər

| Alət | Versiya |
|---|---|
| [uv](https://docs.astral.sh/uv/) | ≥ 0.5 (Python 3.11–3.13-ü özü yükləyir) |
| Node.js / npm | Node ≥ 22.22 |
| Brauzer (e2e testlər üçün) | sistemdəki Microsoft Edge |

Resurslar: ~8 GB boş RAM, ~4 GB disk. Bir dəfəlik yükləmələr: ~1.1 GB datasetlər, ~470 MB embedding modeli
(`intfloat/multilingual-e5-small`), MIT OCW / Open Library / OpenAlex API snapshot-ları. GPU, Docker, API açarı və
hesab lazım deyil. Windows 11-də yoxlanılıb.

AI agentləri üçün addım-addım təlimat: [AGENTS.md](AGENTS.md).

## Tez başlanğıc

```powershell
powershell -ExecutionPolicy Bypass -File scripts\setup.ps1
powershell -ExecutionPolicy Bypass -File scripts\dev.ps1
```

`setup.ps1` asılılıqları quraşdırır, `recsys pipeline` və `recsys evaluate` işlədir. `dev.ps1` backend-i
(http://127.0.0.1:8010/docs) və frontend-i (http://127.0.0.1:5173) qaldırır.

### Əl ilə

```powershell
cd backend
uv sync --extra embeddings
uv run recsys pipeline          # ~40–60 dəq, əsasən yükləmələr
uv run recsys evaluate          # "ok": true olmalıdır
uv run recsys serve             # http://127.0.0.1:8010
```

```powershell
cd frontend
npm install
npm run dev                     # http://127.0.0.1:5173 (/api → 8010 proxy)
```

`recsys pipeline` bu addımları ardıcıl işlədir:
download → download-models → preprocess → build-catalog → index-catalog → train → analytics → build-catalog → seed-db.
Hər addım ayrıca da işlədilə bilər (`uv run recsys --help`). Sürətli yoxlama: `uv run recsys pipeline --quick`.

Universitet kataloqu:

```powershell
uv run recsys catalog-template            # yalnız başlıqlar olan CSV
uv run recsys import-catalog FILE.csv     # və ya UI-da "University catalogue" səhifəsi
```

## Nəticələr

### MOOCCubeX kurs tövsiyəsi

Qlobal temporal split, test dəsti bir dəfə qiymətləndirilir, 22 575 warm tələbə, seed 42, `recsys train` 22.4 dəq
(CPU). Mənbə: `artifacts/reports/model_comparison.json`.

| Model | val NDCG@10 | test NDCG@10 [95% CI] | test Recall@20 | Coverage@10 |
|---|---|---|---|---|
| **hybrid** (seçilib: EASE + E5 content + popularity) | 0.0816 | **0.0846** [0.082, 0.087] | 0.1630 | 0.535 |
| ease | 0.0793 | 0.0852 [0.083, 0.088] | 0.1661 | 0.463 |
| user_knn | 0.0766 | 0.0854 [0.083, 0.088] | 0.1736 | 0.394 |
| item_knn | 0.0763 | 0.0808 [0.078, 0.083] | 0.1461 | 0.462 |
| ials | 0.0704 | 0.0804 [0.078, 0.083] | 0.1519 | 0.440 |
| pure_svd | 0.0462 | 0.0474 [0.046, 0.049] | 0.0996 | 0.058 |
| popularity | 0.0429 | 0.0303 [0.029, 0.031] | 0.0575 | 0.006 |
| content_embedding | 0.0226 | 0.0222 [0.021, 0.023] | 0.0572 | 0.931 |
| content_tfidf | 0.0204 | 0.0205 [0.019, 0.022] | 0.0552 | 0.877 |

Hybrid validation-a görə seçilib. Testdə EASE və UserKNN bir az yüksəkdir, amma CI-lər üst-üstə düşür. Hybrid daha
geniş coverage verir və cold-start tələbələrə cavab verir: bir kurs tarixçəsi ilə test NDCG@10 0.2159 (popularity
0.0423).

### OULAD erkən risk (ilk 28 gün → Fail/Withdrawn)

Gradient boosting: test ROC-AUC **0.7285** [0.717, 0.740]. Logistic regression 0.7121, majority baseline 0.5000.
Demoqrafik sahələr feature kimi istifadə edilmir; ədalət auditi hesabatdadır.

Kitab, məqalə, karyera və texnologiya tövsiyələri üçün açıq ground-truth yoxdur. Onlar sənədləşdirilmiş heuristic-dir
və testlərlə yoxlanılır, metriklə ölçülmür. Ətraflı: [docs/EVALUATION.md](docs/EVALUATION.md).

## Testlər

```powershell
cd backend
uv run ruff check recsys app tests
uv run pytest -q                 # tam pipeline-dan sonra hamısı keçir; data olmadan yalnız unit testlər
```

```powershell
cd frontend
npx tsc -b --noEmit
npx playwright test              # əvvəlcə 8010-dakı dev backend-i dayandır
```

## Layihə strukturu

```
backend/
  configs/default.yaml       bütün parametrlər (seed, filtrlər, grid-lər, hybrid, akademik çəkilər)
  recsys/
    data/sources/            MOOCCubeX, MIT OCW, Open Library, OpenAlex, O*NET, OULAD, universitet, taksonomiya
    data/                    preprocess, split, validate, EDA, catalog (vahid resurs kataloqu)
    models/                  popularity, KNN, PureSVD, iALS, EASE, content (TF-IDF, E5), hybrid
    evaluation/, training/   metriklər, protokol, tuning, hesabat
    inference/               engine (MOOCCubeX modelləri), academic (profil tövsiyəsi), roadmap
    analytics/oulad.py       OULAD erkən risk modeli
    cli.py                   `recsys` komandası
  app/                       FastAPI: main, db (SQLite), schemas, routers/
  tests/                     unit/, api/, integration/ (real data)
frontend/
  src/                       React 19 + TS + Tailwind v4 + HeroUI v3 (pages/, components/, api/)
  e2e/                       Playwright
docs/                        DATASET.md, EVALUATION.md, ARCHITECTURE.md, TROUBLESHOOTING.md, MIGRATION_PLAN.md
artifacts/reports/           hesabatlar (git-də saxlanılır)
data/, artifacts/models/     yerli data, modellər, DB (git-ə düşmür)
```

Arxitektura: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md). Problemlər: [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md).
Köhnə film layihəsindən keçid: [docs/MIGRATION_PLAN.md](docs/MIGRATION_PLAN.md).

## Etika və məxfilik

- MOOCCubeX `user.json`-dan yalnız `id`, `course_order`, `enroll_time` oxunur; ad, cins, doğum ili və məktəb oxunmur.
- MOOCCubeX, OULAD və tətbiq istifadəçiləri heç vaxt birləşdirilmir.
- Qeydiyyat "bəyənmə" kimi təqdim olunmur.
- MIT OCW materialları CC BY-NC-SA 4.0 ilə, atribusiya ilə göstərilir.
- Profil və feedback yalnız lokal SQLite bazasında (`data/app.db`) saxlanılır.

## İstinadlar

- Yu J. et al. *MOOCCubeX: A Large Knowledge-centered Repository for Adaptive Learning in MOOCs.* CIKM 2021.
- Kuzilek J., Hlosta M., Zdrahal Z. *Open University Learning Analytics dataset.* Scientific Data, 2017.
- O*NET 31.0 Database, U.S. Department of Labor, Employment and Training Administration (CC BY 4.0).
- MIT OpenCourseWare (CC BY-NC-SA 4.0); Open Library; OpenAlex.
- Steck H. *Embarrassingly Shallow Autoencoders for Sparse Data.* WWW 2019.
- Wang L. et al. *Multilingual E5 Text Embeddings.* 2024.
