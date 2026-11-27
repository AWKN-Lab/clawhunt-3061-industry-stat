"""S4-SITE-020 产业方向统计聚合表：按赛道计数与小样本合并规则。

只用聚合数据：输入是「方向 -> 会员企业数」的计数字典，函数内部
不接收、不存储任何单个企业的信息（无企业名称、企业 ID、联系人）。

三条核心规则（对应平台验收标准）：
  AC1 某方向会员企业数少于 5 家时并入 other，other 行 is_merged=true。
  AC2 表结构中不存在企业名称、企业 ID、联系人字段（COLUMNS 断言）。
  AC3 同一快照内 share_bp 之和恰好为 10000（万分比整数），用最大余数法
      分配尾差，不用简单的四舍五入（四舍五入之和可能偏离 10000）。
"""

from __future__ import annotations

# 产业方向字典（字典值从 CRM 同步；本样品用固定字典 + 接口桩说明）。
INDUSTRY_CODES = [
    "ai",
    "hardware",
    "biotech",
    "new_energy",
    "enterprise_service",
    "consumer",
    "culture_creative",
    "other",
]

INDUSTRY_NAMES = {
    "ai": "人工智能",
    "hardware": "智能硬件",
    "biotech": "生物医药",
    "new_energy": "新能源",
    "enterprise_service": "企业服务",
    "consumer": "消费",
    "culture_creative": "文化创意",
    "other": "其他",
}

# 少于该家数并入 other（不含等于：恰好 5 家保留原方向）。
MIN_MERGE_THRESHOLD = 5

# 表结构列名（site_industry_stat）。统一业务字段 + 本单字段。
# 注意：此处故意没有任何企业名称 / 企业 ID / 联系人类字段。
COLUMNS = [
    "id",
    "org_id",
    "site_id",
    "snapshot_date",
    "industry_code",
    "industry_name",
    "member_company_count",
    "share_bp",
    "is_merged",
    "needs_review",
    "published",
    "created_at",
    "created_by",
    "updated_at",
    "deleted_at",
]

# 验收标准 2 的禁入字段（名称、ID、联系人三类，含常见同义写法）。
FORBIDDEN_COLUMNS = {
    "company_name",
    "enterprise_name",
    "company_id",
    "enterprise_id",
    "member_company_name",
    "member_company_id",
    "contact_name",
    "contact_person",
    "contact_phone",
    "contact_email",
    "contact",
}


def validate_columns(columns: list[str]) -> list[str]:
    """返回 columns 中命中的禁入字段；空列表表示通过 AC2。"""
    return [c for c in columns if c in FORBIDDEN_COLUMNS]


def merge_small_samples(counts: dict[str, int]) -> list[dict]:
    """小样本合并：count < 5 的方向并入 other。

    返回每方向一行：industry_code / industry_name /
    member_company_count / is_merged / needs_review。
    other 行的 is_merged=true 当且仅当至少一个非 other 方向被并入；
    needs_review 与 is_merged 同值（合并行须人工复核）。
    """
    for code in counts:
        if code not in INDUSTRY_CODES:
            raise ValueError(f"unknown industry_code: {code}")
    for code, n in counts.items():
        if not isinstance(n, int) or n < 0:
            raise ValueError(f"count must be a non-negative int: {code}={n!r}")

    merged_into_other = 0
    merged_any = False
    rows: list[dict] = []
    for code in INDUSTRY_CODES:
        if code == "other":
            continue
        n = counts.get(code, 0)
        if n < MIN_MERGE_THRESHOLD:
            merged_into_other += n
            merged_any = True
        else:
            rows.append({
                "industry_code": code,
                "industry_name": INDUSTRY_NAMES[code],
                "member_company_count": n,
                "is_merged": False,
                "needs_review": False,
            })
    other_count = counts.get("other", 0) + merged_into_other
    rows.append({
        "industry_code": "other",
        "industry_name": INDUSTRY_NAMES["other"],
        "member_company_count": other_count,
        "is_merged": merged_any,
        "needs_review": merged_any,
    })
    return rows


def allocate_share_bp(rows: list[dict]) -> list[dict]:
    """万分比分配：share_bp 之和恰好为 10000（最大余数法分尾差）。

    先按 count * 10000 / total 向下取整，剩余的尾差（0 到行数-1 之间）
    按小数部分从大到小逐一补 1；小数部分并列时先补企业数多的行，
    再按字典顺序。total 为 0 时全行 share_bp=0（无企业可分）。
    返回新列表，不改动输入行。
    """
    total = sum(r["member_company_count"] for r in rows)
    out = [dict(r) for r in rows]
    if total == 0:
        for r in out:
            r["share_bp"] = 0
        return out
    floors: list[int] = []
    fracs: list[float] = []
    for r in out:
        raw = r["member_company_count"] * 10000 / total
        floors.append(int(raw))
        fracs.append(raw - int(raw))
    remainder = 10000 - sum(floors)
    order = sorted(
        range(len(out)),
        key=lambda i: (-fracs[i], -out[i]["member_company_count"], out[i]["industry_code"]),
    )
    for i in order[:remainder]:
        floors[i] += 1
    for r, bp in zip(out, floors):
        r["share_bp"] = bp
    return out


def build_snapshot(snapshot_date: str, counts: dict[str, int],
                   published: bool = False) -> dict:
    """生成一份快照：合并小样本 + 分配万分比。published=false 时官网不可见。"""
    rows = allocate_share_bp(merge_small_samples(counts))
    return {
        "snapshot_date": snapshot_date,
        "published": published,
        "rows": rows,
    }


def visible_rows(snapshot: dict) -> list[dict]:
    """官网可见行：只有 published=true 的快照才返回行，否则返回空列表。"""
    if not snapshot.get("published"):
        return []
    return list(snapshot["rows"])


class SnapshotStore:
    """每个 snapshot_date 只保留一份快照；重复建快照抛错。"""

    def __init__(self) -> None:
        self._snapshots: dict[str, dict] = {}

    def save(self, snapshot: dict) -> None:
        date = snapshot["snapshot_date"]
        if date in self._snapshots:
            raise ValueError(f"snapshot already exists for {date}")
        self._snapshots[date] = snapshot

    def get(self, snapshot_date: str) -> dict | None:
        return self._snapshots.get(snapshot_date)
