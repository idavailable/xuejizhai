# 薛立斋 · 四书思维技能

> ⚠️ **仅供中医文献与学术方法研究，不构成诊疗建议，不提供处方与剂量。**

[![Version](https://img.shields.io/badge/版本-V0.3.3-blue)](CHANGELOG.md)
[![Corpus](https://img.shields.io/badge/语料-四书%2013万字-orange)]()
[![Coverage](https://img.shields.io/badge/15维度-14%2F15-green)]()

把明代医家**薛己（薛立斋）**的《内科摘要》《外科枢要》《女科撮要》《正体类要》，蒸馏成可被 AI 调用的人物技能。

## 先破一个成见

"薛立斋只会温补"——四书用方频次不支持这句话：

| 方 | 次 | 方 | 次 |
|---|--:|---|--:|
| 补中益气 | 388 | 逍遥 | 117 |
| **六味地黄** | **196** | **八味地黄** | **114** |
| 四物 | 147 | 四君 | 68 |

六味（滋阴）多于八味（温阳）；四物（血）多于四君（气）。他的第一方是补中益气，不是桂附。

## 三条要点

1. **脾胃为五脏根本**，且直接推出"黄柏知母不宜轻用，恐复伤胃气"。
2. **朝夕分补不是固定方对**：三例三配法，是"一天分两段各治一条线"的时间结构。
3. **外科伤科皆从内治**：《正体类要》主治大法全落内科，"若行克伐，则虚者益虚，滞者益滞，祸不旋踵"。

## 语料来源

| 书 | 来源 |
|---|---|
| 内科摘要 | cmedalib `oldTCMBooks/902.htm` |
| 外科枢要 | cmedalib `oldTCMBooksA/081.htm` |
| 女科撮要 | cmedalib `oldTCMBooks/906.htm` |
| 正体类要 | cmedalib `oldTCMBooksA/319.htm` |

四书均为公版古籍；电子文本来自上述站点（该站标注"只作自学研究"）。本仓库保存目的是文本校勘与引文校验，如权利人异议即移除 `modules/`。

## 安装

```bash
git clone https://github.com/idavailable/xuejizhai.git ~/.workbuddy/skills/xuejizhai
# 或
cp -r xuejizhai ~/.workbuddy/skills/xuejizhai
```

自检：

```bash
cd ~/.workbuddy/skills/xuejizhai
python3 scripts/verify_all.py        # 一键全量校验
```

也可单跑：`health_check.py`、`check_quotes.py`、`stats.py --check`、`validate_index.py`、`validate_keyword_refs.py`、`audit_truncation.py`。

## 数据、研究与评测

| 目录/文件 | 内容 | 生成命令 |
|---|---|---|
| `data/cases.json` | 结构化医案 737 行（id／书／卷／门类／患者／判／方／效） | `python3 scripts/build_data.py` |
| `data/formulas.json` | 方剂索引：语料次数、医案方栏行数、代表案 | 同上 |
| `data/patterns.json` | 证—方映射（复见证型 ≥2 条） | 同上 |
| `data/stats.json` | 各书条数、转归关键词、语料用方频次 | 同上 |
| `reports/formulas.md` 等 4 份 | 方剂／证方映射／转归分布／校勘残迹 | `python3 scripts/study.py --all` |
| `benchmark/questions.json` + `prompt.md` + `rubrics.md` | 49 题问答基准（溯源、频次、比较、转归、篡改检测、反成见）与评分标准表 | `python3 scripts/benchmark.py make` |
| `site/index.html` | 离线单页检索站（四书原文分节浏览 + 医案过滤 + 方剂频次） | `python3 scripts/build_site.py` |

引文溯源：`python3 scripts/study.py --trace "非滋化源"` → 打印 `modules/xx.md:行号` 与上下文。
评测：`python3 scripts/benchmark.py export` 出题面；作答后 `python3 scripts/benchmark.py grade answers.json` 自动判分。

进度：内科（213 案）、伤科（84 案，64 节）、女科（184 条）、外科（276 案）已逐案全录，合计 757 案；《外科枢要》卷四 150 方未逐方抄录（原文见 `modules/02`）。

## 覆盖率 14/15

缺：9 生平（生卒无确考）；15 功法不适用。
**v0.2.0 补齐**：7 饮食（`references/11`）、8 条辨框架（`references/41`）。

## 许可

代码与方法 MIT；`modules/` 古籍原文属公有领域，不适用 MIT。
