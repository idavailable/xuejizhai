#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""结构化数据层：从 cases/*.md 医案表与 modules/ 原文生成 data/*.json

产出（全部确定性，无时间戳，可重复生成）：
  data/cases.json     医案条目：id / 书 / 卷 / 门类 / 患者 / 判 / 方 / 效
  data/stats.json     统计：各书条数、转归计数、语料用方频次（与 scripts/stats.py 同口径）
  data/formulas.json  方剂索引：语料出现次数 + 医案方栏使用条数 + 代表案
  data/patterns.json  证—方映射：判语末段（→ 之后）与所用方的组合及频次

用法：
    python3 scripts/build_data.py            # 重新生成 data/
    python3 scripts/build_data.py --check    # 校验 data/ 与源一致（CI 用）
    python3 scripts/build_data.py --quiet

退出码：0 = 成功/一致；1 = 校验失败
"""
import argparse
import glob
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(ROOT, "data")

# 文件 → 书／卷
FILE_META = {
    "01-neike-shangjuan.md": ("内科摘要", "卷上"),
    "02-neike-xiajuan.md": ("内科摘要", "卷下"),
    "04-shangke.md": ("正体类要", "卷一（主治大法 + 治验）"),
    "05-nvke-shangjuan.md": ("女科撮要", "卷上"),
    "06-nvke-xiajuan.md": ("女科撮要", "卷下"),
    "07-waike-shuyao.md": ("外科枢要", "卷一至卷三"),
}
EXPECT_ROWS = {
    "01-neike-shangjuan.md": 127,
    "02-neike-xiajuan.md": 86,
    "04-shangke.md": 64,      # 合并行：64 行对应 64 节 84 案
    "05-nvke-shangjuan.md": 122,
    "06-nvke-xiajuan.md": 62,
    "07-waike-shuyao.md": 276,
}

# 语料用方（与 scripts/stats.py 对齐）
TRACKED_FORMULAS = ["补中益气", "六味", "八味", "四物", "四君", "八珍",
                    "十全", "逍遥", "附子", "炮姜", "熟地"]
# 方剂索引：规范名 → 别名（按别名长度降序做掩码匹配，避免「加减八味丸」重复计入「八味」）
FORMULA_ALIASES = {
    "补中益气汤": ["补中益气汤", "补中益气"],
    "六味地黄丸": ["六味地黄丸", "六味丸", "六味地黄", "六味"],
    "八味地黄丸": ["八味地黄丸", "八味丸", "八味地黄", "八味"],
    "加减八味丸": ["加减八味丸", "加减八味"],
    "金匮肾气丸": ["金匮加减肾气丸", "金匮肾气丸", "肾气丸"],
    "十全大补汤": ["十全大补汤", "十全大补"],
    "八珍汤": ["八珍汤", "八珍散", "八珍"],
    "补阴八珍汤": ["补阴八珍汤", "补阴八珍"],
    "四物汤": ["四物汤", "四物"],
    "四君子汤": ["四君子汤", "四君子", "四君"],
    "六君子汤": ["六君子汤", "六君子", "六君"],
    "逍遥散": ["加味逍遥散", "加味逍遥", "逍遥散", "逍遥"],
    "归脾汤": ["加味归脾汤", "加味归脾", "归脾汤", "归脾"],
    "人参养荣汤": ["人参养荣汤", "人参养荣"],
    "独参汤": ["独参汤"],
    "参附汤": ["参附汤"],
    "仙方活命饮": ["仙方活命饮", "活命饮"],
    "托里消毒散": ["托里消毒散"],
    "托里散": ["托里散"],
    "小柴胡汤": ["小柴胡汤", "小柴胡"],
    "神效栝蒌散": ["神效栝蒌散", "栝蒌散"],
    "桔梗汤": ["桔梗汤"],
    "薏苡仁汤": ["薏苡仁汤"],
    "射干汤": ["射干汤"],
    "黄连解毒汤": ["黄连解毒汤", "黄连解毒"],
    "黄连消毒散": ["黄连消毒散", "黄连消毒"],
    "内疏黄连汤": ["内疏黄连汤"],
    "龙胆泻肝汤": ["龙胆泻肝汤", "龙胆泻肝"],
    "栀子清肝散": ["栀子清肝散"],
    "柴胡清肝散": ["柴胡清肝散"],
    "柴胡栀子散": ["柴胡栀子散"],
    "荆防败毒散": ["荆防败毒散"],
    "人参败毒散": ["人参败毒散", "败毒散"],
    "当归补血汤": ["当归补血汤"],
    "圣愈汤": ["东垣圣愈汤", "圣愈汤"],
    "生脉散": ["生脉散"],
    "二陈汤": ["二陈汤", "二陈"],
    "四神丸": ["四神丸"],
    "二神丸": ["二神丸"],
    "大防风汤": ["大防风汤"],
    "独活寄生汤": ["独活寄生汤", "独活寄生"],
    "芦荟丸": ["芦荟丸"],
    "必效散": ["必效散"],
    "藜芦膏": ["藜芦膏"],
    "乌金膏": ["乌金膏"],
    "豆豉饼": ["豆豉饼"],
    "隔蒜灸": ["隔蒜灸"],
    "葱熨法": ["葱熨法", "葱熨"],
    "桑枝灸": ["桑枝灸"],
    "海藻散坚丸": ["海藻散坚丸"],
    "换肌消毒散": ["换肌消毒散"],
    "五苓散": ["五苓散"],
    "八正散": ["八正散"],
    "四生散": ["四生散"],
    "白丸子": ["白丸子"],
    "还少丹": ["还少丹"],
    "越鞠丸": ["越鞠丸"],
    "左金丸": ["左金丸"],
    "清胃散": ["清胃散"],
    "竹叶石膏汤": ["竹叶石膏汤", "竹叶石膏"],
    "犀角地黄汤": ["犀角地黄汤", "犀角地黄"],
    "清肝解郁汤": ["清肝解郁汤"],
    "清肝益荣汤": ["清肝益荣汤"],
    "清心莲子饮": ["清心莲子饮"],
    "滋肾丸": ["滋肾丸"],
    "五淋散": ["五淋散"],
    "黄芩清肺饮": ["黄芩清肺饮", "黄芩清肺汤"],
    "泻青丸": ["泻青丸"],
    "冲和汤": ["冲和汤"],
    "阴阳散": ["阴阳散"],
    "回阳汤": ["回阳汤"],
    "抑阴散": ["抑阴散"],
    "托里温中汤": ["托里温中汤"],
    "附子理中汤": ["附子理中汤"],
    "六味丸料": [],
}
FORMULA_ALIASES.pop("六味丸料", None)
OUTCOME_WORDS = ["而愈", "而痊", "而安", "全愈", "获愈", "寻愈", "悉愈", "而瘥",
                 "殁", "辞不治", "不治", "不信", "不起", "而死", "果殁", "卒", "不救", "死"]


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def split_row(line):
    return [c.strip() for c in line.strip().strip("|").split("|")]


def is_sep(line):
    s = line.replace("|", "").replace("-", "").replace(":", "").replace(" ", "").strip()
    return line.startswith("|") and s == ""


def parse_cases():
    cases = []
    for fname, (book, volume) in FILE_META.items():
        path = os.path.join(ROOT, "cases", fname)
        lines = read(path).split("\n")
        prefix = fname.split("-")[0]
        section = ""
        i = 0
        n = len(lines)
        while i < n:
            line = lines[i]
            if line.startswith("## "):
                section = line[3:].strip()
                i += 1
                continue
            if (line.startswith("| ") and i + 1 < n and is_sep(lines[i + 1])):
                header = split_row(line)
                # 只有以「患者」开头的表才是医案表（排除 证|方、症|案数 等）
                first = header[0].replace("*", "")
                if first not in ("患者", "节"):
                    i += 1
                    continue
                cols = [h.replace("*", "").strip() for h in header]
                i += 2
                while i < n and lines[i].startswith("|"):
                    cells = split_row(lines[i])
                    if len(cells) == len(cols) and any(c for c in cells):
                        row = dict(zip(cols, cells))
                        rec = {
                            "id": f"{prefix}-{len([c for c in cases if c['file'] == f'cases/{fname}']) + 1:03d}",
                            "file": f"cases/{fname}",
                            "book": book,
                            "volume": volume,
                            "section": section,
                            "patient": row.get("患者", ""),
                            "judgment": row.get("证 / 他的判断") or row.get("判", ""),
                            "formula": row.get("方") or row.get("处置", ""),
                            "outcome": row.get("效", ""),
                        }
                        if "节" in row:
                            rec["subsection"] = row["节"]
                        cases.append(rec)
                    i += 1
                continue
            i += 1
    return cases


def norm_key(s):
    return re.sub(r"\s+", "", s)


def _masked_count(text, aliases):
    """在掩码文本上按别名查次数（长别名先掩），返回 (次数, 掩码后文本)。"""
    total = 0
    for alias in aliases:
        total += text.count(alias)
        text = text.replace(alias, "\x00" * len(alias))
    return total, text


def build_formulas(cases):
    corpus = "\n".join(read(p) for p in sorted(glob.glob(os.path.join(ROOT, "modules", "0[1-4]-*.md"))))
    items = []
    for canonical, aliases in FORMULA_ALIASES.items():
        if not aliases:
            continue
        order = sorted(aliases, key=len, reverse=True)
        # 语料次数：全语料做一次掩码扫描
        ctext = corpus
        cnt = 0
        for al in order:
            cnt += ctext.count(al)
            ctext = ctext.replace(al, "\x00" * len(al))
        # 医案方栏命中（逐条掩码，避免一案内长名重复计）
        hit_ids = []
        for c in cases:
            ft = c["formula"]
            for al in order:
                if al in ft:
                    hit_ids.append(c["id"])
                    break
        if cnt >= 5 or hit_ids:
            items.append({
                "name": canonical,
                "corpus_mentions": cnt,
                "case_rows": len(hit_ids),
                "example_ids": hit_ids[:5],
            })
    items.sort(key=lambda x: (-x["case_rows"], -x["corpus_mentions"], x["name"]))
    return items


def build_patterns(cases):
    """判语末段（→ 后）→ 方 的证—方映射（按证型归并）。"""
    agg = {}
    for c in cases:
        j = c["judgment"]
        seg = j.split("→")[-1].strip()
        if not seg or seg in ("—", "-", "（预言）"):
            continue
        seg = re.sub(r"[（(].*?[)）]", "", seg).strip(" ；;，,。")
        seg = re.sub(r"^(此属|此乃|此|属|当|乃|为)", "", seg).strip()
        if not (2 <= len(seg) <= 16):
            continue
        f = c["formula"].replace("**", "")
        if not f or f in ("—", "-"):
            continue
        rec = agg.setdefault(seg, {"pattern": seg, "total": 0, "formulas": {}, "example_ids": []})
        rec["total"] += 1
        rec["formulas"][f] = rec["formulas"].get(f, 0) + 1
        if len(rec["example_ids"]) < 3:
            rec["example_ids"].append(c["id"])
    out = []
    for rec in sorted(agg.values(), key=lambda x: (-x["total"], x["pattern"])):
        forms = [{"formula": k, "count": v} for k, v in
                 sorted(rec["formulas"].items(), key=lambda kv: (-kv[1], kv[0]))]
        if rec["total"] < 2:
            continue  # 只保留复见证型（出现 ≥2 次），单例留在 cases.json
        out.append({"pattern": rec["pattern"], "total": rec["total"],
                    "formulas": forms, "example_ids": rec["example_ids"]})
    return out


def build_stats(cases):
    by_book = {}
    for c in cases:
        by_book.setdefault(c["book"], 0)
        by_book[c["book"]] += 1
    corpus = "\n".join(read(p) for p in sorted(glob.glob(os.path.join(ROOT, "modules", "0[1-4]-*.md"))))
    formulas = {k: corpus.count(k) for k in TRACKED_FORMULAS}
    outcomes = {w: sum(1 for c in cases if w in c["outcome"]) for w in OUTCOME_WORDS}
    corpus_stats = {
        "cjk_chars": len(re.findall(r"[\u4e00-\u9fff]", corpus)),
        "formula_mentions": formulas,
        "outcomes_in_corpus": {w: corpus.count(w) for w in ["殁", "辞不治", "不信"]},
    }
    return {
        "case_rows_total": len(cases),
        "cases_by_book": by_book,
        "outcome_keyword_rows": outcomes,
        "corpus": corpus_stats,
        "note": "outcome_keyword_rows 按效栏关键词计行数，一行可含多词，不得当有效率用。",
    }


def build_all():
    cases = parse_cases()
    # 自检条数
    for fname, expect in EXPECT_ROWS.items():
        got = sum(1 for c in cases if c["file"] == f"cases/{fname}")
        if got != expect:
            raise SystemExit(f"条数不符: {fname} 期望 {expect} 实得 {got}")
    return {
        "cases.json": {
            "meta": {
                "source": "cases/*.md 医案表",
                "books": ["内科摘要", "外科枢要", "女科撮要", "正体类要"],
                "schema": ["id", "file", "book", "volume", "section", "patient", "judgment", "formula", "outcome"],
                "note": "由 scripts/build_data.py 生成，勿手改。",
            },
            "cases": cases,
        },
        "stats.json": build_stats(cases),
        "formulas.json": {
            "meta": {"note": "corpus_mentions = 四书原文子串次数；case_rows = 医案方栏命中行数"},
            "formulas": build_formulas(cases),
        },
        "patterns.json": {
            "meta": {"note": "判语 → 后末段归并为证型，与方栏组合计数；只收出现 ≥2 的复见证型；同一证型多方为正常（薛己分路）"},
            "patterns": build_patterns(cases),
        },
    }


def dump(obj):
    return json.dumps(obj, ensure_ascii=False, indent=1) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description="生成/校验 data/ 结构化数据")
    ap.add_argument("--check", action="store_true", help="校验 data/ 是否与源一致")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args()
    data = build_all()
    if args.check:
        bad = []
        for name, obj in data.items():
            p = os.path.join(DATA_DIR, name)
            if not os.path.exists(p):
                bad.append(f"{name}: 缺失")
                continue
            if read(p) != dump(obj):
                bad.append(f"{name}: 与源不一致（请运行 scripts/build_data.py）")
        if bad:
            print("data 校验失败：")
            for b in bad:
                print("  -", b)
            return 1
        print(f"data 一致性: {len(data)} 个 JSON 与源一致  [PASS]")
        return 0
    os.makedirs(DATA_DIR, exist_ok=True)
    for name, obj in data.items():
        with open(os.path.join(DATA_DIR, name), "w", encoding="utf-8", newline="\n") as f:
            f.write(dump(obj))
    if not args.quiet:
        print("已生成 data/：")
        for name, obj in data.items():
            size = sum(1 for _ in open(os.path.join(DATA_DIR, name), encoding="utf-8"))
            print(f"  {name}: {size} 行")
        print(f"医案条目 {len(data['cases.json']['cases'])} 条")
    return 0


if __name__ == "__main__":
    sys.exit(main())
