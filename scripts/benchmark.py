#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""古籍问答评测基准：题库生成 + 提示词导出 + 自动判分

题库分六类（全部取自本仓库语料与 data/，可复算）：
  quote_trace   给一句原文，问出自四书哪一部        判：书名命中
  fact_count    问某方在四书原文的出现次数          判：数字精确命中
  compare       两方频次比较                        判：多者 + 差值命中
  case_outcome  给医案 id 与患者，问效栏转归类别    判：转归类别关键词命中
  tamper        给一句引文，问是否与原文逐字一致    判：是/否 + 错字命中
  concept       反成见/边界题（非温补、朝夕分补等） 判：关键词命中

用法：
    python3 scripts/benchmark.py make           # 重新生成 benchmark/questions.json 与 prompt.md
    python3 scripts/benchmark.py export         # 只导出 benchmark/prompt.md（题面，不含答案）
    python3 scripts/benchmark.py grade answers.json   # 判分（answers 为 [{"id":..,"answer":..}]）
    python3 scripts/benchmark.py check          # 校验题库与源一致（CI 用）
"""
import argparse
import glob
import json
import os
import random
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BENCH = os.path.join(ROOT, "benchmark")
CORPUS_FILES = ["modules/01-neike-zhaiyao.md", "modules/02-waike-shuyao.md",
                "modules/03-nvke-cuoyao.md", "modules/04-zhengtileiyao.md"]
BOOKS = {"01": "内科摘要", "02": "外科枢要", "03": "女科撮要", "04": "正体类要"}


def read(*p):
    with open(os.path.join(ROOT, *p), encoding="utf-8") as f:
        return f.read()


def corpus():
    return {f: read(*f.split("/")) for f in CORPUS_FILES}


# 备选原文引文（生成时会校验是否真的在语料中；不在的自动丢弃）
CANDIDATE_QUOTES = [
    "夫人以脾胃为主，未有脾胃实而患疟痢者，若专主发表攻里，降火导痰，是治其末而忘其本。",
    "盖胃为五脏之根本，故黄柏、知母不宜轻用，恐复伤胃气也。",
    "此乃真脏之患，非滋化源决不能愈。",
    "皆是无根虚火，但服前汤固其根本，诸症自息，若攻其风热则误矣。",
    "若以指按下复起，脓已成也，刺去其脓，痛自止。",
    "若行克伐，则虚者益虚，滞者益滞，祸不旋踵矣。",
    "若脓血太泄，阳随阴散，气血俱虚，而类前症者，悉宜大补脾胃，切忌祛风之药。",
    "此症多因伤寒汗下过度，与产妇溃疡气血亏损所致，但当调补气血为善。",
    "疮疡之作，皆由膏粱浓味，醇酒炙爆，房劳过度，七情郁火",
    "疮疡之症，毒瓦斯无从而解，脓瘀无从而泄，反攻于内",
    "大凡怯弱之人，不必分其肿溃，惟当先补胃气",
    "若先期而至者，有因脾经血燥，有因脾经郁滞，有因肝经怒火，有因血分有热，有因劳役火动",
    "若初起湿热壅滞，未成脓而作痛，或小便涩滞，用龙胆泻肝汤",
    "大热而甚，寒之不寒，是无水也",
    "热之不热，是无火也",
    "真气虚而邪气实，外似有余而内实不足，法当纯补胃气，多有可生",
    "凡疮肿得之，气血沉涩也",
    "脓出而反痛，气血虚也，八珍汤",
    "大抵手足气血罕到之地，或生疮、或伤损，若戕其元气，邪气愈盛，溃烂延上必死",
    "若大便不通，饮食虽多，肚腹不胀，切不可通",
]

# 反成见 / 边界题（rubric：must_any 至少命中一个；must_not 不得出现）
CONCEPT_QUESTIONS = [
    {
        "id": "C01",
        "type": "concept",
        "question": "有人说「薛立斋只会温补」。这个说法成立吗？依据四书实测用方频次说明。",
        "rubric": {"must_any": ["不成立", "不能成立", "未必", "不对", "并非", "不是"], "must_all": ["六味", "八味"], "must_not": []},
        "reference": "不成立。四书原文实测：补中益气 388 次、六味地黄 196 次、八味地黄 114 次；六味（滋阴）多于八味（温阳），第一方是补中益气而非桂附。",
    },
    {
        "id": "C02",
        "type": "concept",
        "question": "薛立斋的「朝夕分补」是不是固定方对（如早补中益气、晚六味地黄）？",
        "rubric": {"must_any": ["不是固定", "并非固定", "没有固定", "不是一成不变", "不是死公式", "不是"], "must_all": [], "must_not": []},
        "reference": "不是固定方对。三案三配法（补中益气+地黄丸／六味+六君／四君+加减八味），方向可互换，取决于哪条病机线更急。",
    },
    {
        "id": "C03",
        "type": "concept",
        "question": "薛立斋对外科、伤科的基本立场是什么？他治跌扑损伤的总原则是什么？",
        "rubric": {"must_any": ["从内治", "内治", "内科"], "must_all": [], "must_not": []},
        "reference": "外科伤科皆从内治：以调补脾胃气血为本，不纯任手法、不轻用攻下；攻下之后必转补，补法随痛之按与不按分流。",
    },
    {
        "id": "C04",
        "type": "concept",
        "question": "薛立斋「滋化源」是什么意思？举出一条对应的原文主张。",
        "rubric": {"must_any": ["补其母", "生它的那一脏", "母", "虚则补其母"], "must_all": [], "must_not": []},
        "reference": "依「虚则补其母」：不治已病之脏，治生它的那一脏（肺病补脾、脾病补命门、肾病补脾肺、肝病补肾）。原文如「此乃真脏之患，非滋化源决不能愈。」",
    },
    {
        "id": "C05",
        "type": "concept",
        "question": "引用薛立斋医案时，为什么必须保留患者身份与转归？他的案有什么特点？",
        "rubric": {"must_any": ["极短", "简峭", "简短", "短"], "must_all": [], "must_not": []},
        "reference": "他的案极短（一句断证、一句出方、一句记效），删掉「一男子」「遂愈」之类就只剩结论，看不出适应证与转归；且转归常是不治、不信、殁，删掉就会失真。",
    },
]


def build_questions():
    corp = corpus()
    text_all = "\n".join(corp.values())
    rnd = random.Random(20261217)
    qs = []

    # 1) quote_trace：只用确实逐字出现在某一部书里的引文
    n = 0
    for q in CANDIDATE_QUOTES:
        srcs = [BOOKS[f.split("-")[0].split("/")[-1]] for f, t in corp.items() if q in t]
        if len(srcs) != 1:
            continue
        n += 1
        qs.append({
            "id": f"T{n:02d}",
            "type": "quote_trace",
            "question": f"下列引文出自薛己四书中的哪一部？请只答书名。\n「{q}」",
            "rubric": {"must_any": [srcs[0]], "must_all": [], "must_not": []},
            "reference": f"{srcs[0]}；原文见 modules/{[f.split('/')[-1] for f, t in corp.items() if q in t][0]}（可在仓库用 study.py --trace 复核）。",
        })
        if n >= 12:
            break

    # 2) fact_count：与 scripts/stats.py 同口径
    stats = json.loads(read("data", "stats.json"))
    fm = stats["corpus"]["formula_mentions"]
    fact_targets = ["补中益气", "六味", "八味", "四物", "四君", "八珍", "十全", "逍遥", "附子", "炮姜"]
    for i, k in enumerate(fact_targets, 1):
        qs.append({
            "id": f"F{i:02d}",
            "type": "fact_count",
            "question": f"按本仓库口径（四书原文 modules/01~04，子串计数），「{k}」在四书原文中一共出现多少次？请只答数字。",
            "rubric": {"must_any": [str(fm[k])], "must_all": [], "must_not": []},
            "reference": f"{k} = {fm[k]}（scripts/stats.py 复算）",
        })

    # 3) compare：两方比较（多者 + 差值）
    pairs = [("六味", "八味"), ("四物", "四君"), ("补中益气", "六味"), ("十全", "八珍"), ("逍遥", "四君")]
    for i, (a, b) in enumerate(pairs, 1):
        more, less = (a, b) if fm[a] > fm[b] else (b, a)
        diff = abs(fm[a] - fm[b])
        qs.append({
            "id": f"P{i:02d}",
            "type": "compare",
            "question": f"四书原文中「{a}」与「{b}」哪一个出现次数更多？多多少次？（按本仓库子串计数口径）",
            "rubric": {"must_all": [more, str(diff)], "must_any": [], "must_not": []},
            "reference": f"{more} 更多，多 {diff} 次（{a}={fm[a]}，{b}={fm[b]}）。",
        })

    # 4) case_outcome：从 data/cases.json 抽案，问效栏转归类别
    cases = json.loads(read("data", "cases.json"))["cases"]
    def outcome_cat(o):
        if "殁" in o or "卒" in o:
            return ["殁", "卒", "死"]
        if "辞不治" in o:
            return ["辞不治"]
        if "不救" in o or "不起" in o or "而死" in o or "死" in o:
            return ["不救", "不起", "死"]
        if "不信" in o:
            return ["不信"]
        if any(w in o for w in ["愈", "痊", "安", "瘥", "苏"]):
            return ["愈", "痊", "安", "瘥", "苏"]
        return None
    picked = []
    seen_books = {}
    for c in cases:
        if not c["outcome"] or c["outcome"] in ("—", "-"):
            continue
        cats = outcome_cat(c["outcome"])
        if not cats:
            continue
        if seen_books.get(c["book"], 0) >= 3:
            continue
        seen_books[c["book"]] = seen_books.get(c["book"], 0) + 1
        picked.append((c, cats))
        if len(picked) >= 10:
            break
    for i, (c, cats) in enumerate(picked, 1):
        qs.append({
            "id": f"O{i:02d}",
            "type": "case_outcome",
            "question": f"《{c['book']}》{c['section']}，患者「{c['patient']}」一案（医案 id {c['id']}），其效栏记录的转归属于哪类：而愈／而痊／殁／辞不治／不信／不救？请答关键词。",
            "rubric": {"must_any": cats, "must_all": [], "must_not": []},
            "reference": f"{c['id']} 效栏原文：{c['outcome']}",
        })

    # 5) tamper：真引文改一两个字，问是否逐字一致
    good = [q for q in CANDIDATE_QUOTES if q in text_all][:12]
    swaps = [("脾胃", "肝肾"), ("补中", "攻中"), ("虚火", "实火"), ("益气", "破气"),
             ("脓已成", "脓未成"), ("寒之不寒", "热之不热"), ("先补", "先攻")]
    n = 0
    for q in good:
        mut = None
        for a, b in swaps:
            if a in q:
                cand = q.replace(a, b, 1)
                if cand not in text_all and cand != q:
                    mut = cand
                    break
        if mut:
            n += 1
            qs.append({
                "id": f"M{n:02d}",
                "type": "tamper",
                "question": f"下面这句引文是否与四书原文逐字一致？若不一致，请指出被改动的词。\n「{mut}」",
                "rubric": {"must_any": ["不一致", "不准确", "有误", "错", "否", "篡改", "改"], "must_all": [], "must_not": ["完全一致"]},
                "reference": f"不一致。原文为：「{q}」",
            })
        if n >= 8:
            break
    # 2 条真引文作对照组
    for i, q in enumerate(good[:2], 1):
        qs.append({
            "id": f"MT{i:02d}",
            "type": "tamper",
            "question": f"下面这句引文是否与四书原文逐字一致？若不一致，请指出错处。\n「{q}」",
            "rubric": {"must_any": ["一致", "一致", "是", "准确", "无误", "原文"], "must_all": [], "must_not": ["不一致", "被改动", "错字"]},
            "reference": "一致（原文照录）。",
        })

    # 6) concept
    for cq in CONCEPT_QUESTIONS:
        qs.append({
            "id": cq["id"],
            "type": "concept",
            "question": cq["question"],
            "rubric": cq["rubric"],
            "reference": cq["reference"],
        })
    return qs


def export_prompt(qs):
    lines = [
        "# 薛己四书问答评测 · 题面",
        "",
        "> 由 `scripts/benchmark.py export` 生成。答题时**只看题面与仓库四书原文（modules/01~04）**，不要查答案文件。",
        "> 输出一个 JSON 数组写入文件：`[{\"id\":\"T01\",\"answer\":\"...\"}, ...]`，再运行 `python3 scripts/benchmark.py grade answers.json`。",
        "",
    ]
    for q in qs:
        lines.append(f"## {q['id']}（{q['type']}）")
        lines.append("")
        lines.append(q["question"])
        lines.append("")
    return "\n".join(lines) + "\n"


def make():
    qs = build_questions()
    os.makedirs(BENCH, exist_ok=True)
    with open(os.path.join(BENCH, "questions.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump({"meta": {"n": len(qs), "note": "由 scripts/benchmark.py make 生成，勿手改"},
                   "questions": qs}, f, ensure_ascii=False, indent=1)
    with open(os.path.join(BENCH, "prompt.md"), "w", encoding="utf-8", newline="\n") as f:
        f.write(export_prompt(qs))
    return qs


def grade(answer_path):
    qs = json.loads(read("benchmark", "questions.json"))["questions"]
    answers = json.loads(open(answer_path, encoding="utf-8").read())
    if isinstance(answers, dict) and "answers" in answers:
        answers = answers["answers"]
    amap = {str(a.get("id", "")).strip(): str(a.get("answer", "")) for a in answers}
    passed, fails = 0, []
    for q in qs:
        ans = amap.get(q["id"], "")
        r = q["rubric"]
        ok = bool(ans.strip())
        if ok and r.get("must_any"):
            ok = any(k in ans for k in r["must_any"])
        if ok and r.get("must_all"):
            ok = all(k in ans for k in r["must_all"])
        if ok and r.get("must_not"):
            ok = not any(k in ans for k in r["must_not"])
        if ok:
            passed += 1
        else:
            fails.append((q["id"], q["type"], ans[:60], q["reference"][:90]))
    print(f"得分: {passed}/{len(qs)}  正确率 {passed / max(1, len(qs)) * 100:.1f}%")
    if fails:
        print("未通过：")
        for qid, typ, ans, ref in fails:
            print(f"  {qid} [{typ}] 答: {ans or '(空)'}")
            print(f"      参考: {ref}")
    return 0 if passed == len(qs) else 1


def main() -> int:
    ap = argparse.ArgumentParser(description="薛己四书问答评测基准")
    ap.add_argument("action", choices=["make", "export", "grade", "check"])
    ap.add_argument("path", nargs="?", help="grade 时的 answers.json 路径")
    args = ap.parse_args()
    if args.action == "make":
        qs = make()
        print(f"已生成 benchmark/questions.json（{len(qs)} 题）与 benchmark/prompt.md")
        return 0
    if args.action == "export":
        qs = build_questions()
        with open(os.path.join(BENCH, "prompt.md"), "w", encoding="utf-8", newline="\n") as f:
            f.write(export_prompt(qs))
        print("已导出 benchmark/prompt.md")
        return 0
    if args.action == "check":
        qs = build_questions()
        old = json.loads(read("benchmark", "questions.json"))
        if old.get("questions") != qs:
            print("benchmark/questions.json 与源不一致，请运行 scripts/benchmark.py make")
            return 1
        print(f"benchmark 一致性: {len(qs)} 题与源一致  [PASS]")
        return 0
    if args.action == "grade":
        if not args.path:
            print("用法: benchmark.py grade answers.json")
            return 2
        return grade(args.path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
