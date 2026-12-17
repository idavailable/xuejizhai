#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""统计口径唯一来源：按四书原文（modules/01~04）复算用方频次与转归计数

口径：
  - 语料 = modules/01-neike-zhaiyao.md ~ 04-zhengtileiyao.md，不含索引文件与 cases/references；
  - 用方频次 = 关键词子串出现次数（同一案多次出现会重复计，不是治愈例数）；
  - 殁/辞不治/不信 = 子串出现次数；仅用于说明"他记了什么"，不能算有效率。

用法：
    python3 scripts/stats.py            # 打印表
    python3 scripts/stats.py --json     # 输出 JSON
    python3 scripts/stats.py --check    # 校验文档中的关键数字与实测一致（CI 用）

退出码：0 = 一致；1 = 文档数字漂移
"""
import argparse
import glob
import json
import re
import sys

CORPUS = sorted(glob.glob("modules/0[1-4]-*.md"))
FORMULAS = ["补中益气", "六味", "八味", "四物", "四君", "八珍", "十全", "逍遥", "附子", "炮姜", "熟地"]
OUTCOMES = ["殁", "辞不治", "不信"]
NEIKE = "modules/01-neike-zhaiyao.md"


def compute():
    text = "\n".join(open(p, encoding="utf-8").read() for p in CORPUS)
    c = {k: text.count(k) for k in FORMULAS + OUTCOMES}
    c["cjk_chars"] = len(re.findall(r"[\u4e00-\u9fff]", text))
    n = open(NEIKE, encoding="utf-8").read()
    c["neike"] = {
        "余曰": n.count("余曰"),
        "余以为": n.count("余以为"),
        "余谓": n.count("余谓"),
        "若": n.count("若"),
        "效验": sum(n.count(x) for x in ["而愈", "而痊", "而安"]),
        "殁": n.count("殁"),
        "辞不治": n.count("辞不治"),
        "不信": n.count("不信"),
    }
    return c


def main() -> int:
    ap = argparse.ArgumentParser(description="薛己四书统计复算")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--check", action="store_true", help="校验文档关键数字")
    args = ap.parse_args()
    c = compute()
    if args.json:
        print(json.dumps(c, ensure_ascii=False, indent=2))
        return 0
    if not args.check:
        print("四书语料:", ", ".join(CORPUS))
        print(f"汉字数（不含标点）: {c['cjk_chars']}")
        for k in FORMULAS:
            print(f"  {k}: {c[k]}")
        for k in OUTCOMES:
            print(f"  {k}: {c[k]}")
        print("《内科摘要》口径:", ", ".join(f"{k}={v}" for k, v in c["neike"].items()))
        return 0

    # --check：把文档中的关键数字与实测比对
    expect = {
        "SKILL.md": [
            f"| **补中益气** | **{c['补中益气']}** | 逍遥 | {c['逍遥']} |",
            f"| **六味地黄** | **{c['六味']}** | 八味地黄 | {c['八味']} |",
            f"| 四物 | {c['四物']} | 四君 | {c['四君']} |",
            f"| 十全大补 | {c['十全']} | 附子 | {c['附子']} |",
            f"| 八珍 | {c['八珍']} | 炮姜 | {c['炮姜']} |",
            f"六味（滋阴）{c['六味']} 次，多于八味（温阳）{c['八味']} 次",
            f"（六味 {c['六味']} > 八味 {c['八味']}）",
            f"四书合计「殁」{c['殁']} 次、「辞不治」{c['辞不治']} 次、「不信」{c['不信']} 次",
        ],
        "README.md": [
            f"| 补中益气 | {c['补中益气']} | 逍遥 | {c['逍遥']} |",
            f"| **六味地黄** | **{c['六味']}** | **八味地黄** | **{c['八味']}** |",
            f"| 四物 | {c['四物']} | 四君 | {c['四君']} |",
        ],
        "references/03-expression-dna.md": [
            f"| 补中益气汤 | {c['补中益气']} | 逍遥散 | {c['逍遥']} |",
            f"| 六味地黄丸 | {c['六味']} | 八味地黄丸 | {c['八味']} |",
            f"| 四物汤 | {c['四物']} | 四君子汤 | {c['四君']} |",
            f"| 十全大补汤 | {c['十全']} | 附子 | {c['附子']} |",
            f"| 八珍汤 | {c['八珍']} | 炮姜 | {c['炮姜']} |",
        ],
        "references/01-core-philosophy.md": [f"六味地黄 {c['六味']} 次"],
        "references/04-antipatterns-boundaries.md": [
            f"六味 {c['六味']} > 八味 {c['八味']}",
            f"六味 {c['六味']} 次、四物 {c['四物']} 次",
            f"**「殁」{c['殁']} 次、「辞不治」{c['辞不治']} 次、「不信」{c['不信']} 次**",
        ],
        "references/08-faq.md": [
            f"补中益气 {c['补中益气']}、**六味地黄 {c['六味']}**、四物 {c['四物']}、十全大补 {c['十全']}、八珍 {c['八珍']}、逍遥 {c['逍遥']}、**八味地黄 {c['八味']}**、四君 {c['四君']}",
        ],
        "cases/00-index.md": [
            f"四书合计「殁」{c['殁']} 次、「辞不治」{c['辞不治']} 次、「不信」{c['不信']} 次",
        ],
        "cases/03-fangyao.md": [f"出现 {c['补中益气']} 处"],
    }
    bad = []
    for path, needles in expect.items():
        try:
            text = open(path, encoding="utf-8").read()
        except FileNotFoundError:
            bad.append(f"{path}: 文件不存在")
            continue
        for n in needles:
            if n not in text:
                bad.append(f"{path}: 未找到「{n}」")
    if bad:
        print("统计数字不一致（请用 scripts/stats.py 复算后同步）:")
        for b in bad:
            print("  -", b)
        return 1
    print(f"统计一致性: 检查 {sum(len(v) for v in expect.values())} 处，全部一致  [PASS]")
    return 0


if __name__ == "__main__":
    sys.exit(main())
