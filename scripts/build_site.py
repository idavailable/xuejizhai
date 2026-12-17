#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""离线检索站生成器：把四书原文 + 医案 + 方剂频次打成单文件静态页 site/index.html

特性：
  - 纯静态单文件（内嵌数据），无外部依赖、无网络请求，可直接双击打开或挂 Cloudflare Pages
  - 三个视图：四书原文（分卷分节）/ 医案检索（737 行，按书与关键词过滤）/ 方剂频次
  - 原文与医案共用全局搜索框，命中词高亮

用法：
    python3 scripts/build_site.py            # 生成 site/index.html
    python3 scripts/build_site.py --check    # 校验 site/ 与源一致（CI 用）
"""
import argparse
import glob
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.path.join(ROOT, "site")
OUT = os.path.join(SITE, "index.html")

BOOKS = [
    ("01", "内科摘要", "2 卷 · 21 症 · 213 案", "modules/01-neike-zhaiyao.md"),
    ("02", "外科枢要", "4 卷 · 52 治验节 · 276 案", "modules/02-waike-shuyao.md"),
    ("03", "女科撮要", "2 卷 · 30 病名 · 184 案", "modules/03-nvke-cuoyao.md"),
    ("04", "正体类要", "2 卷 · 主治大法 12 条 · 89 案", "modules/04-zhengtileiyao.md"),
]

TEMPLATE = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>薛立斋 · 四书检索</title>
<style>
:root{
  --bg:#f7f4ee; --panel:#fffdf8; --ink:#2b2622; --muted:#8a7f73; --line:#e2d9cb;
  --accent:#8b3a2b; --accent-soft:#f3e2da; --mark:#ffe08a; --radius:10px;
}
*{box-sizing:border-box}
html,body{margin:0;padding:0;background:var(--bg);color:var(--ink);
  font-family:"Noto Serif SC","Songti SC","SimSun",serif;}
body{line-height:1.75}
header{position:sticky;top:0;z-index:10;background:rgba(247,244,238,.96);
  border-bottom:1px solid var(--line);padding:14px 20px 10px}
.hd{display:flex;flex-wrap:wrap;align-items:baseline;gap:10px 18px;max-width:1180px;margin:0 auto}
h1{font-size:20px;margin:0;letter-spacing:.04em;font-weight:700}
.sub{color:var(--muted);font-size:13px}
.stats{color:var(--accent);font-size:13px}
.tabs{display:flex;gap:6px;margin:12px auto 0;max-width:1180px;flex-wrap:wrap}
.tab{border:1px solid var(--line);background:var(--panel);color:var(--ink);
  padding:6px 14px;border-radius:999px;cursor:pointer;font-size:14px;font-family:inherit}
.tab.active{background:var(--accent);border-color:var(--accent);color:#fff}
.searchbar{max-width:1180px;margin:10px auto 0;display:flex;gap:8px}
.searchbar input{flex:1;padding:9px 12px;border:1px solid var(--line);border-radius:var(--radius);
  font-size:15px;font-family:inherit;background:var(--panel)}
.searchbar input:focus{outline:2px solid var(--accent-soft);border-color:var(--accent)}
.hint{max-width:1180px;margin:6px auto 0;color:var(--muted);font-size:12px}
main{max-width:1180px;margin:14px auto 60px;padding:0 20px}
.view{display:none}
.view.active{display:block}
.split{display:grid;grid-template-columns:300px 1fr;gap:16px}
@media(max-width:860px){.split{grid-template-columns:1fr}}
.side{background:var(--panel);border:1px solid var(--line);border-radius:var(--radius);padding:10px;max-height:76vh;overflow:auto}
.chips{display:flex;flex-wrap:wrap;gap:6px;margin-bottom:8px}
.chip{border:1px solid var(--line);background:var(--panel);border-radius:999px;
  padding:3px 10px;font-size:12px;cursor:pointer;font-family:inherit;color:var(--ink)}
.chip.active{background:var(--accent-soft);border-color:var(--accent);color:var(--accent)}
.sec{border-top:1px solid var(--line);padding:7px 6px;cursor:pointer;font-size:14px;display:flex;justify-content:space-between;gap:8px}
.sec:first-of-type{border-top:0}
.sec:hover{background:var(--accent-soft)}
.sec.active{background:var(--accent-soft);color:var(--accent);font-weight:600}
.sec small{color:var(--muted);font-size:11px;white-space:nowrap}
.reader{background:var(--panel);border:1px solid var(--line);border-radius:var(--radius);padding:18px 22px;min-height:60vh;max-height:76vh;overflow:auto}
.reader h2{font-size:17px;margin:0 0 4px;letter-spacing:.03em}
.reader .meta{color:var(--muted);font-size:12px;margin-bottom:12px}
.reader p{margin:0 0 .55em;font-size:16px;text-align:justify}
.reader .empty{color:var(--muted)}
.hitlist .sec{display:block}
mark{background:var(--mark);padding:0 1px;border-radius:2px}
table{width:100%;border-collapse:collapse;background:var(--panel);border:1px solid var(--line);
  border-radius:var(--radius);overflow:hidden;font-size:14px}
th,td{padding:7px 9px;border-bottom:1px solid var(--line);vertical-align:top;text-align:left}
th{background:var(--accent-soft);font-weight:600;white-space:nowrap}
td.id{white-space:nowrap;color:var(--muted);font-size:12px}
tr:last-child td{border-bottom:0}
.tablewrap{overflow-x:auto;border-radius:var(--radius)}
.filters{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin-bottom:10px}
.filters select{padding:5px 8px;border:1px solid var(--line);border-radius:8px;background:var(--panel);
  font-size:13px;font-family:inherit;color:var(--ink)}
.count{color:var(--muted);font-size:12px}
.bar{display:inline-block;height:9px;background:var(--accent);border-radius:2px;vertical-align:middle;margin-right:6px;opacity:.75}
.fnum{font-variant-numeric:tabular-nums;text-align:right;white-space:nowrap}
footer{max-width:1180px;margin:0 auto 30px;padding:0 20px;color:var(--muted);font-size:12px}
.more{display:block;width:100%;margin:8px 0;padding:7px;border:1px dashed var(--line);background:var(--panel);
  border-radius:8px;cursor:pointer;font-family:inherit;color:var(--accent)}
@media(prefers-color-scheme:dark){
  :root{--bg:#1d1a17;--panel:#26221e;--ink:#e9e2d8;--muted:#a29788;--line:#3a342d;--accent:#e08b76;--accent-soft:#3a2a25;--mark:#6b5a1c}
}
</style>
</head>
<body>
<header>
  <div class="hd">
    <h1>薛立斋 · 四书检索</h1>
    <span class="sub">《内科摘要》《外科枢要》《女科撮要》《正体类要》</span>
    <span class="stats" id="topstats"></span>
  </div>
  <nav class="tabs">
    <button class="tab active" data-view="text">四书原文</button>
    <button class="tab" data-view="cases">医案检索</button>
    <button class="tab" data-view="formulas">方剂频次</button>
  </nav>
  <div class="searchbar">
    <input id="q" type="search" placeholder="搜原文或医案：如 补中益气、朝夕、吐痰、殁…" autocomplete="off">
  </div>
  <div class="hint" id="hint">离线单页 · 数据内嵌 · 供中医文献研究，不构成诊疗建议</div>
</header>
<main>
  <section class="view active" id="view-text">
    <div class="split">
      <aside class="side">
        <div class="chips" id="bookchips"></div>
        <div id="seclist"></div>
      </aside>
      <article class="reader" id="reader"><p class="empty">从左侧选一节，或在上方搜索。</p></article>
    </div>
  </section>
  <section class="view" id="view-cases">
    <div class="filters">
      <select id="fbook"></select>
      <input id="ftext" type="search" placeholder="在医案中过滤：患者 / 判 / 方 / 效" style="padding:5px 8px;border:1px solid var(--line);border-radius:8px;font-family:inherit;font-size:13px;min-width:220px">
      <span class="count" id="casecount"></span>
    </div>
    <div class="tablewrap"><table>
      <thead><tr><th>id</th><th>书</th><th>门类</th><th>患者</th><th>判</th><th>方</th><th>效</th></tr></thead>
      <tbody id="casetbody"></tbody>
    </table></div>
    <button class="more" id="morecases" hidden>显示更多</button>
  </section>
  <section class="view" id="view-formulas">
    <p class="count" id="fnote"></p>
    <div class="tablewrap"><table>
      <thead><tr><th>方</th><th>语料次数</th><th>医案方栏行数</th><th>代表案 id</th></tr></thead>
      <tbody id="formtbody"></tbody>
    </table></div>
  </section>
</main>
<footer>
  数据源：<code>modules/01~04</code>（公版古籍电子本，简体，缺字不径改）、<code>data/cases.json</code>（737 行医案）、<code>data/formulas.json</code>。
  由 <code>scripts/build_site.py</code> 生成，勿手改。
</footer>
<script id="data" type="application/json">/*__DATA__*/</script>
<script>
"use strict";
const DATA = JSON.parse(document.getElementById('data').textContent);
const state = {view:'text', book:'01', sec:null, q:'', limit:120};
const $ = s => document.querySelector(s);
const esc = s => String(s).replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
function hl(s, q){
  s = esc(s);
  if(!q) return s;
  const re = new RegExp(q.replace(/[.*+?^${}()|[\]\\]/g,'\\$&'),'gi');
  return s.replace(re, m => '<mark>'+m+'</mark>');
}
function bookName(id){ const b = DATA.books.find(x=>x.id===id); return b ? b.name : id; }
function topStats(){
  const c = DATA.cases.length;
  $('#topstats').textContent = DATA.chars.toLocaleString() + ' 字 · ' + c + ' 案行 · ' + DATA.formulas.length + ' 方';
}
/* ---------------- 原文 ---------------- */
let filtered = null;
function renderChips(){
  const box = $('#bookchips');
  const all = document.createElement('button');
  all.className = 'chip' + (state.book==='all' ? ' active' : '');
  all.textContent = '全部';
  all.onclick = () => { state.book='all'; renderSeclist(); };
  box.innerHTML = '';
  box.appendChild(all);
  DATA.books.forEach(b => {
    const el = document.createElement('button');
    el.className = 'chip' + (state.book===b.id ? ' active' : '');
    el.textContent = b.name;
    el.onclick = () => { state.book=b.id; renderSeclist(); };
    box.appendChild(el);
  });
}
function renderSeclist(){
  renderChips();
  const q = state.q.trim();
  const list = $('#seclist');
  list.className = q ? 'hitlist' : '';
  let items = [];
  DATA.books.forEach(b => {
    if(state.book!=='all' && state.book!==b.id) return;
    b.sections.forEach((s, i) => {
      const hay = s.title + '\n' + s.text;
      let count = 0;
      if(q){
        const re = new RegExp(q.replace(/[.*+?^${}()|[\]\\]/g,'\\$&'),'gi');
        count = (hay.match(re) || []).length;
        if(!count) return;
      }
      items.push({b, s, key:b.id+'-'+i, count});
    });
  });
  if(q) items.sort((x,y)=> y.count - x.count);
  if(!items.length){ list.innerHTML = '<p class="count" style="padding:8px">没有命中的篇章。</p>'; $('#reader').innerHTML='<p class="empty">没有命中的篇章。</p>'; return; }
  list.innerHTML = '';
  items.forEach(it => {
    const d = document.createElement('div');
    d.className = 'sec' + (state.sec===it.key ? ' active' : '');
    d.innerHTML = '<span>'+esc(it.s.title)+'</span><small>'+(q ? it.count+' 处' : esc(it.b.name))+'</small>';
    d.onclick = () => { state.sec = it.key; renderSeclist(); renderReader(it); };
    list.appendChild(d);
  });
  if(!state.sec || !items.some(x=>x.key===state.sec)){
    state.sec = items[0].key; renderReader(items[0]); renderSeclist();
  }
}
function renderReader(it){
  const q = state.q.trim();
  const paras = it.s.text.split(/\n+/).map(l => l.trim()).filter(Boolean);
  let html = '<h2>'+esc(it.s.title)+'</h2><div class="meta">'+esc(it.b.name)+' · '+(it.s.vol||'')+'</div>';
  if(it.s.sub) html += '<p class="meta" style="margin-bottom:6px">'+esc(it.s.sub)+'</p>';
  if(q){
    const re = new RegExp(q.replace(/[.*+?^${}()|[\]\\]/g,'\\$&'),'i');
    const hits = paras.filter(p => re.test(p));
    html += hits.map(p => '<p>'+hl(p, q)+'</p>').join('') || '<p class="empty">本段无命中</p>';
  }else{
    html += paras.map(p => '<p>'+esc(p)+'</p>').join('');
  }
  $('#reader').innerHTML = html;
  $('#reader').scrollTop = 0;
}
/* ---------------- 医案 ---------------- */
function renderCaseFilters(){
  const sel = $('#fbook');
  if(sel.options.length) return;
  sel.innerHTML = '<option value="all">全部书</option>' + DATA.books.map(b=>'<option value="'+b.id+'">'+esc(b.name)+'</option>').join('');
  sel.onchange = () => { state.limit = 120; renderCases(); };
  $('#ftext').oninput = () => { state.limit = 120; renderCases(); };
}
function caseRows(){
  const bk = $('#fbook').value || 'all';
  const q = $('#q').value.trim();
  const ft = $('#ftext').value.trim();
  const lo = ft.toLowerCase();
  return DATA.cases.filter(c => {
    if(bk!=='all' && c.book !== bookName(bk)) return false;
    const hay = [c.patient,c.judgment,c.formula,c.outcome,c.section].join('\n');
    if(q && !hay.includes(q)) return false;
    if(lo && !hay.toLowerCase().includes(lo)) return false;
    return true;
  });
}
function renderCases(){
  const rows = caseRows();
  const q = $('#q').value.trim();
  $('#casecount').textContent = '命中 ' + rows.length + ' / ' + DATA.cases.length + ' 条';
  const show = rows.slice(0, state.limit);
  $('#casetbody').innerHTML = show.map(c =>
    '<tr><td class="id">'+esc(c.id)+'</td><td>'+esc(c.book)+'</td><td>'+esc(c.section.replace(/^[一二三四五六七八九十]+、/,''))+'</td><td>'+hl(c.patient,q)+'</td><td>'+hl(c.judgment,q)+'</td><td>'+hl(c.formula,q)+'</td><td>'+hl(c.outcome,q)+'</td></tr>'
  ).join('');
  $('#morecases').hidden = rows.length <= state.limit;
  $('#morecases').textContent = '显示更多（还有 ' + Math.max(0, rows.length - state.limit) + ' 条）';
}
/* ---------------- 方剂 ---------------- */
function renderFormulas(){
  $('#fnote').textContent = '语料次数 = 四书原文子串出现次数（长名优先掩码）；医案方栏行数 = 医案「方」列含该方的行数。两种口径不可相加。';
  const max = Math.max(...DATA.formulas.map(f=>f.corpus_mentions), 1);
  $('#formtbody').innerHTML = DATA.formulas.slice(0,60).map(f =>
    '<tr><td>'+esc(f.name)+'</td><td class="fnum"><span class="bar" style="width:'+Math.round(f.corpus_mentions/max*150)+'px"></span>'+f.corpus_mentions+'</td><td class="fnum">'+f.case_rows+'</td><td>'+esc(f.example_ids.join('、'))+'</td></tr>'
  ).join('');
}
/* ---------------- 事件 ---------------- */
document.querySelectorAll('.tab').forEach(t => t.onclick = () => {
  document.querySelectorAll('.tab').forEach(x=>x.classList.remove('active'));
  document.querySelectorAll('.view').forEach(x=>x.classList.remove('active'));
  t.classList.add('active');
  state.view = t.dataset.view;
  $('#view-'+state.view).classList.add('active');
  $('#hint').textContent = state.view==='cases'
    ? '医案为表格概述；「」引号内才是原文（见 cases/*.md）。'
    : (state.view==='formulas' ? '方剂频次来自 scripts/stats.py 同口径复算。' : '离线单页 · 数据内嵌 · 供中医文献研究，不构成诊疗建议');
  sync();
});
$('#q').addEventListener('input', () => { state.q = $('#q').value; if(state.view==='text') renderSeclist(); else renderCases(); });
$('#morecases').onclick = () => { state.limit += 200; renderCases(); };
function sync(){
  if(state.view==='text') renderSeclist();
  else if(state.view==='cases') renderCases();
  else renderFormulas();
}
renderCaseFilters();
topStats();
renderChips();
renderSeclist();
</script>
</body>
</html>
"""


def build_data():
    books = []
    chars = 0
    for bid, name, sub, rel in BOOKS:
        raw = open(os.path.join(ROOT, rel), encoding="utf-8").read()
        chars += len(re.findall(r"[\u4e00-\u9fff]", raw))
        sections = []
        vol = ""
        cur = None
        in_header_note = True
        for line in raw.split("\n"):
            s = line.rstrip()
            if s.startswith("# "):
                continue
            if s.startswith("## "):
                vol = s[3:].strip()
                cur = None
                continue
            if not s.strip() or s.strip() == "---":
                continue
            if bid == "02":
                # 外科枢要：病症标题是纯文本「论XXX（一）」，卷四方药为 ### 标题
                if s.startswith("### ") and "治验" in s:
                    # 「治验」并入所属论，不单立节（避免侧栏出现几十个同名「治验」）
                    if cur is not None:
                        cur["text"].append("治验")
                    continue
                if re.match(r"^论.+（[一二三四五六七八九十]+）$", s.strip()) or s.startswith("### "):
                    cur = {"book": bid, "vol": vol, "title": s.strip().lstrip("#").strip(), "text": []}
                    sections.append(cur)
                    continue
            else:
                if s.startswith("### "):
                    cur = {"book": bid, "vol": vol, "title": s[4:].strip(), "text": []}
                    sections.append(cur)
                    continue
            if cur is None:
                # 卷首序/说明文字归入该卷「卷首」
                if vol:
                    cur = {"book": bid, "vol": vol, "title": vol + " · 卷首", "text": []}
                    sections.append(cur)
                else:
                    continue
            cur["text"].append(s.strip())
        for sec in sections:
            sec["text"] = "\n".join(sec["text"])
        books.append({"id": bid, "name": name, "sub": sub, "sections": sections})
    cases = json.loads(open(os.path.join(ROOT, "data", "cases.json"), encoding="utf-8").read())["cases"]
    formulas = json.loads(open(os.path.join(ROOT, "data", "formulas.json"), encoding="utf-8").read())["formulas"]
    slim_cases = [{k: c[k] for k in ("id", "book", "section", "patient", "judgment", "formula", "outcome")} for c in cases]
    slim_forms = [{k: f[k] for k in ("name", "corpus_mentions", "case_rows", "example_ids")} for f in formulas]
    return {"books": books, "cases": slim_cases, "formulas": slim_forms, "chars": chars}


def render_html():
    data = build_data()
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    payload = payload.replace("</", "<\\/").replace("<!--", "<\\!--")
    return TEMPLATE.replace("/*__DATA__*/", payload)


def main() -> int:
    ap = argparse.ArgumentParser(description="生成离线检索站 site/index.html")
    ap.add_argument("--check", action="store_true", help="校验 site/ 与源一致")
    args = ap.parse_args()
    html = render_html()
    if args.check:
        if not os.path.exists(OUT) or open(OUT, encoding="utf-8").read() != html:
            print("site/index.html 与源不一致，请运行 scripts/build_site.py")
            return 1
        print("site 一致性: index.html 与源一致  [PASS]")
        return 0
    os.makedirs(SITE, exist_ok=True)
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        f.write(html)
    print(f"已生成 site/index.html（{len(html.encode('utf-8')) // 1024} KB）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
