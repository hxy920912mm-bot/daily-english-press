"""RSS feed collector and robots-respecting article extractor."""

from __future__ import annotations

import argparse
import calendar
import datetime as dt
import json
import re
import time
from pathlib import Path
from typing import Any
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

import requests

USER_AGENT = (
    "DailyEnglishPressBot/1.0 (+https://github.com/daily-english-press; "
    "personal educational reading digest)"
)
HEADERS = {"User-Agent": USER_AGENT, "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"}

NOISE_PATTERNS = re.compile(
    r"(subscribe|newsletter|sign up|cookie|privacy policy|all rights reserved|"
    r"follow us|share this|read more|advertisement|sponsored|related stories|"
    r"copyright \d{4}|republish this article)",
    re.IGNORECASE,
)


def resolve_target_source_type(ledger: dict[str, Any], force_mode: str = "auto") -> str:
    """Return 'institutional' or 'media', alternating relative to ledger."""
    if force_mode in ("institutional", "media"):
        return force_mode
    last = ledger.get("last_source_type")
    if last == "机构稿":
        return "media"
    if last == "媒体稿":
        return "institutional"
    return "institutional"


def source_type_zh(source_type: str) -> str:
    return "机构稿" if source_type == "institutional" else "媒体稿"


def _robots_allowed(url: str, cache: dict[str, RobotFileParser | None]) -> bool:
    parsed = urlparse(url)
    origin = f"{parsed.scheme}://{parsed.netloc}"
    if origin not in cache:
        rp = RobotFileParser()
        try:
            resp = requests.get(f"{origin}/robots.txt", headers=HEADERS, timeout=6)
            if resp.status_code == 200 and resp.text.strip():
                rp.parse(resp.text.splitlines())
                cache[origin] = rp
            else:
                cache[origin] = None
        except requests.RequestException:
            cache[origin] = None
    parser = cache[origin]
    if parser is None:
        return True
    try:
        return parser.can_fetch(USER_AGENT, url) and parser.can_fetch("*", url)
    except Exception:
        return True


def _entry_timestamp(entry: Any) -> float:
    for key in ("published_parsed", "updated_parsed"):
        val = entry.get(key)
        if val:
            try:
                return float(calendar.timegm(val))
            except Exception:
                continue
    return 0.0


def _topic_collides(title: str, summary: str, recent_topics: set[str]) -> bool:
    if not recent_topics:
        return False
    haystack = f"{title} {summary}".lower()
    hits = 0
    for kw in recent_topics:
        k = kw.strip().lower()
        if len(k) >= 3 and k in haystack:
            hits += 1
    return hits >= 2


def extract_article_text(url: str, timeout: int = 12) -> tuple[list[str], str]:
    """Fetch an article page and extract clean body paragraphs + text."""
    from bs4 import BeautifulSoup

    resp = requests.get(url, headers=HEADERS, timeout=timeout, allow_redirects=True)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")

    for tag in soup.select("script, style, nav, header, footer, aside, form, figure, figcaption, noscript"):
        tag.decompose()

    container = (
        soup.select_one("article")
        or soup.select_one("main")
        or soup.select_one("[role='main']")
        or soup.body
    )
    if container is None:
        return [], ""

    paragraphs: list[str] = []
    seen: set[str] = set()
    for p in container.find_all("p"):
        text = " ".join(p.get_text(" ", strip=True).split())
        if len(text) < 70:
            continue
        if NOISE_PATTERNS.search(text):
            continue
        key = text[:80].lower()
        if key in seen:
            continue
        seen.add(key)
        paragraphs.append(text)

    joined = "\n\n".join(paragraphs)
    return paragraphs, joined


def collect_candidates(
    sources_path: Path,
    ledger: dict[str, Any],
    force_source_type: str = "auto",
    max_candidates: int = 4,
) -> tuple[str, list[dict[str, Any]], list[str]]:
    """Collect 3-5 verified full-text candidates from the active RSS pool.

    Returns: (target_source_type_en, candidates, diagnostics)
    """
    import feedparser

    sources_cfg = json.loads(sources_path.read_text(encoding="utf-8"))
    cat_priority: dict[str, int] = sources_cfg.get("category_priority", {"生活": 1, "科技": 2, "兴趣": 3})
    target_type = resolve_target_source_type(ledger, force_source_type)
    pool: list[dict[str, Any]] = sources_cfg.get(target_type, [])

    recent_issues = ledger.get("issues", [])[-8:]
    used_urls = {str(item.get("source_url", "")).strip() for item in recent_issues}
    recent_topics: set[str] = set()
    for item in recent_issues:
        for t in item.get("topics", []):
            if isinstance(t, str) and t.strip():
                recent_topics.add(t.strip())

    now_ts = time.time()
    diagnostics: list[str] = []
    raw_items: list[dict[str, Any]] = []

    for src in pool:
        rss_url = src["rss_url"]
        try:
            resp = requests.get(rss_url, headers=HEADERS, timeout=12)
            resp.raise_for_status()
            feed = feedparser.parse(resp.content)
        except Exception as exc:
            diagnostics.append(f"RSS failed: {src['name']} ({exc})")
            continue

        count = 0
        for entry in feed.entries[:12]:
            link = (entry.get("link") or "").strip()
            title = " ".join((entry.get("title") or "").split())
            summary = " ".join(re.sub(r"<[^>]+>", " ", entry.get("summary") or "").split())
            if not link or not title or link in used_urls:
                continue
            ts = _entry_timestamp(entry)
            age_days = (now_ts - ts) / 86400.0 if ts > 0 else 2.0
            if age_days > 7.5:
                continue
            if _topic_collides(title, summary, recent_topics):
                continue

            pub_date = (
                dt.datetime.fromtimestamp(ts, tz=dt.timezone.utc).strftime("%Y-%m-%d")
                if ts > 0
                else dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")
            )
            cat_hint = src.get("category_hint", "科技")
            # Prefer recent (<= 2.5 days), then category priority, then source priority
            freshness_bucket = 0 if age_days <= 2.5 else 1
            score = (freshness_bucket, cat_priority.get(cat_hint, 9), src.get("priority", 5), age_days)
            raw_items.append(
                {
                    "title": title,
                    "url": link,
                    "summary": summary[:400],
                    "published_date": pub_date,
                    "source_name": src["name"],
                    "source_type": target_type,
                    "source_type_zh": source_type_zh(target_type),
                    "category_hint": cat_hint,
                    "_score": score,
                }
            )
            count += 1
        diagnostics.append(f"RSS ok: {src['name']} ({count} eligible entries)")

    raw_items.sort(key=lambda x: x["_score"])

    candidates: list[dict[str, Any]] = []
    robots_cache: dict[str, RobotFileParser | None] = {}
    attempts = 0
    max_attempts = 12

    for item in raw_items:
        if len(candidates) >= max_candidates or attempts >= max_attempts:
            break
        url = item["url"]
        attempts += 1
        if not _robots_allowed(url, robots_cache):
            diagnostics.append(f"Skipped (robots.txt): {url}")
            continue
        try:
            paragraphs, full_text = extract_article_text(url)
        except Exception as exc:
            diagnostics.append(f"Fetch failed: {item['source_name']} - {url} ({exc})")
            continue
        if len(paragraphs) < 4 or len(full_text) < 900:
            diagnostics.append(f"Skipped (too short: {len(paragraphs)}p/{len(full_text)}c): {url}")
            continue

        item_clean = {k: v for k, v in item.items() if k != "_score"}
        item_clean["paragraphs"] = paragraphs[:18]
        item_clean["excerpt_text"] = full_text[:9000]
        candidates.append(item_clean)
        diagnostics.append(f"Candidate ok: {item['source_name']} | {item['title'][:60]}")

    return target_type, candidates, diagnostics


def main() -> None:
    parser = argparse.ArgumentParser(description="Test RSS fetching for Daily English Press")
    parser.add_argument("--test-rss", action="store_true", help="Print fetched RSS candidates")
    parser.add_argument("--source-type", choices=["auto", "institutional", "media"], default="auto")
    args = parser.parse_args()

    root = Path(__file__).resolve().parent.parent
    ledger = json.loads((root / "data" / "ledger.json").read_text(encoding="utf-8"))
    target_type, candidates, diagnostics = collect_candidates(
        root / "config" / "sources.json",
        ledger,
        force_source_type=args.source_type,
        max_candidates=4,
    )
    print(f"Target source type: {target_type} ({source_type_zh(target_type)})")
    for line in diagnostics:
        print("  ", line)
    print(f"\nVerified full-text candidates: {len(candidates)}")
    for idx, c in enumerate(candidates, 1):
        print(f"  [{idx}] {c['source_name']} | {c['published_date']} | {c['title']}")
        print(f"      {c['url']} ({len(c['paragraphs'])} paragraphs)")


if __name__ == "__main__":
    main()
