"""Alembic migration: create site_industry_stat (S4-SITE-020).

revision = "0001_site_industry_stat"
down_revision = None
"""

revision = "0001_site_industry_stat"
down_revision = None
branch_labels = None
depends_on = None

from src.model import TABLE_DDL  # noqa: E402

UPGRADE_SQL = TABLE_DDL

DOWNGRADE_SQL = "DROP TABLE IF EXISTS site_industry_stat;"


def upgrade() -> None:
    """建表 site_industry_stat（含 snapshot_date + industry_code 唯一约束）。"""
    op.execute(UPGRADE_SQL)  # noqa: F821  # op 由 Alembic 环境注入


def downgrade() -> None:
    """删表 site_industry_stat。"""
    op.execute(DOWNGRADE_SQL)  # noqa: F821  # op 由 Alembic 环境注入
