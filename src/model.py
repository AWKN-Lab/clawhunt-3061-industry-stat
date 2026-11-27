"""site_industry_stat 表模型与 DDL（S4-SITE-020）。

生产接线：SQLAlchemy 2 模型（见下方注释的类定义骨架）与本文件
TABLE_DDL 的列完全一致；测试断言 DDL 列名与 COLUMNS 一致，且不含
任何禁入字段。金额不涉及本单；share_bp 为万分比整数。
"""

from __future__ import annotations

from src.industry_stat import COLUMNS, FORBIDDEN_COLUMNS, validate_columns

TABLE_NAME = "site_industry_stat"

# SQLAlchemy 2 模型骨架（生产时直接用；本样品不依赖 SQLAlchemy，
# 只用它做列定义真相源，测试逐字核对 DDL）：
#   class SiteIndustryStat(Base):
#       __tablename__ = "site_industry_stat"
#       id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
#       org_id = Column(UUID(as_uuid=True), nullable=False)
#       site_id = Column(UUID(as_uuid=True), nullable=False)
#       snapshot_date = Column(Date, nullable=False)
#       industry_code = Column(String(64), nullable=False)
#       industry_name = Column(String(128), nullable=False)
#       member_company_count = Column(Integer, nullable=False, default=0)
#       share_bp = Column(Integer, nullable=False, default=0)
#       is_merged = Column(Boolean, nullable=False, default=False)
#       needs_review = Column(Boolean, nullable=False, default=False)
#       published = Column(Boolean, nullable=False, default=False)
#       created_at / created_by / updated_at / deleted_at：统一业务字段

COLUMN_TYPES = {
    "id": "UUID PRIMARY KEY",
    "org_id": "UUID NOT NULL",
    "site_id": "UUID NOT NULL",
    "snapshot_date": "DATE NOT NULL",
    "industry_code": "VARCHAR(64) NOT NULL",
    "industry_name": "VARCHAR(128) NOT NULL",
    "member_company_count": "INTEGER NOT NULL DEFAULT 0",
    "share_bp": "INTEGER NOT NULL DEFAULT 0",
    "is_merged": "BOOLEAN NOT NULL DEFAULT FALSE",
    "needs_review": "BOOLEAN NOT NULL DEFAULT FALSE",
    "published": "BOOLEAN NOT NULL DEFAULT FALSE",
    "created_at": "TIMESTAMPTZ NOT NULL DEFAULT now()",
    "created_by": "UUID",
    "updated_at": "TIMESTAMPTZ NOT NULL DEFAULT now()",
    "deleted_at": "TIMESTAMPTZ",
}

TABLE_DDL = (
    "CREATE TABLE IF NOT EXISTS site_industry_stat (\n"
    + ",\n".join(f"    {col} {COLUMN_TYPES.get(col, 'TEXT')}" for col in COLUMNS)
    + ",\n    UNIQUE (snapshot_date, industry_code)\n"
    + ");\n"
    + "CREATE UNIQUE INDEX IF NOT EXISTS uq_site_industry_stat_snapshot "
    + "ON site_industry_stat (snapshot_date, industry_code) "
    + "WHERE deleted_at IS NULL;\n"
)


def check_schema() -> list[str]:
    """返回 DDL/列定义中命中的禁入字段；空列表表示通过 AC2。"""
    bad = validate_columns(COLUMNS)
    ddl_lower = TABLE_DDL.lower()
    for forbidden in sorted(FORBIDDEN_COLUMNS):
        if forbidden in ddl_lower:
            bad.append(forbidden)
    return sorted(set(bad))
