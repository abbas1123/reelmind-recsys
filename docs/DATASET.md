# Datasetlər

Bütün rəqəmlər `recsys` əmrlərinin yazdığı hesabatlardan götürülüb:
`artifacts/reports/dataset_report.json` (kataloq), `eda.json` (davranış datası), `oulad_analytics.json` (OULAD).
Yenidən qurduqda dəyərlər eyni olmalıdır (seed 42, sabit filtrlər); API mənbələri (MIT OCW, Open Library, OpenAlex)
zamanla dəyişə bildiyi üçün onların say və məzmunu yükləmə tarixindən asılıdır (`_fetch_manifest.json`-da qeyd olunur).

Heç bir kurs, kitab, reytinq, təsvir və ya tarix uydurulmur. Mənbədə olmayan sahə boş qalır və hesabatda "missing" kimi sayılır.

## Ümumi baxış

| Mənbə | Rol | Resurs | Lisenziya |
|---|---|---|---|
| MOOCCubeX (THU-KEG, XuetangX) | Əsas davranış datası + onlayn kurs kataloqu + prerequisite qrafı | 3 781 kurs | Akademik tədqiqat üçün; Yu et al., CIKM 2021-ə istinad |
| MIT OpenCourseWare (MIT Learn API) | Akademik kurslar | 2 587 kurs | CC BY-NC-SA 4.0 |
| Open Library | Kitablar | 1 894 əsər | CC0 1.0 (metadata) |
| OpenAlex | Elmi məqalələr | 3 896 məqalə | CC0 1.0 (metadata); tam mətn öz lisenziyası ilə |
| O*NET 31.0 (USDOL/ETA) | Peşələr, bacarıqlar, texnologiyalar | 1 016 peşə · 68 bacarıq/bilik · 1 234 texnologiya | CC BY 4.0 |
| OULAD (Open University) | Yalnız learning analytics | 32 593 qeydiyyat (7 modul) | CC BY 4.0 |
| Universitet seçmə fənn kataloqu | Rəsmi seçmə fənlər | 0 — **awaiting official data** | İnstitusional |

Kataloq cəmi: **14 476 resurs**, eyni `resource_id` ilə təkrar: 0.

## MOOCCubeX — davranış datası

Mənbə: `https://lfs.aminer.cn/misc/moocdata/data/mooccube2/`. İstifadə olunan fayllar və ölçüləri
`data/raw/mooccubex/_fetch_manifest.json`-da (cəmi ~1.03 GB). `user-video.json`, `user-problem.json` (20+ GB) və
`paper.json` (6.9 GB) istifadə olunmur.

**Feedback modeli.** `user.json`-da hər tələbə üçün `course_order` + `enroll_time` var. Bir qeydiyyat = binar implicit
müsbət siqnal (1). Bu, maraq göstərir, bəyənmə və ya bitirmə **deyil**; heç bir yerdə "liked" kimi təqdim olunmur.
Vaxtlar platformanın yerli vaxtıdır (UTC+8) və UTC-yə çevrilir.

**Məxfilik.** `user.json`-da ad, cins, doğum ili və məktəb var. Kod yalnız `id`, `course_order`, `enroll_time` oxuyur.

**Filtr addımları** (`eda.json → adapter_info.filtering_steps`):

| Addım | Say |
|---|---|
| Xam qeydiyyat | 11 807 090 (3 330 294 tələbə) |
| Kurs kataloqda var | 11 523 119 |
| Hər (tələbə, kurs) üçün ilk qeydiyyat | 11 523 119 |
| Vaxt pəncərəsi 2015-01-01 … 2021-01-01 | 11 523 119 |
| İterativ k-core (tələbə ≥ 3 kurs, kurs ≥ 10 tələbə) | 8 496 686 (680 075 tələbə) |
| Seeded-hash nümunə (100 000 tələbə, seed 42) + yenidən k-core | 1 246 590 |
| **Yekun** | **99 785 tələbə · 2 492 kursda qeydiyyat · 1 246 590 qeydiyyat** |

Vaxt aralığı: 2019-08-16 … 2020-12-07. Nümunə tələbə id-sinin SHA-256 hash-i ilə seçilir: eyni seed həmişə eyni tələbələri verir.

**Split.** Qlobal temporal: train 997 272 · val 124 659 · test 124 659 qeydiyyat. Robustluq üçün ikinci (per-user
temporal) split. Leakage yoxlamaları `data/processed/manifest.json`-da (`temporal_order_ok`).

**Kurs kataloqu.** 3 781 kurs, hamısı Çin dilində. 547 kursda insan tərəfindən verilmiş fənn sahəsi var, 344 kursda
sahə bağlı konseptlərin id şəkilçisindən çıxarılıb (`extra.field_source`); qalanlarında sahə yoxdur → departament
"Other". Ona görə departament sərt filtr yox, yumşaq bonusdur. Kursların URL-i yoxdur. 1 289 kursun alt-nümunədə
qeydiyyatı olmadığı üçün populyarlığı boşdur.

**Prerequisite qrafı.** `prerequisites/cs.json` və `math.json` fayllarındakı insan etiketli konsept cütlərindən
(`ground_truth == 1`) 1 163 kurs → kurs kənarı (1 486 konsept cütündən, ≥ 3 dəstək).

## MIT OpenCourseWare

MIT Learn API (`api.learn.mit.edu/api/v1/courses/?platform=ocw`), 2 587 kurs. Başlıq, təsvir, mövzular, MIT
departamenti, səviyyə (undergraduate/graduate), müəlliflər, il, URL. API-də syllabus mətni, oxu siyahısı və
strukturlaşdırılmış prerequisite yoxdur; prerequisite yalnız təsvirdə açıq yazılıbsa (1 kurs) götürülür.
**OCW kursları heç vaxt tələbənin universitetinin seçmə fənni kimi təqdim olunmur** — UI-da "External learning material" qeydi var.

## Open Library

37 mövzu (proqramlaşdırma, AI, verilənlər bazası, statistika, iqtisadiyyat, menecment, mühəndislik və s.) üzrə
`search.json`, nəşr sayına görə ilk 80 əsər; bədii ədəbiyyat filtrlənir (340 atılıb). 1 894 əsər, 541-də
`/works/{key}.json`-dan təsvir var (qalanlarında təsvir boşdur, uydurulmur). Populyarlıq = nəşr sayı (köhnə klassikləri üstün tutur).
Open Library-nin öz oxucu reytinqləri (varsa) `extra`-da mənbə dəyəri kimi saxlanılır; sıralamada istifadə olunmur.

## OpenAlex

20 alt sahə (AI, Computer Vision, Information Systems, Software, Statistics, Management, Marketing, Finance,
Economics, Applied Mathematics, Electrical və Mechanical Engineering və s.), hər biri üçün iki dilim: bütün
dövrlərin və 2019-dan sonrakı ən çox sitat edilən 100 məqalə (`type: article|review`, abstract olan). Təkrarlar
silindikdən sonra 3 896 məqalə. Abstract OpenAlex-in inverted index-indən bərpa olunur. Açar tələb olunmur.

## O*NET 31.0

Mətn buraxılışı (`db_31_0_text.zip`). 1 016 peşə (təsvir, əsas tapşırıqlar, job zone, alternativ adlar),
68 element (35 bacarıq + 33 bilik sahəsi), 1 234 texnologiya (≥ 3 peşədə və ya Hot Technology).
Tələblər cədvəli: 93 636 sətir (peşə × bacarıq/bilik/texnologiya, importance 1–5, level, hot, in-demand).
ABŞ əmək bazarını təsvir edir.

## OULAD

UCI güzgüsü (rəsmi `analyse.kmi.open.ac.uk` cavab vermədi; eyni fayllar). 7 modul, 4 təqdimat (2013B–2014J),
32 593 qeydiyyat; kəsim tarixindən əvvəl çıxanlar (5 040) atılır → 27 553 tələbə, 44.2% Fail/Withdrawn.
Yalnız erkən risk analitikası üçün istifadə olunur (`docs/EVALUATION.md`). **OULAD tələbələri MOOCCubeX tələbələri və
ya tətbiq istifadəçiləri ilə heç vaxt birləşdirilmir.**

## Universitet seçmə fənn kataloqu

Daxil deyil. Şablon (`recsys catalog-template` və ya UI) yalnız 20 sütun başlığıdır:
`university_id, faculty, department, degree_program, course_code, course_title, description, credits, semester,
academic_year, prerequisites, learning_outcomes, skill_tags, subject_categories, language, difficulty_level,
instructor, availability_status, syllabus_path, source_reference`. İdxal: `recsys import-catalog FILE` və ya UI
"University catalogue" səhifəsi; validasiya hesabatı sətir nömrələri ilə xətaları göstərir. İdxala qədər dashboard
"Awaiting official data" yazır.

## Provenance

Hər resursda: `source`, `source_id`, `source_url`, `license`, `data_version`, `imported_at`, `transformations`.
Resurs səhifəsində "Provenance and licence" blokunda göstərilir.

## Departament taksonomiyası

13 departament: Information Technology, Computer Science, Software Engineering, Information Systems, Data Science,
Business Administration, Economics, Engineering, Mathematics, Natural Sciences, Medicine & Health, Humanities & Social
Sciences, Other. Hər mənbənin öz sahələri (Çin MoE fənləri, MIT departamentləri, OpenAlex sahələri, O*NET SOC
qrupları) `recsys/data/sources/taxonomy.py`-də açıq qaydalarla xəritələnir; yeni departament metadata ilə əlavə oluna bilər.

## Texnologiya aşkarlama

44 açıq açar söz qaydası (`catalog.py → TECH_PATTERNS`) O*NET texnologiya adlarına (Python, SQL, MATLAB, Excel …)
uyğunlaşdırır; həm ingilis, həm Çin mətnində işləyir. 749 resurs ən azı bir texnologiya ilə işarələnib. Çoxmənalı sözlər (spark, swift, excel, react) üçün kontekst tələb olunur: məsələn, "spark-ignition" və ya "excel at" texnologiya sayılmır.
