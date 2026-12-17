#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""一键全量校验（CI 与本地自检统一入口）

依次运行：
  1. health_check.py            版本/死链/孤儿/重复/编码/行号/脚本适用性
  2. check_quotes.py            全部「」引文对照四书语料
  3. stats.py --check           文档统计数字与实测一致
  4. validate_index.py × 4      四书索引：行号/标题一致 + 章节全覆蓋
  5. validate_keyword_refs.py   SKILL 关键词索引均能命中
  6. build_data.py --check      data/*.json 与 cases/modules 一致
  7. study.py --check           reports/*.md 与 data 一致
  8. benchmark.py check         benchmark/questions.json 与源一致
  9. build_site.py --check      site/index.html 与源一致
 10. audit_truncation.py        引文截断提示（只读，不阻塞）

用法：python3 scripts/verify_all.py
退出码：0 = 全部通过；1 = 有失败项
"""
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PY = sys.executable

STEPS = [
    ("健康检查", ["scripts/health_check.py"]),
    ("引文核验", ["scripts/check_quotes.py", "--quiet"]),
    ("统计一致", ["scripts/stats.py", "--check"]),
    ("索引:内科", ["scripts/validate_index.py", "--index", "modules/00-index-neike-zhaiyao.md", "--src", "modules/01-neike-zhaiyao.md"]),
    ("索引:外科", ["scripts/validate_index.py", "--index", "modules/00-index-waike-shuyao.md", "--src", "modules/02-waike-shuyao.md"]),
    ("索引:女科", ["scripts/validate_index.py", "--index", "modules/00-index-nvke-cuoyao.md", "--src", "modules/03-nvke-cuoyao.md"]),
    ("索引:伤科", ["scripts/validate_index.py", "--index", "modules/00-index-zhengtileiyao.md", "--src", "modules/04-zhengtileiyao.md"]),
    ("关键词索引", ["scripts/validate_keyword_refs.py", "--quiet"]),
    ("数据层", ["scripts/build_data.py", "--check"]),
    ("研究报告", ["scripts/study.py", "--check"]),
    ("评测基准", ["scripts/benchmark.py", "check"]),
    ("检索站", ["scripts/build_site.py", "--check"]),
]


def run(name, args, show_tail=True):
    r = subprocess.run([PY] + args, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
    ok = r.returncode == 0
    print(f"{'✅' if ok else '❌'} {name}")
    if not ok or not show_tail:
        out = (r.stdout + r.stderr).strip()
        if out:
            for line in out.split("\n")[-12:]:
                print("   ", line)
    return ok


def main() -> int:
    ok_all = True
    for name, args in STEPS:
        ok_all = run(name, args) and ok_all
    # 截断审计只读提示，不影响退出码
    r = subprocess.run([PY, "scripts/audit_truncation.py"], cwd=ROOT,
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    first = (r.stdout or "").strip().split("\n")[0] if r.stdout else ""
    print(f"ℹ️ 截断审计（只读提示）: {first}")
    print("\n" + ("全部通过 ✅" if ok_all else "存在失败项 ❌"))
    return 0 if ok_all else 1


if __name__ == "__main__":
    sys.exit(main())
