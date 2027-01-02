#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
build_site.py — Editorial Notebook 风格静态站组装器（Personal Design Studio）。
保持与 parse_issue / site.json / sw.js / verify_site.py 100% 契约兼容。
"""
import argparse
import hashlib
import io
import json
import os
import re
import sys

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

PALETTE = {
    "生活": ("#B5482F", "#F4EAE4"),
    "科技": ("#2B4C7E", "#E8EEF5"),
    "兴趣": ("#2A6F4E", "#E6F2EC"),
}


def read(path):
    with io.open(path, encoding="utf-8") as f:
        return f.read()


def text_of(html):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", html)).strip()


def parse_issue(path):
    s = read(path)
    info = {"file": os.path.basename(path)}
    m = re.search(r'<span class="badge cat">(.*?)</span>', s, re.S)
    info["cat"] = text_of(m.group(1)) if m else "未分类"
    m = re.search(r'<span class="badge no">第\s*(\d+)\s*期</span>', s)
    info["no"] = int(m.group(1)) if m else None
    m = re.search(r'<span class="badge type"[^>]*>(.*?)</span>', s, re.S)
    info["type"] = text_of(m.group(1)) if m else ""
    m = re.search(r'<span class="badge">(\d{4}-\d{2}-\d{2})[^<]*</span>', s)
    info["date"] = m.group(1) if m else ""
    m = re.search(r'<span class="badge">难度\s*([^<]+)</span>', s)
    info["stars"] = text_of(m.group(1)) if m else ""
    m = re.search(r"<h1>\s*(.*?)\s*<span class=\"zh\">(.*?)</span>", s, re.S)
    if m:
        info["en"] = text_of(m.group(1))
        info["zh"] = text_of(m.group(2))
    else:
        m2 = re.search(r"<title>(.*?)</title>", s, re.S)
        info["en"] = text_of(m2.group(1)) if m2 else info["file"]
        info["zh"] = ""
    m = re.search(r"来源：<b>(.*?)</b>", s, re.S)
    info["source"] = text_of(m.group(1)) if m else ""
    m = re.search(r'<a class="btn-orig" href="([^"]+)"', s)
    info["url"] = m.group(1) if m else ""
    m = re.search(r'<svg class="island".*?</svg>', s, re.S)
    info["island"] = m.group(0) if m else ""
    m = re.search(r'<section class="block" id="lead">(.*?)</section>', s, re.S)
    lead = text_of(m.group(1)) if m else ""
    lead = re.sub(r"^\d*\s*中文导读\s*(?:Editorial Note\s*)?(?:背景\s*)?", "", lead)
    info["desc"] = lead[:125]
    m = re.search(r'<section class="block" id="vocab">(.*?)</section>', s, re.S)
    info["vocab"] = max(0, len(re.findall(r"<tr>", m.group(1) if m else "")) - 1)
    return info


def cat_key(cat):
    for k in PALETTE:
        if k in cat:
            return k
    return "科技"


def patch_backlink(html):
    return html.replace('href="../每日外刊精读主页.html"', 'href="../index.html"')


def card_html(it):
    k = cat_key(it["cat"])
    return f'''      <article class="a-card" data-cat="{k}" data-text="{it['en']} {it['zh']} {it['cat']} {it['source']}">
        <div class="a-meta">
          <span class="a-no">No. {it['no']}</span>
          <span>{it['date']}</span>
          <span class="a-cat c-{k}">{it['cat']}</span>
        </div>
        <h3><a href="issues/{it['file']}">{it['en']}</a></h3>
        <div class="a-zh">{it['zh']}</div>
        <div class="a-foot">
          <span class="a-src">{it['source']}</span>
          <a class="a-link" href="issues/{it['file']}">阅读 →</a>
        </div>
      </article>'''


def today_html(it):
    return f'''      <article class="today">
        <div class="today-txt">
          <div class="badges">
            <span class="badge cat">{it['cat']}</span>
            <span class="badge no">第 {it['no']} 期</span>
            <span class="badge type">{it['type']}</span>
            <span class="badge">{it['date']}</span>
            <span class="badge">难度 {it['stars']}</span>
          </div>
          <h2>{it['en']}</h2>
          <div class="today-zh">{it['zh']}</div>
          <p class="today-desc ds-dropcap">{it['desc']}…</p>
          <div class="today-meta">来源 <b>{it['source']}</b> · {it['vocab']} 个重点词 · 约 15–20 分钟</div>
          <div class="today-btns">
            <a class="btn primary" href="issues/{it['file']}">开始今日精读 →</a>
            <a class="btn ghost" href="{it['url']}" target="_blank" rel="noopener">阅读英文原文 ↗</a>
          </div>
        </div>
        <div class="today-art">{it['island']}</div>
      </article>'''


LAYOUT_CSS = """
*,*::before,*::after{box-sizing:border-box}
html{-webkit-text-size-adjust:100%;text-size-adjust:100%}
body{
  margin:0;
  background-color:var(--ds-bg);
  background-image:var(--ds-canvas-pattern);
  color:var(--ds-text-primary);
  font-family:var(--ds-font-sans);
  line-height:1.72;
  overflow-x:hidden;
  transition:background-color 260ms ease,color 260ms ease;
}
a{color:inherit;text-decoration:none}
a,button{-webkit-tap-highlight-color:transparent}
.wrap{max-width:1120px;margin:0 auto;padding:0 22px}

.topbar{
  position:sticky;top:0;z-index:20;
  background:var(--ds-bg);
  border-bottom:1px solid var(--ds-border-strong);
}
.top-in{max-width:1120px;margin:0 auto;padding:12px 22px;display:flex;align-items:center;justify-content:space-between;gap:14px;flex-wrap:wrap}
.brand{font-family:var(--ds-font-heading);font-size:1.18rem;font-weight:700;letter-spacing:-0.01em}
.brand span{color:var(--ds-accent-alt);font-style:italic;margin-left:2px}
.top-right{display:flex;align-items:center;gap:18px;flex-wrap:wrap}
.top-nav{display:flex;gap:16px;font-family:var(--ds-font-serif);font-size:.92rem;color:var(--ds-text-secondary)}
.top-nav a:hover{color:var(--ds-accent-alt)}
.mode-btn{
  min-height:40px;padding:0 12px;border:1px solid var(--ds-border-strong);border-radius:2px;
  background:transparent;color:var(--ds-text-primary);font-family:var(--ds-font-serif);font-size:.82rem;cursor:pointer;white-space:nowrap;
}
.mode-btn:hover{border-color:var(--ds-accent-alt);color:var(--ds-accent-alt)}

/* Newspaper Masthead */
.masthead{padding:34px 0 22px}
.masthead-in{
  border-top:3px solid var(--ds-text-primary);
  border-bottom:1px solid var(--ds-border-strong);
  padding:24px 0 22px;
  display:flex;align-items:flex-end;justify-content:space-between;gap:24px;flex-wrap:wrap;
}
.eyebrow{
  font-family:var(--ds-font-mono);font-size:.74rem;letter-spacing:.14em;text-transform:uppercase;
  color:var(--ds-accent-alt);margin-bottom:8px;
}
.masthead h1{
  font-family:var(--ds-font-heading);font-size:clamp(1.75rem,3.4vw,2.55rem);
  font-weight:700;line-height:1.15;margin:0 0 8px;letter-spacing:-0.02em;
}
.masthead p{margin:0;color:var(--ds-text-muted);font-family:var(--ds-font-serif);font-style:italic;font-size:.98rem}
.stats{display:flex;gap:22px;flex-wrap:wrap;align-items:baseline}
.stat{text-align:right;min-width:72px}
.stat b{display:block;font-family:var(--ds-font-heading);font-size:1.65rem;line-height:1.1;color:var(--ds-text-primary);font-variant-numeric:tabular-nums}
.stat span{font-family:var(--ds-font-serif);font-size:.8rem;color:var(--ds-text-muted)}

main{padding:20px 0 56px}
.sec-title{
  font-family:var(--ds-font-heading);font-size:1.35rem;font-weight:600;
  margin:30px 0 16px;padding-bottom:8px;
  border-bottom:2px solid var(--ds-text-primary);
  display:flex;align-items:baseline;justify-content:space-between;gap:12px;
}
.sec-title small{font-family:var(--ds-font-serif);font-style:italic;font-size:.84rem;color:var(--ds-text-muted);font-weight:400}

/* Lead Feature (paper layout, zero heavy card box) */
.today{
  display:grid;grid-template-columns:1.32fr .88fr;gap:34px;
  padding:8px 0 26px;border-bottom:1px solid var(--ds-border-strong);align-items:center;
}
.badges{display:flex;flex-wrap:wrap;gap:8px;margin-bottom:14px}
.badge{
  font-family:var(--ds-font-serif);font-style:italic;font-size:.8rem;
  padding:2px 8px;border:1px solid var(--ds-border-strong);border-radius:2px;color:var(--ds-text-secondary);
}
.badge.cat{border-color:var(--ds-accent-alt);color:var(--ds-accent-alt);font-style:normal;font-weight:700}
.badge.no{background:var(--ds-text-primary);color:var(--ds-bg);border-color:var(--ds-text-primary);font-style:normal;font-family:var(--ds-font-mono);font-variant-numeric:tabular-nums;font-size:.76rem}
.badge.type{border-style:dashed;color:var(--ds-accent)}
.today h2{
  font-family:var(--ds-font-heading);font-size:clamp(1.18rem,2vw,1.42rem);
  font-weight:400;font-style:italic;color:var(--ds-text-secondary);line-height:1.36;margin:0 0 8px;
}
.today-zh{
  font-family:var(--ds-font-heading);font-size:clamp(1.55rem,2.8vw,2.1rem);
  font-weight:700;color:var(--ds-text-primary);line-height:1.25;margin-bottom:12px;letter-spacing:-0.015em;
}
.today-desc{margin:0 0 12px;color:var(--ds-text-secondary);font-size:.98rem;line-height:1.82}
.ds-dropcap::first-letter{
  float:left;font-family:var(--ds-font-heading);font-size:2.9em;line-height:.84;
  padding-right:8px;padding-top:3px;color:var(--ds-accent-alt);font-weight:700;
}
.today-meta{font-size:.88rem;color:var(--ds-text-muted);margin-bottom:18px;font-variant-numeric:tabular-nums}
.today-meta b{color:var(--ds-text-primary)}
.today-btns{display:flex;gap:10px;flex-wrap:wrap}
.btn{
  display:inline-flex;align-items:center;gap:6px;min-height:42px;padding:0 18px;
  border-radius:2px;font-weight:600;font-size:.9rem;border:1px solid var(--ds-text-primary);
  transition:background 200ms ease,color 200ms ease;
}
.btn.primary{background:var(--ds-text-primary);color:var(--ds-bg)}
.btn.primary:hover{background:var(--ds-accent-alt);border-color:var(--ds-accent-alt);color:#FAF8F5}
.btn.ghost{background:transparent;color:var(--ds-text-primary);border-color:var(--ds-border-strong)}
.btn.ghost:hover{background:var(--ds-surface-alt);border-color:var(--ds-text-primary)}
.today-art svg{width:100%;height:auto;max-height:290px;display:block}

/* Archive Tools (Underline Tabs + Hairline Search) */
.archive-tools{
  display:flex;gap:16px;flex-wrap:wrap;align-items:center;justify-content:space-between;
  padding-bottom:12px;margin-bottom:22px;border-bottom:1px solid var(--ds-border);
}
#q{
  flex:1 1 240px;max-width:340px;min-height:42px;padding:8px 2px;border:none;border-bottom:1.5px solid var(--ds-border-strong);
  background:transparent;color:var(--ds-text-primary);font:inherit;font-size:16px;border-radius:0;
}
#q:focus{outline:none;border-bottom-color:var(--ds-accent-alt)}
.cat-tabs{display:flex;gap:16px;flex-wrap:wrap}
.cat-btn{
  min-height:42px;display:inline-flex;align-items:center;
  border:none;border-bottom:2px solid transparent;background:transparent;color:var(--ds-text-muted);
  padding:6px 2px;font-family:var(--ds-font-serif);font-size:.94rem;cursor:pointer;
}
.cat-btn:hover{color:var(--ds-text-primary)}
.cat-btn.active{color:var(--ds-text-primary);border-bottom-color:var(--ds-accent-alt);font-weight:700}

/* Editorial Archive Index Grid (Zero shadow Carditis) */
.grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:28px 26px}
.a-card{
  display:flex;flex-direction:column;gap:6px;
  padding:14px 0 18px;border-top:1.5px solid var(--ds-border-strong);
  transition:border-color 200ms ease;
}
.a-card:hover{border-top-color:var(--ds-accent-alt)}
.a-meta{display:flex;justify-content:space-between;align-items:baseline;gap:8px;font-size:.78rem;color:var(--ds-text-muted);font-variant-numeric:tabular-nums}
.a-no{font-family:var(--ds-font-mono);color:var(--ds-accent-alt);font-weight:700}
.a-cat{font-family:var(--ds-font-serif);font-style:italic}
.a-card h3{font-family:var(--ds-font-heading);font-size:1.02rem;font-weight:600;line-height:1.42;margin:2px 0;color:var(--ds-text-primary)}
.a-card h3 a:hover{color:var(--ds-accent-alt)}
.a-zh{font-size:.9rem;color:var(--ds-text-secondary);line-height:1.5}
.a-foot{display:flex;justify-content:space-between;align-items:center;gap:8px;margin-top:auto;padding-top:8px;font-size:.82rem;color:var(--ds-text-muted)}
.a-link{font-family:var(--ds-font-serif);font-style:italic;color:var(--ds-accent);font-weight:700;white-space:nowrap}
.a-link:hover{color:var(--ds-accent-alt)}

.note{
  margin-top:34px;padding:16px 20px;background:var(--ds-bg-secondary);
  border-top:1.5px solid var(--ds-text-primary);border-bottom:1px solid var(--ds-border-strong);
  font-size:.9rem;color:var(--ds-text-secondary);line-height:1.75;
}
footer{
  padding:22px 22px max(40px,calc(24px + env(safe-area-inset-bottom)));text-align:center;color:var(--ds-text-muted);
  font-family:var(--ds-font-serif);font-style:italic;font-size:.84rem;
}
#toTop{
  position:fixed;right:18px;bottom:max(18px,calc(12px + env(safe-area-inset-bottom)));width:44px;height:44px;border-radius:2px;
  border:1px solid var(--ds-text-primary);background:var(--ds-bg);color:var(--ds-text-primary);
  cursor:pointer;display:none;font-size:1.1rem;
}
#toTop.show{display:block}
#toTop:hover{background:var(--ds-text-primary);color:var(--ds-bg)}

@media(max-width:920px){
  .today{grid-template-columns:minmax(0,1fr);gap:20px}
  .today-txt,.today-art{min-width:0;max-width:100%}
  .today-art{order:-1}
  .grid{grid-template-columns:repeat(2,minmax(0,1fr))}
  .stat{text-align:left}
}
@media(max-width:600px){
  .top-in{padding:8px 16px;flex-wrap:nowrap;gap:8px}
  .brand{font-size:1.05rem;white-space:nowrap}
  .brand span{display:none}
  .top-right{gap:10px;flex-wrap:nowrap}
  .top-nav{gap:10px;font-size:.84rem;white-space:nowrap}
  .top-nav a[href="#about"]{display:none}
  .mode-btn{padding:0 9px;font-size:.78rem}
  .wrap{padding:0 16px}
  .masthead{padding-top:20px}
  .stats{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));width:100%;gap:12px 16px}
  .stat{text-align:left;min-width:0}
  .sec-title{flex-wrap:wrap}
  .today-btns .btn{min-height:44px;flex:1 1 auto;justify-content:center}
  #q{flex:1 1 100%;max-width:100%}
  .grid{grid-template-columns:minmax(0,1fr)}
  footer{padding:22px 16px max(40px,calc(24px + env(safe-area-inset-bottom)))}
  #toTop{right:10px;width:40px;height:40px;border-radius:50%;border-color:var(--ds-border-strong);background:color-mix(in srgb,var(--ds-bg) 80%,transparent);backdrop-filter:blur(4px);-webkit-backdrop-filter:blur(4px);opacity:.84}
}
"""

JS = """
(() => {
  const root = document.documentElement;
  const modeBtn = document.getElementById('themeToggle');
  function applyMode(m) {
    root.setAttribute('data-mode', m);
    if (modeBtn) modeBtn.textContent = m === 'dark' ? '☀ 日间纸色' : '☾ 夜间护眼';
  }
  try {
    const saved = localStorage.getItem('dep_mode');
    const sysDark = window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches;
    applyMode(saved || (sysDark ? 'dark' : 'light'));
  } catch (_) { applyMode('light'); }
  if (modeBtn) {
    modeBtn.addEventListener('click', () => {
      const next = root.getAttribute('data-mode') === 'dark' ? 'light' : 'dark';
      applyMode(next);
      try { localStorage.setItem('dep_mode', next); } catch (_) {}
    });
  }

  const q = document.getElementById('q');
  const btns = document.querySelectorAll('.cat-btn');
  const cards = document.querySelectorAll('.a-card');
  let cat = '全部';
  function apply() {
    const kw = (q && q.value || '').trim().toLowerCase();
    cards.forEach(c => {
      const okCat = cat === '全部' || (c.dataset.cat || '') === cat;
      const okKw = !kw || (c.dataset.text || '').toLowerCase().includes(kw);
      c.style.display = okCat && okKw ? '' : 'none';
    });
  }
  if (q) q.addEventListener('input', apply);
  btns.forEach(b => b.addEventListener('click', () => {
    btns.forEach(x => x.classList.remove('active'));
    b.classList.add('active');
    cat = b.dataset.cat || '全部';
    apply();
  }));
  const t = document.getElementById('toTop');
  if (t) {
    addEventListener('scroll', () => t.classList.toggle('show', scrollY > 420), { passive: true });
    t.addEventListener('click', () => scrollTo({ top: 0, behavior: 'smooth' }));
  }
  if ('serviceWorker' in navigator) {
    addEventListener('load', () => navigator.serviceWorker.register('sw.js').catch(() => {}));
  }
})();
"""


def _load_theme_css(root_dir):
    try:
        from scripts.theme_tokens import get_editorial_tokens_css
        from pathlib import Path
        return get_editorial_tokens_css(Path(root_dir))
    except Exception:
        return (
            ':root,[data-theme="editorial-notebook"]{--ds-bg:#FAF8F5;--ds-bg-secondary:#F3EFE8;'
            '--ds-surface:#FFFFFF;--ds-surface-alt:#EFEAE1;--ds-text-primary:#1C1917;--ds-text-secondary:#44403C;'
            '--ds-text-muted:#78716C;--ds-border:#E2DDD3;--ds-border-strong:#C7BFB3;--ds-accent:#2B4C7E;'
            '--ds-accent-alt:#B5482F;--ds-font-heading:Georgia,"Songti SC",serif;'
            '--ds-font-sans:"Microsoft YaHei","PingFang SC",sans-serif;--ds-font-serif:Georgia,"Songti SC",serif;'
            '--ds-font-mono:ui-monospace,Consolas,monospace;--ds-canvas-pattern:none}'
        )


def build_index(issues, title, ledger_note, root_dir=ROOT_DIR):
    issues = sorted(issues, key=lambda x: (x["date"], x["no"] or 0), reverse=True)
    today = issues[0]
    rest = issues[1:]
    cats = ["全部"] + [k for k in PALETTE if any(cat_key(i["cat"]) == k for i in issues)]
    latest_no = max(i["no"] or 0 for i in issues)
    media = sum(1 for i in issues if "媒体稿" in i["type"])
    inst = sum(1 for i in issues if "机构稿" in i["type"])
    cat_btns = "".join(
        f'<button class="cat-btn{" active" if c == "全部" else ""}" data-cat="{c}">{c}</button>' for c in cats
    )
    cards = "\n".join(card_html(i) for i in rest)
    tokens_css = _load_theme_css(root_dir)
    return f'''<!DOCTYPE html>
<html lang="zh-CN" data-theme="editorial-notebook" data-mode="light">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1.0,viewport-fit=cover">
<meta name="theme-color" content="#FAF8F5">
<title>{title} · 六级 / 考研精读库</title>
<link rel="manifest" href="manifest.webmanifest">
<link rel="icon" href="icons/icon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="icons/icon-192.png">
<style>
{tokens_css}
{LAYOUT_CSS}
</style>
</head>
<body>
<header class="topbar"><div class="top-in">
  <a class="brand" href="index.html">{title}<span>· Press</span></a>
  <div class="top-right">
    <nav class="top-nav"><a href="issues/{today['file']}">今日精读</a><a href="#archive">往期归档</a><a href="#about">说明</a></nav>
    <button type="button" class="mode-btn" id="themeToggle" aria-label="切换日间或夜间阅读模式">☾ 夜间护眼</button>
  </div>
</div></header>

<section class="masthead"><div class="wrap"><div class="masthead-in">
  <div>
    <div class="eyebrow">Daily English Press · Editorial Notebook</div>
    <h1>每天一篇英文外刊，拆透词根与长难句</h1>
    <p>面向六级 / 考研水平 · 机构稿与媒体稿交替 · 逐字可核对 · 离线 PWA 可跟读</p>
  </div>
  <div class="stats" aria-label="站点统计">
    <div class="stat"><b>{latest_no}</b><span>已更新期数</span></div>
    <div class="stat"><b>{today['vocab']}</b><span>本期重点词</span></div>
    <div class="stat"><b>{inst}/{media}</b><span>机构 / 媒体</span></div>
    <div class="stat"><b>{len(issues)}</b><span>本站收录</span></div>
  </div>
</div></div></section>

<main class="wrap">
  <h2 class="sec-title">今日精读<small>Front Page · Latest Edition</small></h2>
{today_html(today)}

  <h2 class="sec-title" id="archive">往期归档<small>Archive Index</small></h2>
  <div class="archive-tools">
    <input id="q" type="search" placeholder="检索标题、中文关键词或来源…" aria-label="搜索往期归档">
    <div class="cat-tabs">{cat_btns}</div>
  </div>
  <div class="grid" id="grid">
{cards}
  </div>
  <div class="note" id="about">{ledger_note}</div>
</main>

<footer>{title} · Editorial Notebook ｜ 内容取自公开外刊，逐段引用并附原文链接 · 抓不到原文时只出说明页，绝不编造。</footer>
<button id="toTop" aria-label="回到顶部">↑</button>
<script>{JS}</script>
</body>
</html>
'''


def build_sw(precache):
    h = hashlib.md5(("nf-v2\n" + "\n".join(precache)).encode("utf-8")).hexdigest()[:10]
    body = json.dumps(precache, ensure_ascii=False, indent=2)
    return f'''const CACHE = "dep-v2-{h}";
const PRECACHE = {body};

self.addEventListener("install", (e) => {{
  e.waitUntil(caches.open(CACHE).then((c) => c.addAll(PRECACHE)).then(() => self.skipWaiting()));
}});
self.addEventListener("activate", (e) => {{
  e.waitUntil(caches.keys().then((keys) =>
    Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k)))
  ).then(() => self.clients.claim()));
}});
self.addEventListener("fetch", (e) => {{
  if (e.request.method !== "GET") return;
  const url = new URL(e.request.url);
  if (url.origin !== self.location.origin) return;

  const isHtmlOrFeed =
    e.request.mode === "navigate" ||
    url.pathname.endsWith(".html") ||
    url.pathname.endsWith("/") ||
    url.pathname.endsWith("/site.json");

  if (isHtmlOrFeed) {{
    // Network-First: always show today's latest issue when online; fall back to cache offline.
    e.respondWith(
      fetch(e.request, {{ cache: "no-cache" }})
        .then((resp) => {{
          if (resp && resp.ok) {{
            const copy = resp.clone();
            caches.open(CACHE).then((c) => c.put(e.request, copy));
          }}
          return resp;
        }})
        .catch(() => caches.match(e.request))
    );
    return;
  }}

  // Cache-First with background refresh for static assets (icons, manifest).
  e.respondWith(caches.match(e.request).then((cached) => {{
    const net = fetch(e.request).then((resp) => {{
      if (resp && resp.ok) {{
        const copy = resp.clone();
        caches.open(CACHE).then((c) => c.put(e.request, copy));
      }}
      return resp;
    }}).catch(() => cached);
    return cached || net;
  }}));
}});
'''


MANIFEST = {
    "name": "每日外刊精读",
    "short_name": "外刊精读",
    "description": "六级 / 考研每日英文外刊精读库，Editorial Notebook 离线阅读与词汇四步法。",
    "start_url": "./index.html",
    "scope": "./",
    "display": "standalone",
    "background_color": "#FAF8F5",
    "theme_color": "#1C1917",
    "lang": "zh-CN",
    "icons": [
        {"src": "icons/icon-192.png", "sizes": "192x192", "type": "image/png"},
        {"src": "icons/icon-512.png", "sizes": "512x512", "type": "image/png"},
        {"src": "icons/icon.svg", "sizes": "any", "type": "image/svg+xml"},
    ],
}

ICON_SVG = '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512">
<rect width="512" height="512" rx="92" fill="#1C1917"/>
<rect x="28" y="28" width="456" height="456" rx="68" fill="none" stroke="#E2DDD3" stroke-width="6" opacity="0.35"/>
<polygon points="118,386 218,224 318,386" fill="#2B4C7E"/>
<polygon points="244,386 336,204 440,386" fill="#B5482F"/>
<polygon points="148,386 238,274 328,386" fill="#FAF8F5" opacity="0.88"/>
<circle cx="386" cy="138" r="34" fill="#E07A5F"/>
</svg>
'''


def make_icons(out_dir):
    icon_dir = os.path.join(out_dir, "icons")
    os.makedirs(icon_dir, exist_ok=True)
    with io.open(os.path.join(icon_dir, "icon.svg"), "w", encoding="utf-8") as f:
        f.write(ICON_SVG)
    try:
        from PIL import Image, ImageDraw
    except Exception:
        try:
            from pathlib import Path
            from scripts.build_pwa_icons import build_icons
            build_icons(Path(icon_dir))
            return True
        except Exception:
            return False
    for size in (192, 512):
        im = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        r = size // 6
        d.rounded_rectangle([0, 0, size - 1, size - 1], radius=r, fill="#1C1917")
        s = size / 512.0
        d.polygon([(118 * s, 386 * s), (218 * s, 224 * s), (318 * s, 386 * s)], fill="#2B4C7E")
        d.polygon([(244 * s, 386 * s), (336 * s, 204 * s), (440 * s, 386 * s)], fill="#B5482F")
        d.polygon([(148 * s, 386 * s), (238 * s, 274 * s), (328 * s, 386 * s)], fill="#FAF8F5")
        d.ellipse([352 * s, 104 * s, 420 * s, 172 * s], fill="#E07A5F")
        im.save(os.path.join(icon_dir, "icon-%d.png" % size), "PNG")
    return True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--out", default="site")
    ap.add_argument("--title", default="每日外刊精读")
    args = ap.parse_args()

    root = os.path.abspath(args.root)
    src = os.path.join(root, "issues")
    if not os.path.isdir(src):
        sys.exit("找不到 issues/ 目录：%s" % src)
    out = os.path.abspath(args.out)

    files = sorted(f for f in os.listdir(src) if f.endswith(".html"))
    issues = []
    notices = []
    for f in files:
        if "今日未出稿说明" in f or "暂停说明" in f:
            notices.append(f)
            continue
        it = parse_issue(os.path.join(src, f))
        if not it["no"]:
            print("跳过（没有期号徽章）：", f)
            continue
        issues.append(it)
    if not issues:
        sys.exit("issues/ 里没有可识别的精读页")

    os.makedirs(os.path.join(out, "issues"), exist_ok=True)
    for it in issues:
        html = patch_backlink(read(os.path.join(src, it["file"])))
        with io.open(os.path.join(out, "issues", it["file"]), "w", encoding="utf-8", newline="") as f:
            f.write(html)
    for nf in notices:
        html = patch_backlink(read(os.path.join(src, nf)))
        with io.open(os.path.join(out, "issues", nf), "w", encoding="utf-8", newline="") as f:
            f.write(html)

    valid_out_files = {i["file"] for i in issues} | set(notices)
    for existing in os.listdir(os.path.join(out, "issues")):
        if existing.endswith(".html") and existing not in valid_out_files:
            os.remove(os.path.join(out, "issues", existing))

    nos = sorted(i["no"] for i in issues)
    latest_date = max(i["date"] for i in issues)
    latest_notice = None
    for nf in sorted(notices, reverse=True):
        m_dt = re.match(r"^(\d{4}-\d{2}-\d{2})-", nf)
        if m_dt and m_dt.group(1) > latest_date:
            latest_notice = (m_dt.group(1), nf)
            break

    missing = [n for n in range(1, max(nos) + 1) if n not in nos]
    note = (
        "本站由 issues/ 目录自动生成：首页卡片、归档、预缓存清单均来自页面本身与 data/ledger.csv。"
        "每期逐段引用公开外刊并附原文链接；抓不到原文时只出说明页，绝不编造。"
    )
    if missing:
        gaps = []
        start = prev = missing[0]
        for n in missing[1:]:
            if n == prev + 1:
                prev = n
            else:
                gaps.append((start, prev))
                start = prev = n
        gaps.append((start, prev))
        note += " 注意：当前缺第 " + "、".join(
            ("%d" % a) if a == b else ("%d–%d" % (a, b)) for a, b in gaps
        ) + " 期（本机补齐后重跑 build_site.py 即自动纳入）。"

    index = build_index(issues, args.title, note, root_dir=root)
    if latest_notice:
        n_date, n_file = latest_notice
        banner = (
            f'<div class="note" style="margin:0 0 18px;border-top-color:#B5482F;">'
            f'<b>今日暂无（{n_date}）：</b>未能抓到符合取证与版权标准的外刊原文，绝不编造。'
            f'<a href="issues/{n_file}" style="color:#B5482F;font-weight:700;margin-left:6px;">查看今日未出稿说明 →</a></div>\n'
        )
        index = index.replace('<h2 class="sec-title">今日精读<small>Front Page · Latest Edition</small></h2>\n', '<h2 class="sec-title">今日精读<small>Front Page · Latest Edition</small></h2>\n' + banner, 1)
    with io.open(os.path.join(out, "index.html"), "w", encoding="utf-8", newline="") as f:
        f.write(index)

    with io.open(os.path.join(out, "manifest.webmanifest"), "w", encoding="utf-8") as f:
        json.dump(MANIFEST, f, ensure_ascii=False, indent=2)
    icons_ok = make_icons(out)

    precache = ["./", "./index.html", "./manifest.webmanifest", "./icons/icon.svg"]
    if icons_ok:
        precache += ["./icons/icon-192.png", "./icons/icon-512.png"]
    precache += ["./issues/" + i["file"] for i in sorted(issues, key=lambda x: x["no"])]
    with io.open(os.path.join(out, "sw.js"), "w", encoding="utf-8") as f:
        f.write(build_sw(precache))

    manifest = {
        "generated_at": __import__("datetime").datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "title": args.title,
        "issues": len(issues),
        "latest": max(nos),
        "missing": missing,
        "precache_entries": len(precache),
        "files": [
            {
                "no": i["no"],
                "date": i["date"],
                "file": i["file"],
                "md5": hashlib.md5(read(os.path.join(out, "issues", i["file"])).encode("utf-8")).hexdigest(),
                "vocab": i["vocab"],
                "url": i["url"],
            }
            for i in sorted(issues, key=lambda x: x["no"])
        ],
    }
    with io.open(os.path.join(out, "site.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)

    print("issues: %d 期（第 %d–%d 期）" % (len(issues), min(nos), max(nos)))
    if missing:
        print("缺期：", missing)
    print("precache: %d 条" % len(precache))
    print("输出：", out)


if __name__ == "__main__":
    main()
