#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""全量校验：索引中的 `Lxxxx` 行号 + 标题，是否与源文件逐行一致，且覆盖源文全部章节标题

用于「行号只允许存在于独立 INDEX 文件，且必须由脚本校验」。

校验三件事：
  1. 索引里的 `- `Lxxxx` 标题` 必须指向源文件的标题行，标题一致；
  2. 卷表里的 `| 卷名 | Lxxxx |` 同样一致；
  3. 反向覆盖：源文件中每个 `##`/`###` 标题都必须出现在索引里，防止漏收。
     同名标题允许多次出现，索引可用 `标题（说明）` 消歧。

用法：
    python3 scripts/validate_index.py --index modules/00-index-waike-shuyao.md --src modules/02-waike-shuyao.md
    python3 scripts/validate_index.py --index ... --src ... --quiet

退出码：0 = 全部一致；1 = 存在不匹配（可接 CI）
"""
import argparse
import re
import sys


def main() -> int:
    ap = argparse.ArgumentParser(description="校验索引行号与源文件一致性")
    ap.add_argument("--index", required=True, help="索引 Markdown 路径")
    ap.add_argument("--src", required=True, help="源文件路径")
    ap.add_argument("--quiet", action="store_true", help="仅输出汇总与不匹配项")
    ap.add_argument("--max-print", type=int, default=40, help="每类最多打印条数（默认 40）")
    args = ap.parse_args()

    with open(args.src, encoding="utf-8") as f:
        src_lines = f.readlines()
    with open(args.index, encoding="utf-8") as f:
        idx = f.read()

    # 1) 篇目条目：- `L1234` 标题（可带（说明）消歧）
    def plain_title(t: str) -> str:
        return re.sub(r"（[^）]*）$", "", t.strip())

    pat = re.compile(r"- `L(\d+)` (.+)")
    mismatch, checked = [], 0
    indexed_lines = set()
    for m in pat.finditer(idx):
        ln, title = int(m.group(1)), m.group(2).strip()
        indexed_lines.add(ln)
        checked += 1
        if ln < 1 or ln > len(src_lines):
            mismatch.append((ln, title, "<行号越界>"))
            continue
        actual = src_lines[ln - 1].strip()
        if not actual.startswith("#"):
            mismatch.append((ln, title, f"非标题行: {actual[:30]}"))
            continue
        actual_title = actual.lstrip("#").strip()
        if actual_title != plain_title(title):
            mismatch.append((ln, title, f"标题不一致: {actual_title[:30]}"))

    print(f"篇目条目总数: {checked}")
    print(f"不匹配: {len(mismatch)}")
    for ln, t, reason in mismatch[:args.max_print]:
        print(f"  L{ln} [{t}] -> {reason}")

    # 2) 卷表行号：| 卷名 | L1234 |
    vol_pat = re.compile(r"\| ([^|]+) \| L(\d+) \|")
    vol_mismatch = []
    for m in vol_pat.finditer(idx):
        vname, ln = m.group(1).strip(), int(m.group(2))
        if "主要篇目" in vname or "行号" in vname or "卷" not in vname:
            continue
        indexed_lines.add(ln)
        if ln < 1 or ln > len(src_lines):
            vol_mismatch.append((ln, vname, "<越界>"))
            continue
        actual = src_lines[ln - 1].strip()
        if not actual.startswith("#"):
            vol_mismatch.append((ln, vname, f"非标题行: {actual[:30]}"))
            continue
        actual_title = actual.lstrip("#").strip()
        if actual_title != vname:
            vol_mismatch.append((ln, vname, f"不一致: {actual_title[:40]}"))

    print(f"卷条目不匹配: {len(vol_mismatch)}")
    for ln, t, reason in vol_mismatch[:args.max_print]:
        print(f"  L{ln} [{t}] -> {reason}")

    # 1b) 反向覆盖：源文每个 ##/### 标题都必须有索引条目（篇目或卷表）
    uncovered = [(i, l.lstrip("#").strip()) for i, l in enumerate(src_lines, 1)
                 if re.match(r"^#{2,3} ", l) and i not in indexed_lines]
    print(f"未收录章节: {len(uncovered)}")
    for ln, t in uncovered[:args.max_print]:
        print(f"  L{ln} [{t[:40]}] -> 源文有标题，索引未收")

    return 1 if (mismatch or vol_mismatch or uncovered) else 0


if __name__ == "__main__":
    sys.exit(main())
