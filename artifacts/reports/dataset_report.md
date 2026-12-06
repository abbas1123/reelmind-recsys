# Dataset hesabatı

`recsys build-catalog` tərəfindən avtomatik yaradılır. Bütün rəqəmlər real mənbələrdən hesablanıb; heç bir resurs, reytinq və ya təsvir uydurulmayıb.

Cəmi resurs: **14,476** · təkrarlanan (silinən) id: 0

| Tip | Say |
|---|---|
| paper | 3,896 |
| mooc_course | 3,781 |
| ocw_course | 2,587 |
| book | 1,894 |
| technology | 1,234 |
| career | 1,016 |
| skill | 68 |

## MIT OpenCourseWare

Lisenziya: CC BY-NC-SA 4.0 (MIT OpenCourseWare)

**ocw_course** — 2,587 sətir

| Sahə | Boş |
|---|---|
| description | 0 (0%) |
| language | 0 (0%) |
| subjects | 0 (0%) |
| departments | 0 (0%) |
| level | 83 (3%) |
| formats | 866 (33%) |
| authors | 6 (0%) |
| year | 4 (0%) |
| url | 0 (0%) |
| license | 0 (0%) |
| popularity | 0 (0%) |
| technologies | 2,511 (97%) |

Yükləmə/seçim qaydaları:

```json
{
 "url": "https://api.learn.mit.edu/api/v1/courses/",
 "params": {
  "platform": "ocw",
  "limit": 100
 }
}
```

Məhdudiyyət: Course materials of MIT, not electives of the student's university. The API gives no syllabus text, reading lists or structured prerequisites; prerequisites appear only when the description states them.

## MOOCCubeX (XuetangX, THU-KEG)

Lisenziya: MOOCCubeX research data (THU-KEG); academic research use, cite Yu et al. 2021

**mooc_course** — 3,781 sətir

| Sahə | Boş |
|---|---|
| description | 89 (2%) |
| language | 0 (0%) |
| subjects | 2,890 (76%) |
| departments | 0 (0%) |
| level | 3,781 (100%) |
| formats | 0 (0%) |
| authors | 46 (1%) |
| year | 3,781 (100%) |
| url | 3,781 (100%) |
| license | 0 (0%) |
| popularity | 1,289 (34%) |
| technologies | 3,652 (97%) |

Yükləmə/seçim qaydaları:

```json
{
 "base_url": "https://lfs.aminer.cn/misc/moocdata/data/mooccube2",
 "files": {
  "entities/course.json": 44660123,
  "entities/user.json": 806781726,
  "entities/school.json": 627336,
  "entities/teacher.json": 9103499,
  "relations/course-field.json": 62687,
  "relations/concept-course.txt": 19483276,
  "relations/course-school.txt": 58353,
  "relations/course-teacher.txt": 1595463,
  "prerequisites/cs.json": 90196535,
  "prerequisites/math.json": 61381372
 },
 "version": "MOOCCubeX (CIKM 2021 release, files dated 2021-06/11)"
}
```

Məhdudiyyət: Chinese-language MOOCs from XuetangX (2015-2020). Enrolment is implicit feedback: it shows interest, not satisfaction or completion. Only ~15% of courses carry human discipline labels; the rest are derived from linked concepts. No public course URLs are provided.

## O*NET 31.0 (USDOL/ETA)

Lisenziya: CC BY 4.0 (O*NET 31.0 Database, USDOL/ETA)

**career** — 1,016 sətir

| Sahə | Boş |
|---|---|
| description | 0 (0%) |
| language | 0 (0%) |
| subjects | 108 (11%) |
| departments | 0 (0%) |
| level | 1,016 (100%) |
| formats | 1,016 (100%) |
| authors | 0 (0%) |
| year | 1,016 (100%) |
| url | 0 (0%) |
| license | 0 (0%) |
| popularity | 1,016 (100%) |
| technologies | 1,016 (100%) |

**skill** — 68 sətir

| Sahə | Boş |
|---|---|
| description | 0 (0%) |
| language | 0 (0%) |
| subjects | 0 (0%) |
| departments | 0 (0%) |
| level | 68 (100%) |
| formats | 68 (100%) |
| authors | 68 (100%) |
| year | 68 (100%) |
| url | 0 (0%) |
| license | 0 (0%) |
| popularity | 0 (0%) |
| technologies | 67 (99%) |

**technology** — 1,234 sətir

| Sahə | Boş |
|---|---|
| description | 1,234 (100%) |
| language | 0 (0%) |
| subjects | 0 (0%) |
| departments | 0 (0%) |
| level | 1,234 (100%) |
| formats | 1,234 (100%) |
| authors | 1,234 (100%) |
| year | 1,234 (100%) |
| url | 0 (0%) |
| license | 0 (0%) |
| popularity | 0 (0%) |
| technologies | 1,234 (100%) |

Yükləmə/seçim qaydaları:

```json
{
 "url": "https://www.onetcenter.org/dl_files/database/db_31_0_text.zip",
 "version": "31.0"
}
```

Məhdudiyyət: Describes the U.S. labour market (job titles, skills, technologies). Importance ratings come from U.S. incumbents/analysts and may differ in other countries.

## OpenAlex

Lisenziya: CC0 1.0 (OpenAlex metadata); full text under each paper's own licence

**paper** — 3,896 sətir

| Sahə | Boş |
|---|---|
| description | 0 (0%) |
| language | 0 (0%) |
| subjects | 0 (0%) |
| departments | 0 (0%) |
| level | 3,896 (100%) |
| formats | 0 (0%) |
| authors | 1 (0%) |
| year | 3 (0%) |
| url | 0 (0%) |
| license | 0 (0%) |
| popularity | 0 (0%) |
| technologies | 3,654 (94%) |

Yükləmə/seçim qaydaları:

```json
{
 "url": "https://api.openalex.org/works",
 "subfields": {
  "1702": "Artificial Intelligence",
  "1707": "Computer Vision and Pattern Recognition",
  "1710": "Information Systems",
  "1712": "Software",
  "1705": "Computer Networks and Communications",
  "1708": "Hardware and Architecture",
  "1709": "Human-Computer Interaction",
  "1703": "Computational Theory and Mathematics",
  "1706": "Computer Science Applications",
  "1711": "Signal Processing",
  "2613": "Statistics and Probability",
  "1802": "Information Systems and Management",
  "1404": "Management Information Systems",
  "1408": "Strategy and Management",
  "1406": "Marketing",
  "2003": "Finance",
  "2002": "Economics and Econometrics",
  "2604": "Applied Mathematics",
  "2208": "Electrical and Electronic Engineering",
  "2210": "Mechanical Engineering"
 },
 "per_slice": 100,
 "recent_from": 2019,
 "filters": "type:article|review, has_abstract:true",
 "sort": "cited_by_count:desc"
}
```

Məhdudiyyət: Most-cited papers per subfield (all-time and recent). Citation counts favour older papers; abstracts are publisher-provided and missing for some works.

## Open Library

Lisenziya: CC0 1.0 (Open Library metadata)

**book** — 1,894 sətir

| Sahə | Boş |
|---|---|
| description | 1,353 (71%) |
| language | 15 (1%) |
| subjects | 0 (0%) |
| departments | 0 (0%) |
| level | 1,894 (100%) |
| formats | 0 (0%) |
| authors | 0 (0%) |
| year | 1 (0%) |
| url | 0 (0%) |
| license | 0 (0%) |
| popularity | 0 (0%) |
| technologies | 1,520 (80%) |

Yükləmə/seçim qaydaları:

```json
{
 "url": "https://openlibrary.org/search.json",
 "subjects": [
  "computer programming",
  "computer science",
  "algorithms",
  "data structures (computer science)",
  "artificial intelligence",
  "machine learning",
  "data mining",
  "database management",
  "software engineering",
  "computer networks",
  "computer security",
  "operating systems (computers)",
  "python (computer program language)",
  "java (computer program language)",
  "javascript (computer program language)",
  "c (computer program language)",
  "web site development",
  "management information systems",
  "information technology",
  "statistics",
  "probabilities",
  "linear algebra",
  "calculus",
  "discrete mathematics",
  "economics",
  "microeconomics",
  "macroeconomics",
  "econometrics",
  "management",
  "marketing",
  "entrepreneurship",
  "accounting",
  "finance",
  "project management",
  "electrical engineering",
  "mechanical engineering",
  "engineering mathematics"
 ],
 "per_subject": 80,
 "sort": "editions",
 "fiction_filter": [
  "fiction",
  "novel",
  "juvenile literature",
  "comic books",
  "science fiction",
  "fantasy"
 ]
}
```

Məhdudiyyət: Subject-driven subset (most editions per subject). Descriptions exist for part of the works. Popularity = number of editions, which favours older classics.

## University elective catalogue

Status: **empty** 

Məhdudiyyət: No official catalogue is bundled. Electives appear only after an institution imports its file.

## Davranış alt-dəsti (MOOCCubeX)

Tələbə: 99,785 · kurs: 2,492 · qeydiyyat: 1,246,590

Filtrləmə addımları: bax `artifacts/reports/eda.md`.

## OULAD

```json
{
 "source": "OULAD",
 "license": "CC BY 4.0 (Kuzilek et al., Scientific Data 2017)",
 "modules": 7,
 "presentations": [
  "2013B",
  "2013J",
  "2014B",
  "2014J"
 ],
 "enrolments": 32593,
 "excluded_unregistered_before_cutoff": 5040,
 "features": [
  "clicks_total",
  "clicks_before_start",
  "clicks_week_1",
  "clicks_week_2",
  "clicks_week_3",
  "clicks_week_4",
  "clicks_forumng",
  "clicks_homepage",
  "clicks_oucontent",
  "clicks_ouwiki",
  "clicks_quiz",
  "clicks_resource",
  "clicks_subpage",
  "clicks_url",
  "active_days",
  "distinct_resources",
  "early_assessments_submitted",
  "early_score_mean",
  "early_submit_delay",
  "early_assessments_due",
  "missed_early_assessments",
  "registered_days_before_start",
  "num_of_prev_attempts",
  "studied_credits",
  "no_activity"
 ],
 "students_modelled": 27553,
 "at_risk_share": 0.4416216020034116,
 "split": {
  "train": 11818,
  "val": 6516,
  "test": 9219,
  "val_presentations": [
   "2014B"
  ],
  "test_presentations": [
   "2014J"
  ]
 }
}
```

## Layihənin hesabladığı sahələr

- `technologies`: 822 resursda 44 açar söz qaydasından biri tapılıb (mətn texnologiyanı *xatırladır*).
- MOOCCubeX prerequisite kənarları (insan etiketli konsept cütlərindən): 1,163
- O*NET tələblər cədvəli: 93,636 sətir

Universitet kataloqu: **awaiting_official_data**

Student identifiers of MOOCCubeX and OULAD are separate namespaces and are never merged. App users are local profiles, unrelated to dataset students.
