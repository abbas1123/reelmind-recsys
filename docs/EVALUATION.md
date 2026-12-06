# Qiymətləndirmə metodologiyası və nəticələr

Bütün rəqəmlər iki hesabatdan götürülüb:

- `artifacts/reports/model_comparison.json` (və `model_comparison.md`): MOOCCubeX üzərində tövsiyə modelləri;
- `artifacts/reports/oulad_analytics.json` (və `oulad_analytics.md`): OULAD erkən risk analitikası.

Son tam işləmə: seed 42, CPU, `recsys train` 22.4 dəqiqə (quick mode deyil). Eyni seed və eyni data ilə nəticələr
təkrarlanır (`tests/integration/test_real_pipeline.py`-də popularity və EASE üçün yoxlanır).

Nə ölçülə bilir, nə ölçülə bilməz — bu sənədin əsas fikri budur:

| Komponent | Ölçülür? | Necə |
|---|---|---|
| MOOCCubeX kurs tövsiyəsi (collaborative, content, hybrid) | Bəli | temporal split, offline ranking metrikləri, bootstrap CI |
| Cold-start (yeni tələbə, 0/1/3 kurs) | Bəli | simulyasiya: test tələbəsinin ilk *n* qeydiyyatı tarixçə kimi verilir |
| OULAD erkən risk modeli | Bəli | modul təqdimatına görə temporal split, ROC-AUC, ədalət auditi |
| Kitab, məqalə, OCW, karyera, bacarıq, texnologiya, roadmap | Xeyr (açıq ground-truth yoxdur) | sənədləşdirilmiş heuristic + unit testlər + sanity yoxlamaları |

## 1. MOOCCubeX: protokol

1. **Feedback:** binar implicit. Bir qeydiyyat = 1 (`protocol.feedback = "implicit"`, `relevance_threshold = 1`).
   Qeydiyyat maraq göstərir; bəyənmə və ya bitirmə deyil.
2. **Split:** qlobal temporal — train 997 272 · val 124 659 · test 124 659 qeydiyyat
   ([DATASET.md](DATASET.md)). Leakage avtomatik yoxlanır.
3. **Tuning:** hər model `train`-də öyrədilir, hər grid konfiqurasiyası `val`-da qiymətləndirilir.
   Seçim qaydası: warm tələbələrdə ən yüksək `val ndcg@10` (bərabərlikdə kataloq coverage-i).
4. **Test:** seçilmiş konfiqurasiya `train+val`-da yenidən öyrədilir və `test`-də bir dəfə qiymətləndirilir.
   Test nəticəsi heç bir qərarda istifadə olunmur.
5. **Tapşırıqlar** (`protocol.tasks`):
   - warm: val 21 467, test 22 575 tələbə (train-də tarixçəsi və held-out hissədə qeydiyyatı olan);
   - cold: train-də tarixçəsi olmayan tələbələr, ilk *n* ∈ {0, 1, 3} qeydiyyat açılır
     (test: 1 085 / 1 085 / 603, val: 5 606 / 4 931 / 2 674 tələbə);
   - robustness: per-user temporal split, 99 785 tələbə (seçimdə istifadə olunmur).
6. **Namizədlər:** tələbənin artıq yazıldığı kurslar çıxarılır.
7. **CI:** test NDCG@10 üçün 1 000 nümunəli bootstrap 95% etibar intervalı.
8. **Serving:** seçilmiş model bütün qeydiyyatlarda (1 246 590) yenidən öyrədilib saxlanılır.

## 2. Metriklər

| Metrik | Mənası |
|---|---|
| Precision@K | top-K-nın neçə faizi test dövründə qeydiyyatdır |
| Recall@K | test qeydiyyatlarının neçə faizi top-K-dadır |
| NDCG@K | yuxarı sıralardakı hit-lər daha çox çəki alır (**əsas metrik**, K = 10) |
| MAP@K, MRR@K | hit-lərin sırasına həssas ortalamalar |
| HitRate@K | ən azı bir hit olan tələbələrin payı |
| Coverage@10 | kataloqun neçə faizi kiminsə top-10-unda görünür |
| ILD@10 | siyahı daxilində fənn sahəsi müxtəlifliyi |
| Novelty@10 | −log₂(populyarlıq payı) ortalaması; yüksək = az tanınan kurslar |
| Gini@10 | tövsiyələrin kurslar arasında bərabərsizliyi |

## 3. Modellər və seçilmiş parametrlər

| Model | Ailə | Ən yaxşı parametrlər |
|---|---|---|
| popularity | baseline | `{"half_life_events": 100000}` |
| user_knn | collaborative | `{"k": 400}` |
| item_knn | collaborative | `{"k": 800, "shrink": 100}` |
| pure_svd | collaborative | `{"factors": 16}` |
| ials | collaborative | `{"factors": 128, "reg": 50.0, "alpha": 40.0, "iterations": 10}` |
| ease | collaborative | `{"lambda_": 500}` |
| content_tfidf | content | `{"k": 100, "weighting": "binary"}` |
| content_embedding | content | `{"k": 100, "weighting": "binary"}` (multilingual E5-small) |
| hybrid | hybrid | `{"cf": "ease", "cb": "content_embedding", "warm_min_history": 3}` |

## 4. Nəticələr (warm tələbələr)

| Model | val NDCG@10 | test NDCG@10 [95% CI] | test Recall@20 | test HR@10 | Coverage@10 | ILD@10 | Novelty@10 |
|---|---|---|---|---|---|---|---|
| **hybrid** | 0.0816 | **0.0846** [0.082, 0.087] | 0.1630 | 0.2806 | 0.535 | 0.906 | 5.53 |
| ease | 0.0793 | 0.0852 [0.083, 0.088] | 0.1661 | 0.2718 | 0.463 | 0.937 | 5.56 |
| user_knn | 0.0766 | 0.0854 [0.083, 0.088] | 0.1736 | 0.2878 | 0.394 | 0.937 | 5.26 |
| item_knn | 0.0763 | 0.0808 [0.078, 0.083] | 0.1461 | 0.2518 | 0.462 | 0.925 | 5.64 |
| ials | 0.0704 | 0.0804 [0.078, 0.083] | 0.1519 | 0.2295 | 0.440 | 0.951 | 6.27 |
| pure_svd | 0.0462 | 0.0474 [0.046, 0.049] | 0.0996 | 0.2035 | 0.058 | 0.913 | 5.10 |
| popularity | 0.0429 | 0.0303 [0.029, 0.031] | 0.0575 | 0.1625 | 0.006 | 0.981 | 4.88 |
| content_embedding | 0.0226 | 0.0222 [0.021, 0.023] | 0.0572 | 0.0742 | 0.931 | 0.842 | 10.99 |
| content_tfidf | 0.0204 | 0.0205 [0.019, 0.022] | 0.0552 | 0.0718 | 0.877 | 0.803 | 12.33 |

**Şərh.**

- Collaborative modellər (EASE, UserKNN, ItemKNN, iALS) popularity baseline-ı (test NDCG@10 0.0303) təxminən 2.6–2.8
  dəfə üstələyir. Davranış siqnalı real məlumat daşıyır.
- Hybrid validation-da birincidir (0.0816) və ona görə seçilib. Testdə EASE (0.0852) və UserKNN (0.0854) bir az
  yüksəkdir, amma üç modelin 95% CI-ləri üst-üstə düşür: test fərqi statistik olaraq əhəmiyyətli deyil.
  Hybrid-in validation nəticəsi optimistdir, çünki çəkiləri də validation-da seçilib (bax Məhdudiyyətlər).
- Hybrid eyni dəqiqlik səviyyəsində kataloqun daha böyük hissəsini əhatə edir (Coverage@10 0.535, EASE 0.463,
  UserKNN 0.394) və cold-start tələbələrə də cavab verir (bölmə 5). Serving üçün seçimin əsas səbəbi budur.
- Content modelləri təkbaşına zəifdir (≈ 0.02), amma ən geniş coverage və novelty verir. Hybrid-də onların payı
  kiçikdir (0.1–0.2), lakin yeni və az populyar kursları üzə çıxarır.
- PureSVD validation-da 16 faktor seçib və çox dar siyahılar verir (Coverage 0.058).

### Hybrid çəkiləri (validation-da axtarılıb)

Tarixçənin uzunluğuna görə üç qrup: cold = 0 kurs, light = 1–2 kurs, warm = ≥ 3 kurs (`warm_min_history = 3`).

| Qrup | CF (EASE) | Content (E5) | Popularity |
|---|---|---|---|
| cold | 0.0 | 0.0 | 1.0 |
| light | 0.9 | 0.1 | 0.0 |
| warm | 0.6 | 0.2 | 0.2 |

## 5. Cold-start (test NDCG@10)

| Açılan kurs sayı | hybrid | popularity | ease | content_embedding |
|---|---|---|---|---|
| 0 | 0.0489 | 0.0489 | 0.0000 | 0.0000 |
| 1 | 0.2159 | 0.0423 | 0.2155 | 0.1113 |
| 3 | 0.2157 | 0.0404 | 0.2074 | 0.0925 |

- Tarixçə yoxdursa, hybrid popularity ilə eynidir (cold çəkisi pop = 1.0). Tətbiqdə bu boşluğu onboarding profili
  doldurur (bölmə 7).
- Bir kurs belə kifayətdir: NDCG@10 0.0489-dan 0.2159-a qalxır. Cold tələbələrin gələcək qeydiyyatları adətən ilk
  kurslarına yaxındır, ona görə bu dəyərlər warm tapşırıqdan yüksəkdir. Tapşırıqlar fərqli olduğundan iki cədvəl
  birbaşa müqayisə edilmir.

## 6. Robustness (per-user temporal split, test NDCG@10, 99 785 tələbə)

| hybrid | ease | user_knn | item_knn | ials | pure_svd | popularity | content_embedding | content_tfidf |
|---|---|---|---|---|---|---|---|---|
| 0.1773 | 0.1832 | 0.1749 | 0.1576 | 0.1752 | 0.0688 | 0.0252 | 0.0583 | 0.0584 |

Modellərin sırası qlobal split ilə uyğundur: collaborative ≫ content > popularity. Bu protokolda digər tələbələrin
gələcək qeydiyyatları train-ə düşür, ona görə dəyərlər yalnız robustness üçün göstərilir.

## 7. Profil əsaslı tövsiyə (kitab, məqalə, OCW, karyera, bacarıq, texnologiya)

Heç bir açıq dataset sərbəst mətnli tələbə profilini kitab, məqalə və ya peşə seçimi ilə əlaqələndirmir. Ona görə bu
tövsiyələr **öyrədilmir və offline metriklə ölçülmür**; onlar sənədləşdirilmiş heuristic-dir
(`recsys/inference/academic.py`, çəkilər `configs/default.yaml → academic`).

Hər resurs növü daxilində hər siqnal [0, 1]-ə min-max ilə miqyaslanır:

```
score = 0.55·semantic + 0.15·overlap + 0.20·behavior + 0.10·popularity
        + 0.25·max sim(müsbət feedback) − 0.35·max sim(rədd edilmiş)
        + kiçik üstünlük bonusları (departament, dil, format, səviyyə)
```

| Siqnal | Mənbə |
|---|---|
| semantic | profil mətni və resurs mətni arasında multilingual E5 kosinusu (`query:` / `passage:` prefiksləri) |
| overlap | maraqlar, istənilən bacarıqlar, departament və karyera bacarıqlarının resursun sahə/texnologiya etiketlərində payı |
| behavior | MOOCCubeX kursları: yuxarıdakı hybrid modelin fold-in balı; digər növlər: qəbul edilmiş resurslara oxşarlıq |
| popularity | mənbənin öz siqnalı (qeydiyyat, sitat, nəşr sayı, peşə sayı), log miqyas |

Niyə bu çəkilər:

- **Semantic əsas siqnaldır (0.55).** Onboarding-dən sonra yeganə zəngin məlumat profil mətnidir. E5 həm Çin, həm
  ingilis mətnində işləyir.
- **Overlap (0.15)** tələbənin açıq seçdiyi terminləri birbaşa mükafatlandırır və izahları ("Matches your interest:
  …") mümkün edir.
- **Behavior (0.20)** yalnız feedback olandan sonra işə düşür. Collaborative modellər testdə popularity-ni 2.6–2.8 dəfə
  üstələdiyi üçün bu siqnala popularity-dən çox çəki verilib.
- **Popularity (0.10)** yalnız bərabər namizədləri ayırır. Kitablarda nəşr sayı köhnə klassikləri üstün tutur.
- **Rədd cəzası (0.35) müsbət bonusdan (0.25) böyükdür:** rədd açıq neqativ siqnaldır, qəbul isə yalnız maraqdır.
- **MMR λ = 0.8:** siyahıda eyni mövzunun təkrarını azaldır, uyğunluğu az itirir.
- E5 kosinusları sıxdır (əlaqəsiz mətnlər belə ≈ 0.75–0.80), ona görə "güclü oxşarlıq" həddi 0.88, feedback
  oxşarlığı [0.80, 1] aralığından [0, 1]-ə yenidən miqyaslanır.

**Karyera və bacarıq boşluğu.** O*NET 31.0 tələblər cədvəlindən: peşə üçün importance ≥ 3.0 olan bacarıq və bilik
sahələri, eləcə də texnologiyalar (əvvəlcə "Hot Technology"). Boşluq = bu siyahıdan tələbənin bacarıqlarında
olmayanlar. Hər boşluq üçün resurslar yalnız etiketə görə və ya güclü semantik oxşarlıqla (≥ 0.88) seçilir.

**Roadmap.** Hədəflər: istənilən bacarıqlar, sonra karyera boşluğu (bacarıqlar importance sırası ilə, hot
texnologiyalarla növbələşir). Hər hədəf üçün tələbənin dillərində 2 kurs və 1 kitab. Sıralama: MOOCCubeX
prerequisite qrafı (1 163 kənar), sonra səviyyə, sonra prioritet. Semestr tutumu: floor(həftəlik saat / 6) kurs və
bir kitab.

**Necə yoxlanılır** (metrik deyil, düzgünlük yoxlaması):

- `tests/unit/test_academic.py`: sintetik kataloqda növ filtri və maraq sırası, departament filtri, feedback olan
  resursların çıxarılması, O*NET importance həddi (coverage 0.5), karyera skill match, axtarış, prerequisite sırası,
  semestr tutumu.
- `tests/api/test_api.py`: real kataloqda hər növ üçün tövsiyə, feedback-dən sonra siyahının dəyişməsi, skill gap,
  roadmap, axtarış, provenance.
- `recsys evaluate`: serving artefaktlarını yoxlayır, cold-start, fold-in və nümunə akademik profil üçün siyahı çap
  edir (`"ok": true`, `"academic_ok": true`).
- Frontend e2e (Playwright, 5 ssenari): onboarding və bütün dashboard bölmələri; rədd edilən tövsiyənin növbəti
  siyahıdan çıxması; skill gap və roadmap; axtarış və provenance; hesabat səhifələri.

## 8. OULAD erkən risk analitikası

Sual: ilk 28 günün aktivliyindən Fail/Withdrawn nəticəsini proqnozlaşdırmaq. Bu, tövsiyə sistemindən ayrı analitik
tapşırıqdır. **OULAD tələbələri tətbiq istifadəçiləri və ya MOOCCubeX tələbələri ilə birləşdirilmir.**

- 27 553 tələbə, risk payı 44.2%.
- Split təqdimata görə: train 11 818 · val 6 516 (2014B) · test 9 219 (2014J).
- Demoqrafik sahələr (gender, region, highest_education, imd_band, age_band, disability) feature kimi istifadə
  edilmir; yalnız ədalət auditində qrup kimi istifadə olunur.

| Model | test ROC-AUC | PR-AUC | F1 | Recall | Precision |
|---|---|---|---|---|---|
| logistic_regression | 0.7121 | 0.5828 | 0.6289 | 0.6887 | 0.5786 |
| **gradient_boosting** | **0.7285** [0.717, 0.740] | 0.6520 | 0.6346 | 0.7916 | 0.5295 |
| majority baseline | 0.5000 | 0.4081 | — | — | — |

Ən vacib feature-lər (test permutation, AUC azalması): `early_score_mean` 0.0923, `missed_early_assessments` 0.0426,
`early_assessments_submitted` 0.0344. Ən az aktiv kvartildə risk payı 62.5%, ən aktivdə 27.1%.

Ədalət auditi (test): recall qruplar arasında yaxındır (gender F 76.6% / M 80.8%; disability N 79.0% / Y 80.4%), amma
false positive rate fərqlənir (F 52.9% / M 45.0%). Model fərdi qərar üçün deyil, kohort səviyyəsində analitika
üçündür. Tam cədvəllər: `artifacts/reports/oulad_analytics.md`.

## 9. Məhdudiyyətlər

`model_comparison.json → limitations`-dan:

- MOOCCubeX XuetangX platformasının datasıdır (Çin, 2015–2020); kurslar Çin dilindədir. Nəticələr başqa universitet
  və ölkəyə birbaşa köçürülmür.
- Siqnal implicit-dir: qeydiyyat kursun bəyənildiyini və ya bitirildiyini sübut etmir. Video və tapşırıq qeydləri
  (20+ GB) bu versiyada istifadə edilmir.
- Relevant = test dövründəki hər qeydiyyat. Faydalı olardı, amma yazılmadığı kurslar "səhv" sayılır; mütləq dəyərlər
  aşağı qiymətləndirilir.
- k-core filtri və seeded-hash nümunəsi aktiv tələbələrə doğru meyl yaradır.
- Hybrid çəkiləri və komponentləri validation-da seçildiyi üçün hybrid-in validation nəticəsi optimistdir; qərəzsiz
  müqayisə test sütunlarıdır.
- Kitab, məqalə, karyera və texnologiya tövsiyələri üçün ground-truth yoxdur (bölmə 7).
- O*NET ABŞ əmək bazarını təsvir edir.
- OULAD bir Britaniya distant universitetinin 7 modulunu (2013–2014) əhatə edir; nəticələr korrelyativdir.
- Offline metriklər onlayn keyfiyyətin (A/B test, istifadəçi tədqiqatı) əvəzi deyil.
