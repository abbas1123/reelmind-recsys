"""Preprocessing building blocks: validation, splitting, k-core filtering, source parsers and catalogue import."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from recsys.config import ValidationConfig
from recsys.data.adapters.mooccubex import k_core
from recsys.data.catalog import detect_technologies
from recsys.data.features import category_matrix
from recsys.data.sources import university
from recsys.data.sources.mooccubex import course_key, stable_fraction
from recsys.data.sources.openalex import rebuild_abstract
from recsys.data.sources.taxonomy import DEPARTMENTS, moe_field_departments
from recsys.data.split import check_leakage, global_temporal_split, per_user_temporal_split
from recsys.data.validate import validate_interactions


def test_category_matrix_multi_hot():
    m = category_matrix(pd.Series([["Computer Science", "Mathematics"], [], ["Mathematics"]]),
                        ["Computer Science", "Mathematics"])
    assert m.toarray().tolist() == [[1, 1], [0, 0], [0, 1]]


def test_validation_counts_every_rule():
    cfg = ValidationConfig(rating_min=1, rating_max=5, ts_min="2000-01-01", ts_max="2001-01-01")
    ok_ts = int(pd.Timestamp("2000-06-01", tz="UTC").timestamp())
    df = pd.DataFrame({
        "user_id": pd.array([1, 1, 2, 3, 4, 5, 1, None], dtype="Int64"),
        "item_id": pd.array([10, 10, 10, 99, 10, 10, 11, 10], dtype="Int64"),
        "rating": pd.array([4, 5, 7, 3, 3.5, 2, 1, 3], dtype="Float32"),
        "ts": pd.array([ok_ts, ok_ts + 5, ok_ts, ok_ts, ok_ts, 10, ok_ts, ok_ts], dtype="Int64"),
    })
    clean, report = validate_interactions(df, pd.Series([10, 11]), pd.Series([1, 2, 3, 4, 5]), cfg)
    r = report["rules"]
    assert r["missing_values"] == 1
    assert r["non_integer_rating"] == 1          # 3.5
    assert r["rating_out_of_range"] == 1         # 7
    assert r["timestamp_out_of_range"] == 1      # ts=10
    assert r["unknown_item"] == 1                # 99
    assert r["duplicate_user_item"] == 1         # user 1 / item 10 twice
    assert len(clean) == 2
    assert clean.loc[(clean.user_id == 1) & (clean.item_id == 10), "rating"].item() == 5


def test_validation_accepts_binary_enrolments():
    cfg = ValidationConfig(rating_min=1, rating_max=1, ts_min="2015-01-01", ts_max="2021-01-01")
    ts = int(pd.Timestamp("2018-03-01", tz="UTC").timestamp())
    df = pd.DataFrame({"user_id": pd.array([1, 2], dtype="Int64"), "item_id": pd.array([10, 10], dtype="Int64"),
                       "rating": pd.array([1.0, 1.0], dtype="Float32"), "ts": pd.array([ts, ts], dtype="Int64")})
    clean, report = validate_interactions(df, pd.Series([10]), pd.Series([1, 2]), cfg)
    assert len(clean) == 2
    assert sum(report["rules"].values()) == 0


def test_global_temporal_split_has_no_time_overlap(toy_interactions):
    labels = global_temporal_split(toy_interactions, 0.2, 0.2)
    df = toy_interactions.assign(split=labels)
    assert check_leakage(df, "split", "global_temporal")["temporal_order_ok"]
    assert set(labels) == {"train", "val", "test"}


def test_global_split_keeps_equal_timestamps_together():
    df = pd.DataFrame({"user_id": np.arange(10), "item_id": np.arange(10), "rating": 1.0,
                       "ts": [1, 1, 1, 1, 1, 1, 1, 1, 2, 2]})
    labels = global_temporal_split(df, 0.1, 0.1)
    assert labels[df.ts == 1].nunique() == 1


def test_per_user_split_holds_out_latest(toy_interactions):
    labels = per_user_temporal_split(toy_interactions, 0.34, 0.34)
    df = toy_interactions.assign(split=labels)
    for _, g in df.groupby("user_id"):
        assert g.sort_values("ts")["split"].tolist() == ["train", "val", "test"]
    assert check_leakage(df, "split", "per_user_temporal")["temporal_order_ok"]


def test_leakage_check_detects_future_in_train(toy_interactions):
    df = toy_interactions.assign(split=global_temporal_split(toy_interactions, 0.2, 0.2))
    df.loc[df.index[-1], "split"] = "train"
    with pytest.raises(AssertionError):
        check_leakage(df, "split", "global_temporal")


def test_k_core_is_iterated_until_stable():
    # item 3 has one user; removing it leaves user 3 with one course, which must then be removed too
    df = pd.DataFrame({"user_id": [1, 1, 2, 2, 3, 3], "item_id": [1, 2, 1, 2, 1, 3]})
    out, iters = k_core(df, min_user=2, min_item=2)
    assert set(out["user_id"]) == {1, 2}
    assert set(out["item_id"]) == {1, 2}
    assert iters >= 2
    assert out.groupby("user_id").size().min() >= 2
    assert out.groupby("item_id").size().min() >= 2


def test_stable_fraction_is_deterministic_and_seeded():
    ids = np.array(["U_1", "U_2", "U_3"])
    a, b = stable_fraction(ids, 42), stable_fraction(ids, 42)
    assert np.array_equal(a, b)
    assert ((a >= 0) & (a < 1)).all()
    assert not np.array_equal(a, stable_fraction(ids, 7))


def test_course_key_normalises_both_id_forms():
    assert course_key(584313) == "C_584313"
    assert course_key("C_584313") == "C_584313"


def test_openalex_abstract_is_rebuilt_in_order():
    assert rebuild_abstract({"learning": [1], "Deep": [0], "works": [2]}) == "Deep learning works"
    assert rebuild_abstract(None) == ""


def test_moe_disciplines_map_to_known_departments():
    for field in ["计算机科学与技术", "数学", "经济学", "某某工程", "未知学科"]:
        deps = moe_field_departments(field)
        assert deps and all(d in DEPARTMENTS for d in deps)
    assert moe_field_departments("某某工程") == ["Engineering"]
    assert moe_field_departments("未知学科") == ["Other"]


def test_technology_detection_in_english_and_chinese():
    assert "Python" in detect_technologies("Python数据分析与可视化")
    assert "Oracle Java" in detect_technologies("Java programming")
    assert "Oracle Java" not in detect_technologies("JavaScript basics")
    assert "C++" in detect_technologies("C++程序设计")
    assert detect_technologies("Introduction to poetry") == []
    # Ordinary words that are also product names must not count as the technology.
    for text in ("organizations that excel at strategy", "Jonathan Swift's Gulliver's Travels",
                 "swift technological change", "spark-ignition engines", "to spark new interests",
                 "Prof. Douglas Dockery", "code is at https://github.com/org/repo", "how to react to students",
                 "Young tableaux", "available at https://git.io/abc"):
        assert detect_technologies(text) == [], text
    assert "Apache Spark" in detect_technologies("Machine Learning with Spark and Python")
    assert "Apache Spark" in detect_technologies("Apache Spark: a unified engine")
    assert "Apache Spark" in detect_technologies("data lake、hdinsight、spark 等等")
    assert "Microsoft Excel" in detect_technologies("Excel models for finance")
    assert "GitHub" in detect_technologies("collaborative development using GitHub")


def test_university_template_has_headers_only(tmp_path):
    path = university.write_template(tmp_path / "template.csv")
    lines = path.read_text(encoding="utf-8-sig").strip().splitlines()
    assert lines == [",".join(university.COLUMNS)]


def test_university_status_without_import_is_awaiting(tmp_path):
    assert university.status(tmp_path)["status"] == "awaiting_official_data"
    assert university.build(tmp_path).empty


def test_university_validation_reports_and_rejects(tmp_path):
    # synthetic rows written only to a temporary directory for the validator test
    df = pd.DataFrame({
        "university_id": ["U1", "U1", "U1", ""],
        "course_code": ["X101", "X101", "X102", "X103"],
        "course_title": ["Course A", "Course A dup", "Course B", "Course C"],
        "credits": ["6", "6", "six", "3"],
        "difficulty_level": ["introductory", "introductory", "expert", ""],
    })
    out, report = university.validate(df)
    assert report["accepted_rows"] == 2           # one duplicate and one row without university_id dropped
    assert report["duplicates_dropped"] == 1
    errors = {e["row"]: e["errors"] for e in report["row_errors"]}
    assert any("credits" in e for e in errors[4])
    assert any("difficulty_level" in e for e in errors[4])
    assert errors[5] == ["missing university_id"]
    assert "semester" in report["missing_columns"]


def test_university_import_round_trip(tmp_path):
    src = tmp_path / "catalog.csv"
    pd.DataFrame({"university_id": ["U1"], "course_code": ["X101"], "course_title": ["Course A"],
                  "department": ["Computer Science"], "skill_tags": ["python; data analysis"]}).to_csv(src, index=False)
    raw = tmp_path / "raw"
    report = university.import_file(src, raw)
    assert report["accepted_rows"] == 1
    st = university.status(raw)
    assert st["status"] == "imported" and st["accepted_rows"] == 1
    built = university.build(raw)
    assert len(built) == 1
    row = built.iloc[0]
    assert row["resource_type"] == "university_course"
    assert row["title"] == "Course A"
