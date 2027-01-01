#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
build_site.py — 把 issues/ 里的精读页组装成一个可直接部署的静态站（GitHub Pages / 任意静态托管）。

用法（在本机项目根目录）：
    python tools/build_site.py --root . --out site
    python tools/build_site.py --root . --out site --title "每日外刊精读"

产出：
    site/index.html              首页（今日卡 + 全部归档 + 搜索/分类筛选 + PWA 注册）
    site/issues/*.html           精读页副本（返回主页链接改成 ../index.html）
    site/sw.js                   预缓存清单（条目数 = 首页 + 全部期数 + 图标）
    site/manifest.webmanifest    可安装
    site/icons/icon-192.png / icon-512.png / icon.svg
    site/site.json               本次构建清单（期号、文件、字数、MD5），供校验脚本用

纪律：
  * 首页不手写，全部从精读页里解析出来；
  * 期号取自页面徽章，不用文件数猜；
  * 缺期（例如第 1–14 期还没拷进来）会如实显示为缺口，不编造。
"""
import argparse
import hashlib
import io
import json
import os
import re
import sys

PALETTE = {
    "生活": ("#e0804c", "#f6e2d3"),
    "科技": ("#3f7d8c", "#d9e8e8"),
    "兴趣": ("#8a6b3f", "#eadfca"),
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
    lead = re.sub(r"^\d*\s*中文导读\s*", "", lead)
    info["desc"] = lead[:110]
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


def short_stars(stars):
    return stars.replace("★", "★").replace("☆", "☆")


def card_html(it):
    k = cat_key(it["cat"])
    return f'''      <article class="a-card" data-cat="{k}" data-text="{it['en']} {it['zh']} {it['cat']}">
        <div class="a-art c-{k}" aria-hidden="true">
          <svg viewBox="0 0 120 76"><use href="#mini"/></svg>
        </div>
        <div class="a-body">
          <div class="a-meta"><span class="a-no">第 {it['no']} 期</span><span>{it['date']}</span><span>{it['cat']}</span></div>
          <h3>{it['en']}</h3>
          <div class="a-zh">{it['zh']}</div>
          <div class="a-foot"><span>{it['source']}</span><a class="a-link" href="issues/{it['file']}">开始阅读 →</a></div>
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
            <span class="badge">难度 {short_stars(it['stars'])}</span>
          </div>
          <h2>{it['en']}</h2>
          <div class="today-zh">{it['zh']}</div>
          <p class="today-desc">{it['desc']}</p>
          <div class="today-meta">来源 <b>{it['source']}</b> · {it['vocab']} 个重点词 · 约 15 分钟</div>
          <div class="today-btns">
            <a class="btn primary" href="issues/{it['file']}">开始今日精读</a>
            <a class="btn ghost" href="{it['url']}" target="_blank" rel="noopener">阅读英文原文 ↗</a>
          </div>
        </div>
        <div class="today-art">{it['island']}</div>
      </article>'''


CSS = """
:root{
  --deep:#123038; --deep2:#1b4450; --teal:#3f7d8c; --orange:#e0804c;
  --paper:#f6f2e9; --card:#fffdf9; --ink:#1e2d31; --muted:#56686e; --line:#dcd4c4;
  --serif:Georgia,"Songti SC","STSong",serif;
  --sans:"Microsoft YaHei","PingFang SC",sans-serif;
}
*,*::before,*::after{box-sizing:border-box}
body{margin:0;background:var(--paper);color:var(--ink);font-family:var(--sans);line-height:1.65;overflow-x:hidden}
a{color:inherit;text-decoration:none}
.topbar{background:var(--deep);color:var(--paper);border-bottom:3px solid var(--orange);position:sticky;top:0;z-index:20}
.top-in{max-width:1120px;margin:0 auto;padding:12px 20px;display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap}
.brand{font-family:var(--serif);font-size:1.16rem;font-weight:700;display:flex;align-items:center;gap:8px}
.brand i{width:10px;height:10px;border-radius:50%;background:var(--orange);display:inline-block}
.top-nav{display:flex;gap:16px;font-size:.95rem;color:#cfe0e1}
.top-nav a:hover{color:#fff}
.wrap{max-width:1120px;margin:0 auto;padding:0 20px}
.hero{background:var(--deep);color:var(--paper);border-bottom:3px solid var(--orange);padding:34px 0 30px}
.hero h1{font-family:var(--serif);font-size:clamp(1.5rem,3.4vw,2.2rem);margin:0 0 8px;line-height:1.3}
.hero p{margin:0;color:#cfe0e1;font-size:.98rem}
.stats{display:flex;gap:12px;margin-top:20px;flex-wrap:wrap}
.stat{background:rgba(255,255,255,.07);border:1px solid rgba(255,255,255,.16);border-radius:12px;padding:10px 18px;min-width:120px}
.stat b{display:block;font-family:var(--serif);font-size:1.5rem;color:#f7c99a;line-height:1.2}
.stat span{font-size:.82rem;color:#cfe0e1}
main{padding:26px 0 40px}
.sec-title{font-family:var(--serif);font-size:1.3rem;margin:26px 0 14px;display:flex;align-items:center;gap:10px}
.sec-title::before{content:"";width:6px;height:22px;border-radius:3px;background:var(--orange)}
.today{display:grid;grid-template-columns:1.25fr .95fr;gap:20px;background:var(--card);border:1px solid var(--line);border-radius:16px;padding:24px;box-shadow:0 10px 26px rgba(18,48,56,.07)}
.badges{display:flex;flex-wrap:wrap;gap:8px;margin-bottom:14px}
.badge{font-size:.8rem;padding:4px 10px;border-radius:999px;border:1px solid var(--line);color:var(--muted);background:#fff}
.badge.cat{background:var(--orange);color:#3a2214;border-color:transparent;font-weight:700}
.badge.no{background:var(--deep);color:#f7c99a;border-color:transparent}
.badge.type{border-style:dashed;color:var(--teal)}
.today h2{font-family:var(--serif);font-size:clamp(1.35rem,2.6vw,1.9rem);line-height:1.32;margin:0 0 6px}
.today-zh{font-size:1.18rem;color:var(--orange);font-weight:700;margin-bottom:10px}
.today-desc{margin:0 0 12px;color:#3c4f54}
.today-meta{font-size:.9rem;color:var(--muted);margin-bottom:16px}
.today-btns{display:flex;gap:10px;flex-wrap:wrap}
.btn{display:inline-flex;align-items:center;gap:6px;border-radius:10px;padding:11px 18px;font-weight:700;font-size:.94rem}
.btn.primary{background:var(--orange);color:#2c1a10}
.btn.ghost{border:1px solid var(--line);color:var(--deep);background:#fff}
.today-art svg{width:100%;height:auto;max-height:300px}
.archive-tools{display:flex;gap:10px;flex-wrap:wrap;align-items:center;margin-bottom:14px}
#q{flex:1 1 220px;min-width:180px;padding:10px 14px;border:1px solid var(--line);border-radius:10px;font:inherit;background:#fff}
.cat-btn{border:1px solid var(--line);background:#fff;color:var(--muted);padding:8px 14px;border-radius:999px;font:inherit;cursor:pointer}
.cat-btn.active{background:var(--deep);color:#f7c99a;border-color:var(--deep)}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(260px,1fr));gap:16px}
.a-card{background:var(--card);border:1px solid var(--line);border-radius:14px;overflow:hidden;display:flex;flex-direction:column}
.a-art{height:92px;display:flex;align-items:flex-end;justify-content:center;background:#e9f0ef}
.a-art.c-生活{background:#f5e4d8}
.a-art.c-科技{background:#dfeceb}
.a-art.c-兴趣{background:#eee4d2}
.a-art svg{width:120px;height:76px}
.a-body{padding:14px 16px 16px;display:flex;flex-direction:column;gap:6px;flex:1}
.a-meta{display:flex;gap:8px;font-size:.78rem;color:var(--muted);flex-wrap:wrap}
.a-no{color:var(--orange);font-weight:700}
.a-body h3{font-family:var(--serif);font-size:1.02rem;line-height:1.4;margin:0}
.a-zh{font-size:.9rem;color:var(--teal);font-weight:700}
.a-foot{display:flex;justify-content:space-between;align-items:center;gap:8px;margin-top:auto;font-size:.82rem;color:var(--muted)}
.a-link{color:var(--orange);font-weight:700;white-space:nowrap}
.empty{padding:18px;border:1px dashed var(--line);border-radius:12px;color:var(--muted);font-size:.92rem}
.note{margin-top:26px;padding:16px 18px;border-left:4px solid var(--teal);background:#fff;border-radius:0 12px 12px 0;font-size:.92rem;color:#3c4f54}
footer{padding:26px 20px 40px;text-align:center;color:var(--muted);font-size:.85rem}
#toTop{position:fixed;right:18px;bottom:18px;width:44px;height:44px;border-radius:50%;background:var(--deep);color:#f7c99a;border:none;cursor:pointer;display:none;font-size:1.1rem;box-shadow:0 8px 20px rgba(0,0,0,.2)}
#toTop.show{display:block}
@media(max-width:820px){
  .today{grid-template-columns:1fr;padding:18px}
  .today-art{order:-1}
  .today-art svg{max-height:240px}
}
"""

JS = """
(() => {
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
    addEventListener('scroll', () => t.classList.toggle('show', scrollY > 420));
    t.addEventListener('click', () => scrollTo({ top: 0, behavior: 'smooth' }));
  }
  if ('serviceWorker' in navigator) {
    addEventListener('load', () => navigator.serviceWorker.register('sw.js').catch(() => {}));
  }
})();
"""

MINI_SVG = '''<svg width="0" height="0" style="position:absolute" aria-hidden="true"><defs>
<symbol id="mini" viewBox="0 0 120 76">
  <ellipse cx="60" cy="64" rx="40" ry="6" fill="#123038" opacity=".10"/>
  <polygon points="22,62 44,30 66,62" fill="#3f7d8c"/>
  <polygon points="58,62 82,26 106,62" fill="#e0804c"/>
  <polygon points="34,62 52,44 70,62" fill="#7aa7a1"/>
  <polygon points="12,62 108,62 60,52" fill="#123038" opacity=".85"/>
  <circle cx="96" cy="18" r="7" fill="#f7c99a" opacity=".9"/>
</symbol></defs></svg>'''


def build_index(issues, title, ledger_note):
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
    return f'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1.0">
<meta name="theme-color" content="#123038">
<title>{title} · 六级 / 考研精读库</title>
<link rel="manifest" href="manifest.webmanifest">
<link rel="icon" href="icons/icon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="icons/icon-192.png">
<style>{CSS}</style>
</head>
<body>
{MINI_SVG}
<header class="topbar"><div class="top-in">
  <div class="brand"><i></i>{title}</div>
  <nav class="top-nav"><a href="index.html">今日精读</a><a href="#archive">全部期数</a><a href="#about">说明</a></nav>
</div></header>

<section class="hero"><div class="wrap">
  <h1>每天一篇英文外刊，拆透词根与长难句</h1>
  <p>面向六级 / 考研水平 · 机构稿与媒体稿交替 · 单文件离线可读 · 手机可装到桌面</p>
  <div class="stats">
    <div class="stat"><b>{latest_no}</b><span>已更新期数</span></div>
    <div class="stat"><b>{today['vocab']}</b><span>本期重点词</span></div>
    <div class="stat"><b>{inst}/{media}</b><span>机构 / 媒体</span></div>
    <div class="stat"><b>{len(issues)}</b><span>本站收录</span></div>
  </div>
</div></section>

<main class="wrap">
  <h2 class="sec-title">今日精读</h2>
{today_html(today)}

  <h2 class="sec-title" id="archive">往期归档</h2>
  <div class="archive-tools">
    <input id="q" type="search" placeholder="搜标题 / 中文关键词，例如“睡眠”“AI”">
    {cat_btns}
  </div>
  <div class="grid" id="grid">
{cards}
  </div>
  <div class="note" id="about">{ledger_note}</div>
</main>

<footer>{title} · 内容来自公开外刊，逐段引用并附原文链接 · 抓不到原文时只出说明页，不编造文章</footer>
<button id="toTop" aria-label="回到顶部">↑</button>
<script>{JS}</script>
</body>
</html>
'''


def build_sw(precache):
    h = hashlib.md5("\n".join(precache).encode("utf-8")).hexdigest()[:10]
    body = json.dumps(precache, ensure_ascii=False, indent=2)
    return f'''const CACHE = "dep-{h}";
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
    "description": "六级 / 考研每日英文外刊精读库，含词汇四步法与离线朗读。",
    "start_url": "./index.html",
    "scope": "./",
    "display": "standalone",
    "background_color": "#f6f2e9",
    "theme_color": "#123038",
    "lang": "zh-CN",
    "icons": [
        {"src": "icons/icon-192.png", "sizes": "192x192", "type": "image/png"},
        {"src": "icons/icon-512.png", "sizes": "512x512", "type": "image/png"},
        {"src": "icons/icon.svg", "sizes": "any", "type": "image/svg+xml"},
    ],
}

ICON_SVG = '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512">
<rect width="512" height="512" rx="108" fill="#123038"/>
<ellipse cx="256" cy="398" rx="150" ry="26" fill="#0c2127"/>
<polygon points="120,392 214,236 308,392" fill="#3f7d8c"/>
<polygon points="246,392 330,214 446,392" fill="#e0804c"/>
<polygon points="150,392 232,286 314,392" fill="#7aa7a1"/>
<polygon points="86,392 452,392 256,352" fill="#123038"/>
<circle cx="392" cy="140" r="34" fill="#f7c99a"/>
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
            root_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            if root_dir not in sys.path:
                sys.path.insert(0, root_dir)
            from pathlib import Path
            from scripts.build_pwa_icons import build_icons

            build_icons(Path(icon_dir))
            return True
        except Exception:
            return False
    for size in (192, 512):
        im = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        r = size // 5
        d.rounded_rectangle([0, 0, size - 1, size - 1], radius=r, fill="#123038")
        s = size / 512.0
        d.polygon([(120 * s, 392 * s), (214 * s, 236 * s), (308 * s, 392 * s)], fill="#3f7d8c")
        d.polygon([(246 * s, 392 * s), (330 * s, 214 * s), (446 * s, 392 * s)], fill="#e0804c")
        d.polygon([(150 * s, 392 * s), (232 * s, 286 * s), (314 * s, 392 * s)], fill="#7aa7a1")
        d.ellipse([358 * s, 106 * s, 426 * s, 174 * s], fill="#f7c99a")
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

    # Remove stale html files inside out/issues/ not present in src/issues/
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
        "本站由 issues/ 目录自动生成：首页卡片、归档、预缓存清单都来自页面本身，不靠手改。"
        "本期内容逐段引用公开外刊并附原文链接；抓不到原文时只生成说明页，不编造文章。"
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
        ) + " 期（本机补齐后重跑本脚本即自动纳入）。"

    index = build_index(issues, args.title, note)
    if latest_notice:
        n_date, n_file = latest_notice
        banner = (
            f'<div class="note" style="margin:0 0 18px;border-left-color:#e0804c;background:#fff8f2;">'
            f'<b>今日暂无（{n_date}）：</b>未能抓到符合取证与版权标准的外刊原文，绝不编造。'
            f'<a href="issues/{n_file}" style="color:#c1572f;font-weight:700;margin-left:6px;">查看今日未出稿说明 →</a></div>\n'
        )
        index = index.replace('<h2 class="sec-title">今日精读</h2>\n', '<h2 class="sec-title">今日精读</h2>\n' + banner, 1)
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
