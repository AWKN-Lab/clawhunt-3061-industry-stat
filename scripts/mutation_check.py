#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""变异自证：证明测试真能抓住回归，不是恒绿。

A 相：原样跑 pytest 全过。
B 相：依次注入 3 个变异（每次只改一处，跑完立即恢复并核对 SHA256）：
  M1 小样本合并阈值 5 改 0（合并被关掉），预期
     test_three_company_direction_merged_into_other 失败；
  M2 尾差分配改成直接取整（不再补余数），预期
     test_share_bp_sums_exactly_10000_three_way_split 失败；
  M3 COLUMNS 混入 company_name，预期
     test_no_forbidden_columns_in_column_list 失败。
任一相不符合预期即 exit 1；全部符合打印 MUTATION CHECK: PASS。
用法：python3 scripts/mutation_check.py [pytest解释器]
"""

from __future__ import annotations

import hashlib
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TARGET = ROOT / "src" / "industry_stat.py"

MUTANTS = [
    (
        "M1-disable-small-sample-merge",
        "MIN_MERGE_THRESHOLD = 5",
        "MIN_MERGE_THRESHOLD = 0  # MUTATED: merge disabled",
        ["tests/test_industry_stat.py::test_three_company_direction_merged_into_other"],
    ),
    (
        "M2-drop-remainder-allocation",
        "    for i in order[:remainder]:\n        floors[i] += 1",
        "    pass  # MUTATED: remainder never allocated",
        ["tests/test_industry_stat.py::test_share_bp_sums_exactly_10000_three_way_split"],
    ),
    (
        "M3-leak-company-name-column",
        '    "industry_code",',
        '    "industry_code",\n    "company_name",  # MUTATED: forbidden column leaked',
        ["tests/test_industry_stat.py::test_no_forbidden_columns_in_column_list"],
    ),
]


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(py: str, args: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(
        [py, "-m", "pytest", "-q", *args],
        cwd=ROOT, capture_output=True, text=True, timeout=600,
    )


def main() -> int:
    py = sys.argv[1] if len(sys.argv) > 1 else sys.executable
    original = TARGET.read_text(encoding="utf-8")
    sha_before = sha(TARGET)

    a = run(py, ["tests/"])
    last = a.stdout.strip().splitlines()[-1] if a.stdout.strip() else ""
    print("A-phase:", last)
    if a.returncode != 0:
        print("MUTATION CHECK: FAIL (A phase did not pass)")
        print(a.stdout[-2000:], a.stderr[-2000:])
        return 1

    caught = 0
    for name, anchor, mutated, tests in MUTANTS:
        assert anchor in original, f"mutation anchor not found: {name}"
        TARGET.write_text(original.replace(anchor, mutated, 1),
                          encoding="utf-8")
        try:
            b = run(py, tests)
        finally:
            TARGET.write_text(original, encoding="utf-8")
        ok = b.returncode != 0 and sha(TARGET) == sha_before
        print(f"{name}: returncode={b.returncode} restored_sha_ok={sha(TARGET) == sha_before}")
        if not ok:
            print(f"MUTATION CHECK: FAIL ({name} not caught or file not restored)")
            print(b.stdout[-2000:], b.stderr[-2000:])
            return 1
        caught += 1

    c = run(py, ["tests/"])
    last = c.stdout.strip().splitlines()[-1] if c.stdout.strip() else ""
    print("C-phase:", last)
    if c.returncode != 0 or sha(TARGET) != sha_before:
        print("MUTATION CHECK: FAIL (C phase did not pass or file changed)")
        return 1

    print(f"MUTATION CHECK: PASS (mutants caught {caught}/3)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
