# Arxitektura

## Qatlar

```
frontend/ (React 19 + TS + Vite + Tailwind v4 + HeroUI v3 + react-query + recharts)
   │  HTTP /api  (Vite proxy → 127.0.0.1:8010)
backend/app/ (FastAPI + Pydantic + SQLAlchemy/SQLite)
   │  routers: users (profil, onboarding, feedback) · recommendations (dashboard, növə görə,
   │           karyera, skill gap, roadmap) · resources (axtarış, detal, oxşar, prerequisite)
   │           · reports (qiymətləndirmə, dataset, OULAD, universitet kataloqu)
   │  Python çağırışı
backend/recsys/inference/
   ├─ academic.py   AcademicRecommender — profil əsaslı, çox-mənbəli tövsiyə (bütün resurs növləri)
   ├─ roadmap.py    semestr və uzunmüddətli plan
   └─ engine.py     RecommendationEngine — MOOCCubeX üzərində öyrədilmiş collaborative modellər
   │  joblib / npy / parquet artifaktları
backend/recsys/training/ + evaluation/ + models/    ← tuning və offline qiymətləndirmə (MOOCCubeX)
backend/recsys/analytics/oulad.py                   ← OULAD erkən risk modeli (ayrı tapşırıq)
backend/recsys/data/
   ├─ sources/   mooccubex · mit_ocw · openlibrary · openalex · onet · oulad · university · taxonomy
   ├─ adapters/  MOOCCubeXAdapter (davranış datası → kanonik cədvəllər)
   ├─ catalog.py vahid kataloq + provenance + dataset hesabatı
   └─ preprocess/validate/split/eda
   │
data/raw → data/interim → data/processed (+ processed/catalog) → artifacts/
```

Qaydalar:

- `recsys` paketi `fastapi`/`app` import etmir. Eyni kod CLI-da (`recsys recommend`), testlərdə və API-də işləyir.
- Modellər bir dəfə öyrədilir və `artifacts/models/serving/` qovluğunda saxlanır. API başlayanda yalnız yükləyir.
- UI və sənədlərdəki bütün rəqəmlər `artifacts/reports/*.json` fayllarından gəlir (API onları dəyişmədən qaytarır).
- Artifakt yoxdursa API yenə başlayır (`/api/health` → `degraded`), modelə ehtiyacı olan endpoint-lər 503 və düzəldən əmri qaytarır.

## Data axını

| Əmr | Nə edir |
|---|---|
| `recsys download` | Hər mənbəni bir dəfə yükləyir (`--source` ilə tək-tək); `data/raw/<mənbə>/_fetch_manifest.json` yazılır |
| `recsys download-models` | `intfloat/multilingual-e5-small` modelini `artifacts/hf_cache/`-ə yükləyir |
| `recsys preprocess` | MOOCCubeX `user.json` → qeydiyyat hadisələri → filtr (kataloq, vaxt pəncərəsi, k-core, seeded nümunə) → validasiya → temporal split → leakage yoxlaması → EDA |
| `recsys build-catalog` | 6 mənbəni vahid sxemə gətirir, provenance yazır, texnologiyaları aşkarlayır, prerequisite qraflarını qurur, `dataset_report.json` yazır |
| `recsys index-catalog` | Kataloq üçün char n-gram TF-IDF və multilingual embedding-lər (mətn-hash keşi ilə inkremental) |
| `recsys train` | MOOCCubeX üzərində grid search (val) → test (bir dəfə) → hybrid tuning → serving modelləri → `model_comparison.json` |
| `recsys analytics` | OULAD erkən risk modeli → `oulad_analytics.json` |
| `recsys import-catalog FILE` | Universitetin rəsmi seçmə fənn kataloqunu (CSV/XLSX) validasiya edib idxal edir |
| `recsys serve` | FastAPI |

`recsys pipeline` bunların hamısını ardıcıl işlədir.

## Kanonik resurs sxemi

Hər resurs (`catalog.parquet`) eyni sütunlara malikdir: `resource_id` (`<mənbə>:<orijinal id>`), `resource_type`,
`source`, `source_id`, `title`, `description`, `language`, `subjects`, `departments`, `level`, `formats`, `authors`,
`year`, `url`, `license`, `popularity` + `popularity_kind` (mənbənin öz siqnalı: qeydiyyat, sitat, nəşr sayı, peşə sayı),
`extra` (mənbəyə xas sahələr) və `provenance` (mənbə, orijinal id, URL, lisenziya, data versiyası, idxal vaxtı,
transformasiyalar). Mənbədə olmayan sahə boş qalır — heç nə uydurulmur.

Resurs növləri: `university_course`, `ocw_course`, `mooc_course`, `book`, `paper`, `career`, `technology`, `skill`.

## Tövsiyə alqoritmi (AcademicRecommender)

Namizəd resurs *i* üçün hər siqnal öz resurs növü daxilində [0, 1]-ə min-max edilir:

```
semantic   cos(profil embedding-i, resurs embedding-i)           multilingual E5 ("query:" / "passage:")
overlap    profil terminlərinin (maraqlar, öyrənmək istədiyi bacarıqlar, departament,
           hədəf peşənin O*NET bacarıqları) resursun mövzu/departament/texnologiyalarında payı
behavior   MOOC kursları: öyrədilmiş hybrid modelin fold-in skoru (tələbənin bəyəndiyi MOOC kursları)
           digər növlər: bəyənilən resurslara embedding oxşarlığı
popularity mənbənin öz siqnalı, log miqyasında

score = (0.55·semantic + 0.15·overlap + 0.20·behavior + 0.10·popularity) / Σw
        + 0.25·max sim(müsbət feedback) − 0.35·max sim(rədd edilən)
        + kiçik üstünlük bonusları (departament, dil, format, səviyyə)
```

- Çəkilər `configs/default.yaml → academic` bölməsindədir. Onlar **sənədləşdirilmiş heuristic**-dir: profil →
  kitab/məqalə/peşə əlaqəsini göstərən açıq data yoxdur, ona görə fit edilə bilməz. Qiymətləndirilə bilən hissələr
  (MOOCCubeX collaborative/content modelləri, OULAD) offline qiymətləndirilir (`docs/EVALUATION.md`).
- Embedding modeli yoxdursa semantic siqnal char n-gram TF-IDF ilə əvəz olunur.
- Nəticələr embedding-lər üzərində MMR (λ = 0.8) ilə diversifikasiya olunur.
- Hər tövsiyənin izahı (reasons) onu yaradan siqnallardan qurulur: "Matches your …", "Similar to … you liked",
  "Students who took X also enrolled", "Used by your target career …", populyarlıq və s.
- Feedback (`accepted`, `saved`, `completed`, `rejected`, 1–5 reytinq) dərhal növbəti sıralamaya təsir edir;
  feedback verilmiş resurslar yenidən tövsiyə olunmur.

## Karyera, skill gap, roadmap

- **Karyera**: O*NET 31.0 peşələri eyni skorla sıralanır; hər birinə bacarıq örtüyü (coverage) əlavə olunur.
- **Skill gap**: peşə üçün O*NET-in importance ≥ 3.0 (1–5) bacarıq və bilik sahələri + peşənin texnologiyaları
  (Hot Technology əvvəl), tələbənin elan etdiyi bacarıqlarla müqayisə edilir.
- **Bacarıq üçün resurslar**: texnologiya qayda uyğunluğu (0.3) + "Learn X" sorğusuna semantik oxşarlıq (0.6) + populyarlıq (0.1).
- **Roadmap** (`roadmap.py`): hədəflər (skill gap və ya öyrənmək istənilən bacarıqlar) → hər biri üçün kurslar və
  kitab → sıralama: MOOCCubeX prerequisite kənarları, sonra səviyyə, sonra vaciblik → semestrə yerləşdirmə:
  ⌊həftəlik saat / 6⌋ kurs + 1 kitab. "6 saat/həftə/kurs" planlaşdırma fərziyyəsidir, ölçülmüş iş yükü deyil.
  Rəsmi universitet kataloqu idxal edilibsə onun fənləri üstün tutulur.

## Prerequisite qrafı

MOOCCubeX `prerequisites/cs.json` və `math.json` fayllarında insan tərəfindən etiketlənmiş konsept cütləri var
(`ground_truth == 1`). Konsept A → B prerequisite-dirsə və A kursu X-ə, B kursu Y-ə bağlıdırsa, X → Y üçün bir
dəstək sayılır. Çox ümumi konseptlər (30-dan çox kursa bağlı) atılır, ≥ 3 dəstəkli və əks istiqamətdən güclü
kənarlar saxlanılır. MIT OCW-də strukturlaşdırılmış prerequisite yoxdur; yalnız təsvirdə açıq yazılıbsa göstərilir.

## Model interfeysi (davranış modelləri)

`recsys/models/base.py`:

```python
class Recommender:
    def fit(self, X, items=None, ts=None): ...      # X: tələbə × kurs binar qeydiyyat matrisi (CSR)
    def score(self, history, user_idx=None): ...    # dense skorlar
```

`user_idx=None` olduqda model **fold-in** edir: yeni tələbəni yenidən öyrətmədən tarixçəsindən hesablayır.
Bu, tətbiqdə tələbənin "Interested/Completed" etdiyi MOOC kurslarından collaborative skor almağa imkan verir.

## Verilənlər bazası (SQLite, `data/app.db`)

| Cədvəl | Məzmun |
|---|---|
| `users` | lokal profil: ad, onboarding statusu, profil JSON (akademik fon, maraqlar, bacarıqlar, məqsədlər, üstünlüklər) |
| `user_resources` | tələbə × resurs: status (`accepted/rejected/completed/saved`) və 1–5 reytinq |
| `events` | baxış, klik, axtarış, xarici link açılışı, feedback dəyişiklikləri |

Dataset tələbələri (MOOCCubeX, OULAD) və tətbiq istifadəçiləri ayrı ad sahələridir; heç vaxt birləşdirilmir.

## Yeni mənbə əlavə etmək

1. `recsys/data/sources/<ad>.py`: `download(raw_dir)` və `build(raw_dir) -> DataFrame` (`catalog_row(...)` ilə, `Provenance` doldurulmuş).
2. `recsys/data/catalog.py`: `SOURCES`, `SOURCE_LABEL`, `LIMITATIONS` siyahılarına əlavə edin və `build_catalog`-da çağırın.
3. Departament xəritəsi üçün `taxonomy.py`.
4. `recsys build-catalog && recsys index-catalog`.
