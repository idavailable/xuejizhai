#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""学术研究工具：把 data/ 与四书原文变成可核查的研究表格与溯源查询

子命令：
  --trace  TEXT      引文溯源：在四书原文中定位一句，输出 文件:行号 + 上下文
  --report NAME      生成单份报告（formulas / patterns / outcomes / variants）
  --all              生成全部报告到 reports/
  --check            校验 reports/ 与源一致（CI 用）

报告口径：
  formulas.md   方剂：语料出现次数 + 医案方栏行数 + 代表案（引 data/formulas.json）
  patterns.md   证—方映射：复见证型（≥2 条）与所用方（引 data/patterns.json）
  outcomes.md   转归：按书统计「殁／辞不治／不信」等关键词行数；**不得当有效率**
  variants.md   校勘：电子本残迹（`、、` 缺字槽、`HT` 讹字）逐处列出

用法：
    python3 scripts/study.py --trace "补中益气"
    python3 scripts/study.py --report formulas
    python3 scripts/study.py --all
    python3 scripts/study.py --check
"""
import argparse
import glob
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
REPORTS = os.path.join(ROOT, "reports")


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def load(name):
    return json.loads(read(os.path.join(DATA, name)))


def write_report(name, text):
    os.makedirs(REPORTS, exist_ok=True)
    with open(os.path.join(REPORTS, name), "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


# ---------------------------------------------------------------- trace 溯源
def trace(text, ctx=24, limit=8):
    """在 modules/01~04 中查找 text；输出 文件:行号 + 上下文。"""
    needle = text.strip()
    files = sorted(glob.glob(os.path.join(ROOT, "modules", "0[1-4]-*.md")))
    hits = []
    for path in files:
        rel = os.path.relpath(path, ROOT).replace("\\", "/")
        for ln, line in enumerate(read(path).split("\n"), 1):
            pos = line.find(needle)
            while pos != -1:
                left = line[max(0, pos - ctx):pos]
                right = line[pos + len(needle): pos + len(needle) + ctx]
                hits.append((rel, ln, left, right, line))
                pos = line.find(needle, pos + len(needle))
    if not hits:
        # 去标点再找（容忍标点差异）
        key = re.sub(r"[，。；：、！？「」『』（）()\s…]", "", needle)
        if key:
            for path in files:
                rel = os.path.relpath(path, ROOT).replace("\\", "/")
                for ln, line in enumerate(read(path).split("\n"), 1):
                    flat = re.sub(r"[，。；：、！？「」『』（）()\s…]", "", line)
                    if key in flat:
                        hits.append((rel, ln, "", "", line))
    if not hits:
        print(f"未找到: {text}")
        return 1
    print(f"「{needle}」在四书原文命中 {len(hits)} 处：")
    for rel, ln, left, right, line in hits[:limit]:
        if left or right:
            print(f"  {rel}:{ln}  …{left}【{needle}】{right}…")
        else:
            print(f"  {rel}:{ln}  （忽略标点后命中）{line.strip()[:60]}")
    if len(hits) > limit:
        print(f"  … 另 {len(hits) - limit} 处")
    return 0


# ---------------------------------------------------------------- 报告生成
def rep_formulas():
    fs = load("formulas.json")["formulas"]
    lines = ["# 方剂报告（由 `scripts/study.py` 生成，勿手改）", "",
             "> `语料次数` = 四书原文子串出现次数（`modules/0[1-4]`，长名优先掩码，不含索引）；",
             "> `方栏行数` = 医案表「方」列含该方的行数（一行可含多方）。**二者口径不同，不可相加。**", "",
             "| 方 | 语料次数 | 方栏行数 | 代表案（id） |", "|---|--:|--:|---|"]
    for f in fs[:40]:
        ex = "、".join(f["example_ids"][:3])
        lines.append(f"| {f['name']} | {f['corpus_mentions']} | {f['case_rows']} | {ex} |")
    lines += ["", f"共收 {len(fs)} 方（语料出现 ≥5 次或有医案用例者）。"]
    return "\n".join(lines) + "\n"


def rep_patterns():
    ps = load("patterns.json")["patterns"]
    lines = ["# 证—方映射（复见证型 ≥2 条，由 `scripts/study.py` 生成）", "",
             "> 取每条医案「判」栏 `→` 之后的末段作为证型、与「方」栏组合计数。",
             "> **同一证型出多方是常态**——薛己按虚实、朝夕、误治史分路，不是一方对一证。", "",
             "| 证型 | 条数 | 常用方（次数） | 例（id） |", "|---|--:|---|---|"]
    for p in ps:
        forms = "；".join(f"{x['formula']}（{x['count']}）" for x in p["formulas"][:3])
        if len(forms) > 150:
            forms = forms[:150] + "…"
        lines.append(f"| {p['pattern']} | {p['total']} | {forms} | {'、'.join(p['example_ids'])} |")
    lines += ["", f"共 {len(ps)} 个复见证型；单例证型见 `data/cases.json`。"]
    return "\n".join(lines) + "\n"


def rep_outcomes():
    st = load("stats.json")
    cases = load("cases.json")["cases"]
    books = ["内科摘要", "外科枢要", "女科撮要", "正体类要"]
    groups = {
        "殁／死类": ["殁", "而死", "果殁", "卒", "不救", "不起", "死"],
        "辞不治": ["辞不治"],
        "不信": ["不信"],
    }
    lines = ["# 转归分布（由 `scripts/study.py` 生成）", "",
             "> **警告：这不是有效率。** 分母不可知（有案只议方、有案初诊即殁、有案未见转归记录），",
             "> 同一行可命中多个关键词；本表只说明「他记了什么」，不能说明「治好了几成」。", "",
             "| 书 | 案行数 | " + " | ".join(groups) + " |", "|---|--:|" + "--:|" * len(groups)]
    for b in books:
        rows = [c for c in cases if c["book"] == b]
        cells = []
        for words in groups.values():
            cells.append(str(sum(1 for c in rows if any(w in c["outcome"] for w in words))))
        lines.append(f"| {b} | {len(rows)} | " + " | ".join(cells) + " |")
    tot = len(cases)
    cells = []
    for words in groups.values():
        cells.append(str(sum(1 for c in cases if any(w in c["outcome"] for w in words))))
    lines.append(f"| **合计** | **{tot}** | " + " | ".join(cells) + " |")
    lines += ["", "## 语料原文口径（对照 `scripts/stats.py`）", "",
              f"- 四书合计「殁」{st['corpus']['outcomes_in_corpus']['殁']} 次、"
              f"「辞不治」{st['corpus']['outcomes_in_corpus']['辞不治']} 次、"
              f"「不信」{st['corpus']['outcomes_in_corpus']['不信']} 次。",
              f"- 语料汉字数（不含标点）：{st['corpus']['cjk_chars']}。",
              "- 转归词表：`scripts/build_data.py` 的 `OUTCOME_WORDS`。"]
    return "\n".join(lines) + "\n"


def rep_variants():
    files = sorted(glob.glob(os.path.join(ROOT, "modules", "0[1-4]-*.md")))
    miss, ht = [], []
    for path in files:
        rel = os.path.relpath(path, ROOT).replace("\\", "/")
        for ln, line in enumerate(read(path).split("\n"), 1):
            if "、、" in line:
                for m in re.finditer(r"、、", line):
                    miss.append((rel, ln, line[max(0, m.start() - 8):m.start() + 10]))
            if re.search(r"HT", line):
                for m in re.finditer(r"[A-Z]{2,}", line):
                    ht.append((rel, ln, line[max(0, m.start() - 8):m.start() + 12]))
    lines = ["# 校勘清单：电子本残迹（由 `scripts/study.py` 生成）", "",
             "> 电子本系统性丢失 `芪`／`薢`／`喎`（全书 0 次），正文里表现为 `、、`（缺一字槽）与 `HT`（讹字占位）。",
             "> 按仓库约定**不径改**；引用时写作 黄〔芪〕、萆〔薢〕、口眼斜。本表供校勘时逐处核对。", "",
             f"## 一、缺字槽 `、、`（{len(miss)} 处）", "",
             "| 文件:行 | 上下文 |", "|---|---|"]
    for rel, ln, ctx in miss:
        lines.append(f"| {rel}:{ln} | …{ctx}… |")
    lines += ["", f"## 二、讹字占位 `HT`（{len(ht)} 处）", "",
              "| 文件:行 | 上下文 |", "|---|---|"]
    for rel, ln, ctx in ht:
        lines.append(f"| {rel}:{ln} | …{ctx}… |")
    return "\n".join(lines) + "\n"


REPORTERS = {
    "formulas.md": rep_formulas,
    "patterns.md": rep_patterns,
    "outcomes.md": rep_outcomes,
    "variants.md": rep_variants,
}


def main() -> int:
    ap = argparse.ArgumentParser(description="薛己四书研究工具")
    ap.add_argument("--trace", metavar="TEXT", help="引文溯源：打印命中的 文件:行号 与上下文")
    ap.add_argument("--report", choices=[n.replace(".md", "") for n in REPORTERS], help="生成单份报告")
    ap.add_argument("--all", action="store_true", help="生成全部报告到 reports/")
    ap.add_argument("--check", action="store_true", help="校验 reports/ 与源一致")
    args = ap.parse_args()

    if args.trace:
        return trace(args.trace)

    if args.check:
        bad = []
        for name, fn in REPORTERS.items():
            p = os.path.join(REPORTS, name)
            if not os.path.exists(p) or read(p) != fn():
                bad.append(name)
        if bad:
            print("reports 不一致（请运行 scripts/study.py --all）:", ", ".join(bad))
            return 1
        print(f"reports 一致性: {len(REPORTERS)} 份与源一致  [PASS]")
        return 0

    if args.report:
        name = args.report + ".md"
        write_report(name, REPORTERS[name]())
        print(f"已生成 reports/{name}")
        return 0

    if args.all or not (args.trace or args.report or args.check):
        for name, fn in REPORTERS.items():
            write_report(name, fn())
        print("已生成 reports/：" + "、".join(REPORTERS.keys()))
        return 0

    ap.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
