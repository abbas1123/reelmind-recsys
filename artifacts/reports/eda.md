# EDA hesabatı — MOOCCubeX (tələbə → kurs qeydiyyatları)

Bu fayl `recsys preprocess` tərəfindən avtomatik yaradılır. Bütün rəqəmlər real datadan hesablanıb.
Siqnal: **binary implicit feedback** — 1 = tələbə kursa yazılıb. Bu, kursu bəyəndiyi və ya bitirdiyi demək deyil.

## Alt-dəstin seçilməsi (reproducible)

| Addım | Sətir / say |
|---|---|
| raw_enrolments | 11,807,090 |
| raw_users | 3,330,294 |
| in_course_catalog | 11,523,119 |
| first_enrolment_per_pair | 11,523,119 |
| in_time_window | 11,523,119 |
| after_k_core | 8,496,686 |
| users_after_k_core | 680,075 |
| after_user_sample_and_k_core | 1,246,590 |
| k_core_iterations | 7 |
| final_users | 99,785 |
| final_items_with_interactions | 2,492 |

## Əsas göstəricilər

| Göstərici | Dəyər |
|---|---|
| Tələbə | 99,785 |
| Kataloqdakı kurs | 3,781 |
| Qeydiyyatı olan kurs | 2,492 |
| Qeydiyyatsız kurs (content cold start) | 1,289 |
| Qeydiyyat | 1,246,590 |
| Sparsity | 99.6696% |
| Tələbə başına kurs (min / median / max) | 3 / 5 / 1869 |
| Kurs başına tələbə (min / median / max) | 10 / 178 / 15386 |
| Populyarlıq Gini | 0.785 |
| Ən populyar 1% kursun qeydiyyat payı | 11.3% |
| Konsepti olan kurs | 887 |
| Zaman aralığı (UTC) | 2019-08-16 — 2020-12-07 |

## Validasiya

Daxil olan qeydiyyat: 1,246,590; qalan: 1,246,590.

| Qayda | Silinən sətir |
|---|---|
| missing_values | 0 |
| non_integer_rating | 0 |
| rating_out_of_range | 0 |
| timestamp_out_of_range | 0 |
| unknown_item | 0 |
| duplicate_user_item | 0 |

## Split (əsas: qlobal temporal)

| Hissə | Qeydiyyat | Tələbə | Warm tələbə | Cold tələbə | Yeni kurs | Tarix |
|---|---|---|---|---|---|---|
| train | 997,272 | 93,094 | — | — | — | 2019-08-16 — 2020-08-20 |
| val | 124,659 | 27,073 | 21467 | 5606 | 103 | 2020-08-20 — 2020-10-11 |
| test | 124,659 | 23,660 | 22575 | 1085 | 55 | 2020-10-11 — 2020-12-07 |

Qeyd: qlobal zaman kəsiyi gələcəyi keçmişdən proqnozlaşdırmağı təqlid edir; kəsikdən sonra ilk dəfə görünən tələbələr real cold-start istifadəçiləridir və ayrıca protokolla qiymətləndirilir.

## Qrafiklər

![enrolments_per_user.png](eda/enrolments_per_user.png)
![item_long_tail.png](eda/item_long_tail.png)
![category_counts.png](eda/category_counts.png)
![enrolments_over_time.png](eda/enrolments_over_time.png)
