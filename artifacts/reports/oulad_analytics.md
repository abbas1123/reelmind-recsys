# OULAD learning analytics hesabatı

Sual: Predict Fail/Withdrawn from the first 28 days of activity.

Tələbə (modelləşdirilən): 27,553 · risk payı 44.2% · split {'train': 11818, 'val': 6516, 'test': 9219, 'val_presentations': ['2014B'], 'test_presentations': ['2014J']}

Demoqrafik sahələr feature kimi istifadə edilmir: gender, region, highest_education, imd_band, age_band, disability.

Seçilən model: **gradient_boosting** {'learning_rate': 0.05, 'max_leaf_nodes': 15}

| Model | test ROC-AUC | PR-AUC | F1 | Recall | Precision |
|---|---|---|---|---|---|
| logistic_regression | 0.7121 | 0.5828 | 0.6289 | 0.6887 | 0.5786 |
| gradient_boosting | 0.7285 | 0.6520 | 0.6346 | 0.7916 | 0.5295 |
| majority baseline | 0.5000 | 0.4081 | — | — | — |

Seçilən modelin test ROC-AUC 95% CI: [0.7171586932145582, 0.7397060996126131]

## Ən vacib feature-lər (test, permutation)

| Feature | AUC azalması |
|---|---|
| early_score_mean | 0.0923 |
| missed_early_assessments | 0.0426 |
| early_assessments_submitted | 0.0344 |
| early_submit_delay | 0.0201 |
| active_days | 0.0169 |
| clicks_week_4 | 0.0135 |
| num_of_prev_attempts | 0.0077 |
| clicks_oucontent | 0.0061 |
| clicks_week_2 | 0.0049 |
| clicks_week_3 | 0.0039 |
| clicks_quiz | 0.0031 |
| clicks_subpage | 0.0030 |

## Aktivlik kvartilinə görə risk

| Kvartil | Tələbə | Risk payı | Median klik |
|---|---|---|---|
| Q1 (lowest) | 6,889 | 62.5% | 41 |
| Q2 | 6,888 | 48.4% | 149 |
| Q3 | 6,888 | 38.6% | 318 |
| Q4 (highest) | 6,888 | 27.1% | 724 |

## Ədalət auditi (test)

**gender**

| Qrup | n | Risk payı | İşarələnən | Recall | FPR |
|---|---|---|---|---|---|
| F | 3876 | 38.5% | 62.0% | 76.6% | 52.9% |
| M | 5343 | 42.5% | 60.2% | 80.8% | 45.0% |

**age_band**

| Qrup | n | Risk payı | İşarələnən | Recall | FPR |
|---|---|---|---|---|---|
| 0-35 | 6314 | 42.2% | 63.6% | 80.7% | 51.1% |
| 35-55 | 2818 | 37.8% | 55.9% | 75.8% | 43.8% |

**disability**

| Qrup | n | Risk payı | İşarələnən | Recall | FPR |
|---|---|---|---|---|---|
| N | 8362 | 39.6% | 60.5% | 79.0% | 48.4% |
| Y | 857 | 52.9% | 65.7% | 80.4% | 49.3% |

**imd_band**

| Qrup | n | Risk payı | İşarələnən | Recall | FPR |
|---|---|---|---|---|---|
| 0-10% | 820 | 49.3% | 63.2% | 77.5% | 49.3% |
| 10-20 | 912 | 47.6% | 64.3% | 82.7% | 47.5% |
| 20-30% | 974 | 46.0% | 61.9% | 79.5% | 47.0% |
| 30-40% | 982 | 41.6% | 63.6% | 80.2% | 51.8% |
| 40-50% | 925 | 41.0% | 62.6% | 78.9% | 51.3% |
| 50-60% | 922 | 40.5% | 61.7% | 77.7% | 50.8% |
| 60-70% | 887 | 37.7% | 58.6% | 77.2% | 47.4% |
| 70-80% | 873 | 38.9% | 59.3% | 80.6% | 45.8% |
| 80-90% | 811 | 35.5% | 61.9% | 80.2% | 51.8% |
| 90-100% | 747 | 33.2% | 56.5% | 79.0% | 45.3% |
| nan | 366 | 28.7% | 49.7% | 70.5% | 41.4% |

Məhdudiyyət: Seven modules of one UK distance-learning university (2013-2014). Correlational evidence; not applied to individual app users.
