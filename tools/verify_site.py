#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
verify_site.py — 发布前校验生成的站点（不生成任何内容，只判真假）。

用法：
    python tools/verify_site.py --site site
退出码 0 = 全绿；非 0 = 有硬伤，别发布。
"""
import argparse
import csv
import io
import json
import os
import re
import sys


def read(p):
    with io.open(p, encoding="utf-8") as f:
        return f.read()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--site", default="site")
    ap.add_argument("--expect-issues", type=int, default=0, help="期望收录期数；0 表示不校验")
    ap.add_argument("--ledger", default="", help="可选：ledger.csv 路径，用于核对最新期号")
    args = ap.parse_args()
    site = os.path.abspath(args.site)
    fails, warns = [], []

    if not os.path.isfile(os.path.join(site, "site.json")):
        sys.exit("缺少 site.json：先跑 build_site.py")
    meta = json.loads(read(os.path.join(site, "site.json")))
    index_path = os.path.join(site, "index.html")
    index = read(index_path)
    issues_dir = os.path.join(site, "issues")
    all_html = sorted(f for f in os.listdir(issues_dir) if f.endswith(".html"))
    files = [f for f in all_html if "今日未出稿说明" not in f and "暂停说明" not in f]

    # 1. 期数与清单一致
    if meta["issues"] != len(files):
        fails.append("site.json 记 %d 期，issues/ 实际 %d 个文件" % (meta["issues"], len(files)))
    if args.expect_issues and len(files) != args.expect_issues:
        fails.append("收录期数 %d，期望 %d" % (len(files), args.expect_issues))

    # 2. sw 预缓存条目数 = 首页 + 期数 + 图标/manifest
    sw = read(os.path.join(site, "sw.js"))
    m = re.search(r"const PRECACHE = (\[.*?\]);", sw, re.S)
    if not m:
        fails.append("sw.js 里找不到 PRECACHE")
        precache = []
    else:
        precache = json.loads(m.group(1))
        if len(precache) != meta["precache_entries"]:
            fails.append("sw.js 预缓存 %d 条，site.json 记 %d 条" % (len(precache), meta["precache_entries"]))
        for item in precache:
            rel = item.lstrip("./")
            p = os.path.join(site, rel) if rel else os.path.join(site, "index.html")
            if not os.path.exists(p):
                fails.append("预缓存指向不存在的文件：%s" % item)
        for f in files:
            if "./issues/" + f not in precache:
                fails.append("期数未进预缓存：%s" % f)

    # 3. 首页链接全部可解析
    for href in set(re.findall(r'href="([^"#]+)"', index)):
        if href.startswith(("http", "mailto:", "data:", "//")):
            continue
        if not os.path.exists(os.path.join(site, href)):
            fails.append("首页死链：%s" % href)

    # 4. 每期返回链接正确、无旧主页路径
    for f in files:
        s = read(os.path.join(issues_dir, f))
        if "../index.html" not in s:
            fails.append("%s 缺少返回 ../index.html" % f)
        if "每日外刊精读主页.html" in s:
            fails.append("%s 仍指向旧主页文件名" % f)

    # 5. 今日卡指向最新一期
    latest = max(meta["files"], key=lambda x: x["no"])
    if latest["file"] not in index:
        fails.append("首页没有指向最新一期（第 %d 期）" % latest["no"])

    # 6. 离线自包含 & 严禁 Demo Sample 混入正式站
    for f in ["index.html"] + ["issues/" + x for x in files]:
        s = read(os.path.join(site, f))
        if re.search(r'<img[^>]+src="https?://', s):
            fails.append("%s 引用了外部图片" % f)
        if re.search(r"@font-face|@import|url\(https?://", s):
            fails.append("%s 引用了外部字体/样式资源" % f)
        if re.search(r"Demo\s+Sample|MIT\s+News\s*\(Demo", s, re.I):
            fails.append("%s 含 Demo Sample 占位内容" % f)

    # 6b. 若存在 data/ledger.csv，核对最后一行期号与站点 latest 一致
    ledger_path = args.ledger or os.path.join(os.path.dirname(site), "data", "ledger.csv")
    if os.path.isfile(ledger_path):
        with io.open(ledger_path, encoding="utf-8", newline="") as cf:
            rows = [r for r in csv.DictReader(cf) if r.get("issue_no", "").strip()]
        if rows:
            last_no = int(rows[-1]["issue_no"])
            if last_no != meta["latest"]:
                fails.append("ledger.csv 最后一行期号 %d != site.json latest %d" % (last_no, meta["latest"]))

    # 7. 缺期提醒（不算硬伤）
    if meta.get("missing"):
        warns.append("缺期：%s（补齐后重跑 build_site.py）" % meta["missing"])

    print("期数：%d（最新第 %d 期）｜预缓存 %d 条" % (len(files), meta["latest"], len(precache)))
    for w in warns:
        print("WARN ", w)
    if fails:
        for x in fails[:40]:
            print("FAIL ", x)
        print("共 %d 项不通过" % len(fails))
        sys.exit(1)
    print("ALL PASS")


if __name__ == "__main__":
    main()
