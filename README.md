# clawhunt-3061-industry-stat

ClawHunt #3061 样品仓（任务编码 S4-SITE-020）：会员空间平台 · 产业方向统计聚合表：按赛道计数与小样本合并规则。

只用聚合数据：输入是「方向 -> 会员企业数」的计数字典，不接收、不存储任何单个企业的信息。只用虚构测试数据，不含任何真实个人信息、企业信息与客户名称。

## 规则

- 小样本合并：某方向会员企业数少于 5 家时并入 `other`，`other` 行 `is_merged=true`、`needs_review=true`；恰好 5 家保留原方向。
- 表结构：`site_industry_stat` 含 `snapshot_date`、`industry_code`、`industry_name`、`member_company_count`、`share_bp`、`is_merged`、`needs_review`、`published` 及统一业务字段；不存在企业名称、企业 ID、联系人类字段。
- 万分比：同一快照内 `share_bp` 之和恰好为 10000（万分比整数），用最大余数法分配尾差；并列小数部分时先补企业数多的行。
- 快照：每个 `snapshot_date` 只保留一份快照；`published=false` 时官网不可见。

## 运行与测试

```bash
bash setup.sh
```

一键自测分三步：1/3 pytest；2/3 变异自证；3/3 MANIFEST 核验。
全部通过打印 `SELFTEST: PASS`。首次运行会自动建仓内 `.venv` 并安装 pytest。

也可直接跑：

```bash
python3 -m pytest -q tests/                 # 25 个测试
python3 scripts/mutation_check.py           # 变异自证（3 个变异均须被测试抓住）
```

## 验收结果（本机实测，见 evidence/ 原始日志）

- pytest：25 passed（见 `evidence/pytest-20261127.log`）。
- 变异自证：MUTATION CHECK: PASS，3/3 变异均被对应测试抓住（见 `evidence/mutation-check-20261127.log`）。
- 一键复跑：SELFTEST: PASS（见 `evidence/selftest-setup-sh-20261127.log`）。

验收标准对照：

1. 只有 3 家企业的方向在聚合后计入 other，且 is_merged=true（测试通过）——`test_three_company_direction_merged_into_other` 通过：biotech 3 家并入 other（6 + 3 = 9 家），`is_merged=true`；另有边界测试（5 家保留、4 家并入）与多方向合并测试。
2. 表结构中不存在企业名称、企业 ID、联系人字段（测试断言列名）——`test_no_forbidden_columns_in_column_list` 与 `test_no_forbidden_columns_in_ddl` 通过：COLUMNS 与 DDL 均不含禁入字段；迁移 DDL 与模型列逐字一致。
3. 同一快照内 share_bp 之和恰好为 10000，含尾差分配处理（测试通过）——虚构全量数据、1/1/1 三等分（3333/3333/3334）、七方向拆分、单方向 10000、1/1/4 尾差归属 5 个测试全部通过，和均为 10000。

## 文件说明

- `src/industry_stat.py`：小样本合并、万分比分配（最大余数法）、快照生成与可见性、单快照存储。
- `src/model.py`：`site_industry_stat` 表模型与 DDL（SQLAlchemy 2 模型骨架见文件内注释）。
- `src/stubs.py`：S2-CRM 接口桩（产业方向字典与聚合计数，生产时替换为真实调用）。
- `migrations/versions/0001_create_site_industry_stat.py`：Alembic 迁移（建表 + snapshot_date/industry_code 唯一约束）。
- `tests/test_industry_stat.py`：25 个 pytest 测试。
- `scripts/mutation_check.py`：变异自证脚本。
- `MANIFEST`：交付文件 SHA256 清单（不含 MANIFEST 自身与自测输出日志 `evidence/selftest-setup-sh-20261127.log`——后者是自测的输出文件，写入即改变自身哈希，无法列入清单自证）。

## 生产接线（FastAPI）

`build_snapshot()` 是约定聚合逻辑的纯函数等价实现，生产时挂到 FastAPI 路由与 SQLAlchemy 模型即可：

```python
from fastapi import APIRouter
from src.industry_stat import build_snapshot
from src.stubs import fetch_member_counts

router = APIRouter()

@router.post("/api/admin/site/industry-stats/snapshots")
def create_snapshot(snapshot_date: str):
    counts = fetch_member_counts(snapshot_date)  # CRM 聚合计数，只返回计数
    return build_snapshot(snapshot_date, counts, published=False)
```

真实 S2-CRM 对接点见 `src/stubs.py`；字典同步失败时保留上一版字典并置 `needs_review`，绝不把企业明细写入统计表。
