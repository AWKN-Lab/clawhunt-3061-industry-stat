"""S2-CRM 接口桩：产业方向字典从 CRM 同步，本样品先用桩。

对接点（生产替换本桩为真实 S2-CRM 调用）：
  - fetch_industry_dictionary() -> {industry_code: industry_name}
    真实来源：S2-CRM 产业方向字典接口；同步失败时保留上一版字典并
    置 needs_review，绝不因字典缺失而把企业明细写入统计表。
  - fetch_member_counts(snapshot_date) -> {industry_code: count}
    真实来源：CRM 聚合计数接口（只返回计数，不返回企业明细）；
    本桩返回虚构测试数据。
"""

from __future__ import annotations

from src.industry_stat import INDUSTRY_NAMES

# 虚构测试数据：只有方向与家数，无任何真实企业信息。
FIXTURE_COUNTS = {
    "ai": 42,
    "hardware": 18,
    "biotech": 3,
    "new_energy": 9,
    "enterprise_service": 12,
    "consumer": 4,
    "culture_creative": 2,
    "other": 6,
}


def fetch_industry_dictionary() -> dict[str, str]:
    """桩：返回产业方向字典（生产时替换为 S2-CRM 真实调用）。"""
    return dict(INDUSTRY_NAMES)


def fetch_member_counts(snapshot_date: str) -> dict[str, int]:
    """桩：返回某快照日的方向计数字典（生产时替换为 CRM 聚合接口）。"""
    return dict(FIXTURE_COUNTS)
