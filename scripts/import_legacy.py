"""Import legacy issues/*.html into site/issues/ and merge into data/ledger.json."""

from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.build_issue import rebuild_homepage_and_pwa  # noqa: E402
from scripts.build_pwa_icons import build_icons  # noqa: E402

DATE_PREFIX_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})-(.+)\.html$")
ISSUE_NUM_RE = re.compile(r"第\s*(\d+)\s*期")


def _extract_metadata(html_path: Path, fallback_num: int) -> dict[str, Any]:
    raw = html_path.read_text(encoding="utf-8", errors="replace")
    m = DATE_PREFIX_RE.match(html_path.name)
    date_str = m.group(1) if m else "2026-01-01"
    short_title = m.group(2) if m else html_path.stem

    issue_num = fallback_num
    nm = ISSUE_NUM_RE.search(raw[:8000])
    if nm:
        issue_num = int(nm.group(1))

    zh_title = short_title
    en_title = short_title
    category = "科技"
    source_name = "历史导入"
    source_type = "媒体稿"
    source_url = ""
    vocab_count = 15

    try:
        from bs4 import BeautifulSoup

        soup = BeautifulSoup(raw, "html.parser")
        h1 = soup.select_one(".hero-zh") or soup.find("h1")
        if h1 and h1.get_text(strip=True):
            zh_title = h1.get_text(strip=True)
        en_el = soup.select_one(".hero-en") or soup.select_one(".en-title")
        if en_el and en_el.get_text(strip=True):
            en_title = en_el.get_text(strip=True)
        cat_el = soup.select_one(".badge-cat")
        if cat_el:
            c_txt = cat_el.get_text(strip=True)
            if c_txt in ("生活", "科技", "兴趣"):
                category = c_txt
        src_el = soup.select_one(".badge-src")
        if src_el:
            s_txt = src_el.get_text(strip=True)
            if s_txt in ("机构稿", "媒体稿"):
                source_type = s_txt
        meta_el = soup.select_one(".hero-meta")
        if meta_el:
            meta_txt = meta_el.get_text(" ", strip=True)
            sm = re.search(r"来源[：:]\s*([^｜|]+)", meta_txt)
            if sm:
                source_name = sm.group(1).strip()
        orig_link = soup.select_one(".hero-actions a[href^='http']")
        if orig_link:
            source_url = orig_link.get("href", "")
        rows = soup.select("table.vocab-tbl tbody tr") or soup.select("table tbody tr")
        if 8 <= len(rows) <= 30:
            vocab_count = len(rows)
    except ImportError:
        title_m = re.search(r"<h1[^>]*>(.*?)</h1>", raw, re.S)
        if title_m:
            zh_title = re.sub(r"<[^>]+>", "", title_m.group(1)).strip()

    if "机构稿" in raw[:4000] and source_type != "机构稿":
        source_type = "机构稿"

    return {
        "issue_num": issue_num,
        "date": date_str,
        "filename": html_path.name,
        "category": category,
        "difficulty": "六级 / 考研",
        "en_title": en_title,
        "zh_title": zh_title,
        "summary_one_liner": f"历史归档第 {issue_num} 期精读（点击查看完整内容）。",
        "source_name": source_name,
        "source_type": source_type,
        "source_url": source_url,
        "vocab_count": vocab_count,
        "topics": [short_title],
    }


def import_legacy_dir(source_dir: Path, root_dir: Path = ROOT) -> int:
    if not source_dir.exists() or not source_dir.is_dir():
        raise FileNotFoundError(f"Source directory not found: {source_dir}")

    ledger_path = root_dir / "data" / "ledger.json"
    ledger: dict[str, Any] = (
        json.loads(ledger_path.read_text(encoding="utf-8"))
        if ledger_path.exists()
        else {"next_issue_num": 1, "last_source_type": None, "issues": []}
    )
    existing_by_file = {item["filename"]: item for item in ledger.get("issues", [])}

    dest_issues = root_dir / "site" / "issues"
    dest_issues.mkdir(parents=True, exist_ok=True)

    html_files = sorted(source_dir.glob("*.html"))
    imported = 0
    next_guess = max([int(x.get("issue_num", 0)) for x in existing_by_file.values()] + [0]) + 1

    for src_file in html_files:
        if "暂停说明" in src_file.name:
            continue
        shutil.copy2(src_file, dest_issues / src_file.name)
        meta = _extract_metadata(src_file, next_guess)
        if src_file.name not in existing_by_file:
            existing_by_file[src_file.name] = meta
            imported += 1
            next_guess = max(next_guess, meta["issue_num"] + 1)

    merged = sorted(
        existing_by_file.values(),
        key=lambda x: (int(x.get("issue_num", 0)), x.get("date", "")),
    )
    ledger["issues"] = merged
    if merged:
        ledger["next_issue_num"] = max(int(x["issue_num"]) for x in merged) + 1
        ledger["last_source_type"] = merged[-1].get("source_type")

    ledger_path.parent.mkdir(parents=True, exist_ok=True)
    ledger_path.write_text(json.dumps(ledger, ensure_ascii=False, indent=2), encoding="utf-8")

    build_icons(root_dir / "site" / "icons")
    rebuild_homepage_and_pwa(root_dir, ledger)
    return imported


def main() -> None:
    parser = argparse.ArgumentParser(description="Import legacy issues/*.html into this cloud repo")
    parser.add_argument("source_dir", help="Path to existing issues/ directory containing YYYY-MM-DD-*.html files")
    args = parser.parse_args()

    count = import_legacy_dir(Path(args.source_dir))
    print(f"Imported {count} new legacy issue(s), updated data/ledger.json, and rebuilt site/index.html + PWA.")


if __name__ == "__main__":
    main()
