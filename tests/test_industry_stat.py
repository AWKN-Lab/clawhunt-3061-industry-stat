"""S4-SITE-020 测试：小样本合并 / 表结构禁入字段 / 万分比恰好 10000。"""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.industry_stat import (
    COLUMNS,
    FORBIDDEN_COLUMNS,
    MIN_MERGE_THRESHOLD,
    SnapshotStore,
    allocate_share_bp,
    build_snapshot,
    merge_small_samples,
    validate_columns,
    visible_rows,
)
from src.model import TABLE_DDL, check_schema
from src.stubs import fetch_industry_dictionary, fetch_member_counts
import importlib.util as _ilu
_spec = _ilu.spec_from_file_location(
    "mig0001",
    Path(__file__).resolve().parent.parent
    / "migrations" / "versions" / "0001_create_site_industry_stat.py",
)
mig = _ilu.module_from_spec(_spec)
_spec.loader.exec_module(mig)

FULL = {
    "ai": 42, "hardware": 18, "biotech": 3, "new_energy": 9,
    "enterprise_service": 12, "consumer": 4, "culture_creative": 2,
    "other": 6,
}


def row_of(rows, code):
    return next(r for r in rows if r["industry_code"] == code)


# ---- AC1：小样本合并（3 家的方向并入 other，is_merged=true）----

def test_three_company_direction_merged_into_other():
    rows = merge_small_samples({"ai": 20, "biotech": 3, "other": 6})
    assert "biotech" not in {r["industry_code"] for r in rows}
    other = row_of(rows, "other")
    assert other["member_company_count"] == 9  # 6 + 3
    assert other["is_merged"] is True
    assert other["needs_review"] is True


def test_multiple_small_directions_sum_into_other():
    rows = merge_small_samples(FULL)
    assert {r["industry_code"] for r in rows} == {
        "ai", "hardware", "new_energy", "enterprise_service", "other"}
    other = row_of(rows, "other")
    assert other["member_company_count"] == 6 + 3 + 4 + 2  # 15
    assert other["is_merged"] is True


def test_threshold_boundary_five_stays_four_merges():
    assert MIN_MERGE_THRESHOLD == 5
    rows = merge_small_samples({"ai": 5, "biotech": 4, "other": 0})
    assert row_of(rows, "ai")["member_company_count"] == 5
    assert "biotech" not in {r["industry_code"] for r in rows}
    assert row_of(rows, "other")["member_company_count"] == 4


def test_no_merge_when_all_directions_large():
    counts = {c: 10 for c in
              ("ai", "hardware", "biotech", "new_energy",
               "enterprise_service", "consumer", "culture_creative")}
    counts["other"] = 8
    rows = merge_small_samples(counts)
    other = row_of(rows, "other")
    assert other["is_merged"] is False
    assert other["needs_review"] is False
    assert other["member_company_count"] == 8


def test_merged_rows_keep_counts_unchanged():
    rows = merge_small_samples(FULL)
    assert row_of(rows, "ai")["member_company_count"] == 42
    assert row_of(rows, "ai")["is_merged"] is False


def test_zero_count_direction_merges_without_changing_other():
    rows = merge_small_samples({"ai": 10, "biotech": 0, "other": 5})
    assert row_of(rows, "other")["member_company_count"] == 5
    assert row_of(rows, "other")["is_merged"] is True


def test_unknown_industry_code_rejected():
    with pytest.raises(ValueError, match="unknown industry_code"):
        merge_small_samples({"ai": 10, "unknown_code": 3})


def test_negative_count_rejected():
    with pytest.raises(ValueError):
        merge_small_samples({"ai": -1})


# ---- AC2：表结构中不存在企业名称、企业 ID、联系人字段 ----

def test_no_forbidden_columns_in_column_list():
    assert validate_columns(COLUMNS) == []
    for bad in ("company_name", "enterprise_name", "company_id",
                "enterprise_id", "contact_name", "contact_person"):
        assert bad not in COLUMNS


def test_forbidden_set_covers_name_id_contact():
    assert {"company_name", "company_id", "contact_name"} <= FORBIDDEN_COLUMNS


def test_no_forbidden_columns_in_ddl():
    assert check_schema() == []
    ddl = TABLE_DDL.lower()
    for bad in ("company_name", "enterprise_name", "company_id",
                "enterprise_id", "contact_name", "contact_person"):
        assert bad not in ddl


def test_migration_ddl_matches_model_columns():
    assert mig.UPGRADE_SQL == TABLE_DDL
    for col in COLUMNS:
        assert col in mig.UPGRADE_SQL


def test_columns_include_required_business_fields():
    for col in ("snapshot_date", "industry_code", "industry_name",
                "member_company_count", "share_bp", "is_merged",
                "needs_review", "published", "id", "org_id", "site_id",
                "created_at", "created_by", "updated_at", "deleted_at"):
        assert col in COLUMNS


def test_merged_rows_carry_no_company_identity():
    rows = merge_small_samples(FULL)
    for r in rows:
        assert set(r) == {"industry_code", "industry_name",
                          "member_company_count", "is_merged",
                          "needs_review", "share_bp"} or set(r) == {
                          "industry_code", "industry_name",
                          "member_company_count", "is_merged",
                          "needs_review"}
        assert not any("company_name" in k or "contact" in k for k in r)


# ---- AC3：同一快照内 share_bp 之和恰好为 10000（含尾差分配）----

def test_share_bp_sums_exactly_10000_fixture():
    snap = build_snapshot("2026-11-27", FULL)
    assert sum(r["share_bp"] for r in snap["rows"]) == 10000


def test_share_bp_sums_exactly_10000_three_way_split():
    rows = allocate_share_bp([
        {"industry_code": "ai", "member_company_count": 1},
        {"industry_code": "hardware", "member_company_count": 1},
        {"industry_code": "other", "member_company_count": 1},
    ])
    assert sum(r["share_bp"] for r in rows) == 10000
    assert sorted(r["share_bp"] for r in rows) == [3333, 3333, 3334]


def test_share_bp_sums_exactly_10000_seven_way_split():
    rows = allocate_share_bp([
        {"industry_code": c, "member_company_count": n}
        for c, n in [("ai", 7), ("hardware", 5), ("biotech", 3),
                     ("new_energy", 2), ("enterprise_service", 1),
                     ("consumer", 1), ("other", 1)]
    ])
    assert sum(r["share_bp"] for r in rows) == 10000


def test_share_bp_single_direction_is_10000():
    rows = allocate_share_bp([{"industry_code": "other",
                               "member_company_count": 9}])
    assert rows[0]["share_bp"] == 10000


def test_share_bp_proportional_order_preserved():
    rows = allocate_share_bp([
        {"industry_code": "ai", "member_company_count": 60},
        {"industry_code": "hardware", "member_company_count": 30},
        {"industry_code": "other", "member_company_count": 10},
    ])
    by_code = {r["industry_code"]: r["share_bp"] for r in rows}
    assert by_code == {"ai": 6000, "hardware": 3000, "other": 1000}


def test_share_bp_zero_total_is_all_zero():
    rows = allocate_share_bp([
        {"industry_code": "ai", "member_company_count": 0},
        {"industry_code": "other", "member_company_count": 0},
    ])
    assert all(r["share_bp"] == 0 for r in rows)


def test_remainder_goes_to_largest_fraction():
    # 1/6, 1/6, 4/6 -> floors 1666,1666,6666, remainder 2；三行小数部分
    # 并列（均为 2/3），先补企业数最多的 other，再补 ai
    rows = allocate_share_bp([
        {"industry_code": "ai", "member_company_count": 1},
        {"industry_code": "hardware", "member_company_count": 1},
        {"industry_code": "other", "member_company_count": 4},
    ])
    assert sum(r["share_bp"] for r in rows) == 10000
    by_code = {r["industry_code"]: r["share_bp"] for r in rows}
    assert by_code["ai"] == 1667 and by_code["hardware"] == 1666
    assert by_code["other"] == 6667


# ---- 快照与发布规则 ----

def test_one_snapshot_per_date_only():
    store = SnapshotStore()
    store.save(build_snapshot("2026-11-27", FULL))
    with pytest.raises(ValueError, match="already exists"):
        store.save(build_snapshot("2026-11-27", FULL))
    assert store.get("2026-11-27") is not None
    assert store.get("2026-11-28") is None


def test_unpublished_snapshot_not_visible():
    snap = build_snapshot("2026-11-27", FULL, published=False)
    assert visible_rows(snap) == []


def test_published_snapshot_visible():
    snap = build_snapshot("2026-11-27", FULL, published=True)
    assert len(visible_rows(snap)) == 5
    assert sum(r["share_bp"] for r in visible_rows(snap)) == 10000


def test_crm_stub_returns_dictionary_and_counts_only():
    assert fetch_industry_dictionary()["ai"] == "人工智能"
    counts = fetch_member_counts("2026-11-27")
    assert counts["biotech"] == 3
    assert all(isinstance(v, int) for v in counts.values())
