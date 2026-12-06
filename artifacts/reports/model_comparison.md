# Model müqayisə hesabatı

Yaradılıb: 2026-12-06T16:32:08+00:00 · seed 42 · ümumi müddət 22.4 dəq

Bütün rəqəmlər `recsys train` tərəfindən real MOOCCubeX (tələbə → kurs) datası üzərində ölçülüb.

## Seçilmiş model

**hybrid** — qayda: highest validation ndcg@10 on warm users (tie-break: catalog coverage).

## Protokol

- Əsas split: **global_temporal** (80/10/10, zaman kəsiyi ilə). Modellər `train`-də öyrədilir, hiperparametrlər `val`-da seçilir, ən yaxşı konfiqurasiya `train+val` üzərində yenidən öyrədilib `test`-də **bir dəfə** qiymətləndirilir.
- Relevant: hər held-out qeydiyyat (implicit, dəyər ≥ 1.0). Tələbənin artıq yazıldığı kurslar namizədlərdən çıxarılır.
- Əsas metrik: `ndcg@10`; 95% CI istifadəçilər üzrə bootstrap ilə (1000 nümunə).
- Task ölçüləri (istifadəçi sayı): `val_warm`=21467, `test_warm`=22575, `secondary_test_warm`=99785, `cold_val_n0`=5606, `cold_val_n1`=4931, `cold_val_n3`=2674, `cold_test_n0`=1085, `cold_test_n1`=1085, `cold_test_n3`=603

## Warm istifadəçilər — əsas cədvəl

| Model | Ailə | val ndcg@10 | test ndcg@10 (95% CI) | test P@10 | test Recall@20 | test MAP@10 | test HR@10 | coverage@10 | ILD@10 | novelty@10 |
|---|---|---|---|---|---|---|---|---|---|---|
| **hybrid** | hybrid | 0.0816 | 0.0846 [0.0821, 0.0871] | 0.0342 | 0.1630 | 0.0542 | 0.2806 | 0.535 | 0.906 | 5.53 |
| ease | collaborative | 0.0793 | 0.0852 [0.0825, 0.0879] | 0.0329 | 0.1661 | 0.0557 | 0.2718 | 0.463 | 0.937 | 5.56 |
| user_knn | collaborative | 0.0766 | 0.0854 [0.0828, 0.0881] | 0.0347 | 0.1736 | 0.0541 | 0.2878 | 0.394 | 0.937 | 5.26 |
| item_knn | collaborative | 0.0763 | 0.0808 [0.0782, 0.0834] | 0.0308 | 0.1461 | 0.0540 | 0.2518 | 0.462 | 0.925 | 5.64 |
| ials | collaborative | 0.0704 | 0.0804 [0.0778, 0.0832] | 0.0282 | 0.1519 | 0.0554 | 0.2295 | 0.440 | 0.951 | 6.27 |
| pure_svd | collaborative | 0.0462 | 0.0474 [0.0458, 0.0489] | 0.0245 | 0.0996 | 0.0260 | 0.2035 | 0.058 | 0.913 | 5.10 |
| popularity | baseline | 0.0429 | 0.0303 [0.0291, 0.0315] | 0.0184 | 0.0575 | 0.0146 | 0.1625 | 0.006 | 0.981 | 4.88 |
| content_embedding | content | 0.0226 | 0.0222 [0.0209, 0.0234] | 0.0086 | 0.0572 | 0.0132 | 0.0742 | 0.931 | 0.842 | 10.99 |
| content_tfidf | content | 0.0204 | 0.0205 [0.0193, 0.0217] | 0.0082 | 0.0552 | 0.0121 | 0.0718 | 0.877 | 0.803 | 12.33 |

## Cold-start (test dövründə yeni istifadəçilər)

`nX` = yeni tələbənin ilk X real qeydiyyatı tarixçə kimi verilir, qalanı proqnozlaşdırılır. `n0` yalnız populyarlıq / onboarding ilə xidmət oluna bilər.

| Model | cold_test_n0 ndcg@10 | cold_test_n1 ndcg@10 | cold_test_n3 ndcg@10 |
|---|---|---|---|
| hybrid | 0.0489 | 0.2159 | 0.2157 |
| ease | 0.0000 | 0.2155 | 0.2074 |
| user_knn | 0.0000 | 0.1990 | 0.1831 |
| item_knn | 0.0000 | 0.2035 | 0.1909 |
| ials | 0.0000 | 0.2066 | 0.1986 |
| pure_svd | 0.0000 | 0.0902 | 0.0975 |
| popularity | 0.0489 | 0.0423 | 0.0404 |
| content_embedding | 0.0000 | 0.1113 | 0.0925 |
| content_tfidf | 0.0000 | 0.1042 | 0.0887 |

### Yeni kurslar (train-də qeydiyyatı olmayan, test-də relevant: 8242)

| Model | new-item Recall@20 |
|---|---|
| hybrid | 0.0005 |
| ease | 0.0000 |
| user_knn | 0.0000 |
| item_knn | 0.0000 |
| ials | 0.0000 |
| pure_svd | 0.0000 |
| popularity | 0.0000 |
| content_embedding | 0.0121 |
| content_tfidf | 0.0113 |

## Segmentlər (test, warm)

| Model | light ndcg@10 | heavy ndcg@10 | light istifadəçi | heavy istifadəçi |
|---|---|---|---|---|
| hybrid | 0.1392 | 0.0623 | 6550 | 16025 |
| ease | 0.1471 | 0.0599 | 6550 | 16025 |
| user_knn | 0.1506 | 0.0588 | 6550 | 16025 |
| item_knn | 0.1375 | 0.0576 | 6550 | 16025 |
| ials | 0.1514 | 0.0514 | 6550 | 16025 |
| pure_svd | 0.0596 | 0.0424 | 6550 | 16025 |
| popularity | 0.0263 | 0.0320 | 6550 | 16025 |
| content_embedding | 0.0433 | 0.0136 | 6550 | 16025 |
| content_tfidf | 0.0451 | 0.0104 | 6550 | 16025 |

## Robustness: per-user temporal split (seçimdə istifadə olunmur)

| Model | ndcg@10 | recall@20 |
|---|---|---|
| hybrid | 0.1773 | 0.3634 |
| ease | 0.1832 | 0.3831 |
| user_knn | 0.1749 | 0.3705 |
| item_knn | 0.1576 | 0.3198 |
| ials | 0.1752 | 0.3557 |
| pure_svd | 0.0688 | 0.1714 |
| popularity | 0.0252 | 0.0519 |
| content_embedding | 0.0583 | 0.1555 |
| content_tfidf | 0.0584 | 0.1532 |

## Hybrid

Komponentlər: CF = `ease`, content = `content_embedding`, popularity. Warm həddi: ≥ 3 qeydiyyat.

| Bucket | w_cf | w_cb | w_pop |
|---|---|---|---|
| cold | 0.0 | 0.0 | 1.0 |
| light | 0.9 | 0.1 | 0.0 |
| warm | 0.6 | 0.2 | 0.2 |

Weights and components are chosen on validation, so the validation number is optimistic; the test split is the unbiased check.

## Ən yaxşı hiperparametrlər

Explicit modellər (bias_baseline, biased_mf) öz hədəfləri — validation RMSE ilə seçilir; qalanları validation `ndcg@10` ilə.

| Model | Parametrlər | Seçim meyarı | Grid ölçüsü |
|---|---|---|---|
| hybrid | `{"cf": "ease", "cb": "content_embedding", "weights": {"cold": {"cf": 0.0, "cb": 0.0, "pop": 1.0}, "light": {"cf": 0.9, "cb": 0.1, "pop": 0.0}, "warm": {"cf": 0.6, "cb": 0.2, "pop": 0.2}}, "warm_min_history": 3}` | — | — |
| ease | `{"lambda_": 500}` | val ndcg@10 | 5 |
| user_knn | `{"k": 400}` | val ndcg@10 | 3 |
| item_knn | `{"k": 800, "shrink": 100}` | val ndcg@10 | 6 |
| ials | `{"factors": 128, "reg": 50.0, "alpha": 40.0, "iterations": 10}` | val ndcg@10 | 8 |
| pure_svd | `{"factors": 16}` | val ndcg@10 | 4 |
| popularity | `{"half_life_events": 100000}` | val ndcg@10 | 4 |
| content_embedding | `{"k": 100, "weighting": "binary"}` | val ndcg@10 | 3 |
| content_tfidf | `{"k": 100, "weighting": "binary"}` | val ndcg@10 | 3 |

## Limitlər

- MOOCCubeX XuetangX platformasının (Çin, 2015–2020) datasıdır; kurslar Çin dilindədir. Nəticələr başqa universitet və ölkəyə birbaşa köçürülmür.
- Siqnal implicit-dir: qeydiyyat = maraq. Qeydiyyat kursun bəyənildiyini və ya bitirildiyini sübut etmir; video/tapşırıq qeydləri (24 GB) bu versiyada istifadə edilmir.
- Relevant = test dövründəki hər qeydiyyat. Tələbənin yazılmadığı, amma faydalı olacaq kurslar 'səhv' sayılır, ona görə mütləq metrik dəyərləri aşağı qiymətləndirilir (offline qiymətləndirmənin ümumi problemi).
- Alt-dəst: k-core filtri və seeded-hash nümunəsi (EDA hesabatı). Çox az kursa yazılan tələbələr çıxarılıb; bu, aktiv tələbələrə doğru meyl yaradır.
- Hybrid çəkiləri və komponentləri validation-da seçildiyi üçün hybrid-in validation nəticəsi optimistdir; qərəzsiz müqayisə test sütunlarıdır.
- Per-user temporal (ikinci) protokolda digər tələbələrin gələcək qeydiyyatları train-ə düşür; nəticələr yalnız robustness üçün göstərilir, model seçimində istifadə olunmur.
- Demoqrafik sahələr (ad, cins, doğum ili, məktəb) oxunmur və istifadə edilmir.
- Kitab, məqalə, karyera və texnologiya tövsiyələri üçün açıq ground-truth yoxdur; onların profil çəkiləri sənədləşdirilmiş heuristic-dir (docs/EVALUATION.md). Burada yalnız MOOCCubeX kursları ölçülür.
- Offline metriklər onlayn keyfiyyətin (A/B test) əvəzi deyil.
