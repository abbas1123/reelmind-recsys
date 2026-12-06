# Problemlərin həlli

## `SSL: CERTIFICATE_VERIFY_FAILED` (yükləmə zamanı)

Korporativ şəbəkə TLS trafikini öz sertifikatı ilə yenidən imzalayır və bu sertifikat Python-un `certifi` siyahısında
yoxdur. Layihə `truststore` ilə əməliyyat sisteminin sertifikat anbarını istifadə edir (yoxlama söndürülmür).
Xəta davam edərsə faylları brauzerlə yükləyib aşağıdakı qovluqlara qoyun və `--skip-download` ilə davam edin:

| Mənbə | URL | Qovluq |
|---|---|---|
| MOOCCubeX | `https://lfs.aminer.cn/misc/moocdata/data/mooccube2/` (`entities/course.json`, `entities/user.json`, `entities/school.json`, `entities/teacher.json`, `relations/*.txt`, `prerequisites/cs.json`, `prerequisites/math.json`) | `data/raw/mooccubex/` (eyni alt qovluqlarla) |
| OULAD | `https://archive.ics.uci.edu/static/public/349/open+university+learning+analytics+dataset.zip` | `data/raw/oulad/oulad.zip` |
| O*NET | `https://www.onetcenter.org/dl_files/database/db_31_0_text.zip` | `data/raw/onet/` |

MIT OCW, Open Library və OpenAlex API-dır; onlar üçün şəbəkə lazımdır.

```powershell
cd backend; uv run recsys pipeline --skip-download   # embedding modeli ayrıca: uv run recsys download-models
```

## MOOCCubeX `user.json` yavaş yüklənir

Fayl ~807 MB-dır. `recsys download --source mooccubex` qaldığı yerdən davam edir (`.part` fayl). Video/tapşırıq
faylları (`user-video.json`, `user-problem.json`, 20+ GB) və `paper.json` (6.9 GB) **istifadə olunmur** və yüklənmir.

## OULAD rəsmi səhifəsi cavab vermir

`analyse.kmi.open.ac.uk` bəzən cavab vermir; kod eyni datanın UCI güzgüsünü istifadə edir (CC BY 4.0, eyni fayllar).

## Embedding modeli yüklənmir

`uv run recsys download-models` Hugging Face-dən `intfloat/multilingual-e5-small` (~470 MB) yükləyir. Uğursuz olarsa
sistem işləməyə davam edir: semantik siqnal char n-gram TF-IDF ilə əvəz olunur, semantik axtarış söndürülür,
`content_embedding` modeli hesabatda "skipped" görünür.

## API `503` / health `degraded`

Artifaktlar yoxdur. Ardıcıllıq: `preprocess → build-catalog → index-catalog → train` (və ya `uv run recsys pipeline`).
`GET /api/health` səbəbi `detail` sahəsində göstərir.

## Universitet kataloqu idxal edilmir

- Yalnız `.csv`, `.xlsx`, `.xls`; 20 MB-a qədər.
- Məcburi sütunlar: `university_id`, `course_code`, `course_title`. Şablon: `uv run recsys catalog-template` və ya UI-da "Download template".
- Siyahı sahələri (`prerequisites`, `learning_outcomes`, `skill_tags`, `subject_categories`) `;` ilə ayrılır.
- `difficulty_level`: `introductory | intermediate | advanced | graduate`; `availability_status`: `available | full | not_offered | unknown`.
- Hər sətir xətası validasiya hesabatında sətir nömrəsi ilə göstərilir.

## `failed to remove file ... recsys.exe: The process cannot access the file`

`uv sync` işləyən `recsys` prosesinin exe faylını əvəz etməyə çalışır. Serveri/training-i dayandırın və ya `uv run --no-sync ...` istifadə edin.

## Windows-da Çin mətni çap edərkən `UnicodeEncodeError`

Konsol cp1252 istifadə edir. `$env:PYTHONIOENCODING = "utf-8"` təyin edin.

## Training yavaşdır

- `user_knn` hər batch üçün ~100 000 tələbə ilə oxşarlıq hesablayır; ən yavaş modeldir.
- iALS kiçik xətti sistemlərdə BLAS-ı 1 thread-ə məhdudlaşdırır (`threadpoolctl`); bu olmadan fit 5–10 dəfə yavaşlayır.
- Tez yoxlama: `uv run recsys train --quick` (hər modeldən 1 konfiqurasiya). Hesabatda "QUICK MODE" yazılır və integration testi bunu qəbul etmir.
- Daha kiçik nümunə: `$env:RECSYS_DATASET__MAX_USERS = "30000"; uv run recsys preprocess`.

## GPU (opsional)

CPU kifayətdir. GPU istəsəniz:

```powershell
cd backend
uv sync --extra gpu        # torch CUDA 12.8 (RTX 50xx / Blackwell üçün lazımdır)
uv run python -c "import torch; print(torch.cuda.is_available(), torch.cuda.get_arch_list())"
```

`embeddings.device: auto` CUDA-nı avtomatik seçir. `embeddings` və `gpu` extras birlikdə quraşdırıla bilməz. GPU yolu bu layihədə **sınaqdan keçirilməyib**.

## Playwright brauzer tapmır

Konfiqurasiya sistemdəki Microsoft Edge-i istifadə edir (`channel: msedge`). Başqa brauzer üçün:

```powershell
$env:PW_CHANNEL = "chrome"; npm run test:e2e
```

## Port məşğuldur

Backend 8010, frontend 5173. `npm run test:e2e` öz backend-ini `data/e2e.db` ilə qaldırır, ona görə dev server
işləyirsə əvvəlcə dayandırın. Başqa port: `uv run recsys serve --port 8020` və `$env:VITE_API_PROXY = "http://127.0.0.1:8020"; npm run dev`.

## Datanı sıfırdan qurmaq

```powershell
Remove-Item -Recurse data\interim, data\processed, artifacts\models, artifacts\embeddings
cd backend; uv run recsys pipeline --skip-download
```

`data/app.db` lokal profilləri saxlayır; silsəniz profillər itir.
