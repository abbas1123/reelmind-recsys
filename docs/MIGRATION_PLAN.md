# ReelMind → Academic & Career Recommendation System: miqrasiya planı

Bu sənəd layihənin film tövsiyə sistemindən (ReelMind, MovieLens 1M) akademik və karyera tövsiyə sisteminə
necə çevrildiyini qeyd edir. Hədəf: universitet AI kursu üçün texniki cəhətdən düzgün, akademik cəhətdən
müdafiə oluna bilən, təkrarlana bilən və nümayiş etdirilə bilən, tam lokal sistem.

## 1. İlkin vəziyyətin analizi

| Komponent | ReelMind | Qərar |
|---|---|---|
| Data | MovieLens 1M (explicit 1–5 reytinq) + ML-32M teqləri | Silindi. Yerinə MOOCCubeX (davranış) + 5 kataloq mənbəyi |
| Adapter qatı | `DatasetAdapter` + `movielens.py` | Saxlanıldı; `MOOCCubeXAdapter` əlavə edildi, MovieLens adapteri silindi |
| Modellər | popularity, user/item KNN, PureSVD, iALS, EASEᴿ, TF-IDF, embedding, BiasedMF, hybrid | Saxlanıldı. Implicit datada explicit modellər (rating predict) avtomatik ötürülür. iALS confidence `1 + α·x`. TF-IDF char n-gram (Çin mətni) |
| Qiymətləndirmə | global temporal split, NDCG/MAP/HR/…, bootstrap CI, cold-start | Saxlanıldı; relevance = qeydiyyat (binar). ILD indi fənn vektorları üzərində |
| Embedding | `all-MiniLM-L6-v2` (yalnız ingilis) | `intfloat/multilingual-e5-small` (Çin + ingilis, query/passage prefiksləri) |
| API | filmlər, reytinqlər, favoritlər, posterlər | Yenidən yazıldı: profil/onboarding, 8 resurs növü, feedback, karyera, skill gap, roadmap, hesabatlar, kataloq idxalı |
| Frontend | film kartları, posterlər | Yenidən yazıldı: onboarding (5 addım), dashboard, explore, resurs detalı (provenance), karyera, roadmap, insights, universitet kataloqu |
| Posterlər (Wikipedia) | `download-posters` | Silindi (domenə aid deyil) |

## 2. Data mənbələri və rolları

| Mənbə | Rol | Lisenziya | Qeyd |
|---|---|---|---|
| MOOCCubeX (THU-KEG) | Əsas davranış datası (tələbə → kurs qeydiyyatı), kurs kataloqu, konsept prerequisite-ləri | Tədqiqat üçün açıq | Təkrarlana bilən alt-nümunə; qeydiyyat "bəyənmə" sayılmır |
| OULAD | Yalnız learning analytics (erkən risk) | CC BY 4.0 | Tövsiyə datası ilə birləşdirilmir |
| MIT OpenCourseWare | Akademik kurs kataloqu | CC BY-NC-SA 4.0 | Tələbənin universitetinin seçmə fənni kimi təqdim olunmur |
| Open Library | Kitablar | CC0 | Praktik alt-dəst (mövzu üzrə ən çox nəşr olunan əsərlər) |
| OpenAlex | Elmi məqalələr | CC0 | Alt sahə üzrə ən çox sitat edilən (bütün dövr + 2019-dan sonra) |
| O*NET 31.0 | Peşələr, bacarıqlar, texnologiyalar, tələblər | CC BY 4.0 | ABŞ əmək bazarı |
| Universitet kataloqu | Rəsmi seçmə fənlər | İnstitusional | Yalnız idxal ediləndən sonra; şablon yalnız başlıqlardır |

## 3. Mərhələlər (icra olunub)

1. **Mənbə qatı** (`recsys/data/sources/`): hər mənbə üçün yükləyici, kanonik sətir quran `build()`, provenance.
2. **Davranış datası**: `user.json` axınla oxunur (yalnız user id, kurs, vaxt; ad/cins/doğum ili oxunmur) → kataloq filtri → ilk qeydiyyat → vaxt pəncərəsi → iterativ k-core → seeded-hash nümunə → yenidən k-core. Hər addımın sayı `eda.json → adapter_info.filtering_steps`-də.
3. **Vahid kataloq** (`catalog.py`): 8 resurs növü, departament taksonomiyası, texnologiya aşkarlama qaydaları, prerequisite qrafı, `dataset_report.json`.
4. **Model təlimi və qiymətləndirmə**: mövcud pipeline implicit datada; nəticələr `model_comparison.json`.
5. **Profil əsaslı tövsiyə** (`academic.py`): semantik + maraq üst-üstə düşməsi + davranış + populyarlıq, feedback, MMR, izahlar.
6. **Karyera, skill gap, roadmap** (O*NET tələbləri + prerequisite qrafı).
7. **OULAD analitikası** (`analytics/oulad.py`): ilk 28 gün, demoqrafiya modeldən kənar, fairness auditi.
8. **Universitet kataloqu idxalı**: şablon, validasiya hesabatı, provenance, "awaiting official data" statusu.
9. **API, frontend, testlər, sənədlər.**

## 4. Prinsiplər

- Heç bir kurs, kitab, reytinq, dataset və ya metrik uydurulmur. UI rəqəmləri yalnız hesabat JSON-larından gəlir.
- Hər resursun provenance-i var (mənbə, orijinal id, URL, lisenziya, data versiyası, idxal vaxtı, transformasiyalar).
- Dataset şəxsiyyətləri (MOOCCubeX, OULAD tələbələri) bir-biri ilə və tətbiq istifadəçiləri ilə birləşdirilmir.
- İstifadəçi profilləri lokaldır; xarici sorğulara şəxsi məlumat göndərilmir.
- Profil → kitab/məqalə/peşə üçün açıq ground truth yoxdur: bu hissənin çəkiləri sənədləşdirilmiş heuristic-dir və belə qeyd olunur.

## 5. Qalan məhdudiyyətlər və gələcək iş

- Rəsmi universitet kataloqu daxil deyil — institusiya idxal etməlidir.
- PDF tapşırığı 4-cü bölmənin 2-ci addımından sonra kəsilib; sonrakı tələblər (bacarıqlar, karyera məqsədləri, üstünlüklər, dashboard, roadmap, qiymətləndirmə) layihənin ümumi məqsədindən çıxarılaraq həyata keçirilib.
- Profil əsaslı sıralamanın onlayn qiymətləndirilməsi (istifadəçi tədqiqatı, A/B) aparılmayıb.
- MOOCCubeX video/tapşırıq logları (20+ GB) istifadə olunmur; daha zəngin implicit siqnal üçün gələcəkdə əlavə edilə bilər.
