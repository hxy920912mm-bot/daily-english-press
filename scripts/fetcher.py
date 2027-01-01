"""RSS feed collector and robots-respecting evidence extractor (Gate 1)."""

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
    "DailyEnglishPressBot/2.0 (+https://github.com/hxy920912mm-bot/daily-english-press; "
    "personal educational reading digest)"
)
HEADERS = {
    "User-Agent": USER_AGENT,
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}

NOISE_PATTERNS = re.compile(
    r"(subscribe|newsletter|sign up|cookie|privacy policy|all rights reserved|"
    r"follow us|share this|read more|advertisement|sponsored|related stories|"
    r"copyright \d{4}|republish this article|terms of service|skip to content|"
    r"donate now|become a member|click here)",
    re.IGNORECASE,
)

NON_ARTICLE_PATHS = re.compile(
    r"^/?($|(news|science|tech|health|life|index\.html?|home|rss|feed|topics?|tag|category|authors?|search)/?$)",
    re.IGNORECASE,
)


def now_shanghai_iso() -> str:
    try:
        from zoneinfo import ZoneInfo

        return dt.datetime.now(ZoneInfo("Asia/Shanghai")).isoformat(timespec="seconds")
    except Exception:
        tz = dt.timezone(dt.timedelta(hours=8))
        return dt.datetime.now(tz).isoformat(timespec="seconds")


def count_words(text: str) -> int:
    return len(re.findall(r"[A-Za-z0-9]+(?:['’-][A-Za-z0-9]+)*", text))


def is_article_url(url: str) -> bool:
    """Reject domain homepages, feed links, and generic index/category pages."""
    if not url or not re.match(r"^https?://", url, re.I):
        return False
    parsed = urlparse(url)
    if not parsed.netloc:
        return False
    path = parsed.path or "/"
    if NON_ARTICLE_PATHS.match(path):
        return False
    if re.search(r"/(tag|category|topics?|author|section|search)/", path, re.I) and len(path.strip("/").split("/")) <= 2:
        return False
    segments = [s for s in path.split("/") if s]
    # Real article URLs typically have either >=2 segments or a hyphenated slug >= 12 chars
    if len(segments) == 1 and len(segments[0]) < 12:
        return False
    return True


def resolve_target_source_type(ledger_state: dict[str, Any], force_mode: str = "auto") -> str:
    """Return 'institutional' or 'media', alternating relative to ledger.csv."""
    if force_mode in ("institutional", "media"):
        return force_mode
    last = ledger_state.get("last_source_type")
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


def _topic_collides(title: str, summary: str, recent_topics: list[str]) -> bool:
    if not recent_topics:
        return False
    haystack = f"{title} {summary}".lower()
    hits = 0
    for kw in recent_topics:
        k = kw.strip().lower()
        if len(k) >= 3 and re.search(r"[a-z]", k) and k in haystack:
            hits += 1
    return hits >= 2


def _extract_author(soup: Any) -> str:
    meta_author = soup.find("meta", attrs={"name": re.compile(r"^author$", re.I)})
    if meta_author and meta_author.get("content"):
        return meta_author["content"].strip()[:80]
    meta_og = soup.find("meta", attrs={"property": re.compile(r"article:author", re.I)})
    if meta_og and meta_og.get("content") and not meta_og["content"].startswith("http"):
        return meta_og["content"].strip()[:80]
    byline = soup.select_one('[rel="author"], .byline, .author-name, .story-byline')
    if byline:
        txt = " ".join(byline.get_text(" ", strip=True).split())
        txt = re.sub(r"^By\s+", "", txt, flags=re.I)
        if 2 <= len(txt) <= 80:
            return txt
    return ""


def _extract_primary_link(container: Any, article_url: str) -> tuple[str, str]:
    """Find an optional DOI / journal / official study link inside the article body."""
    article_host = urlparse(article_url).netloc.lower()
    academic_hosts = ("doi.org", "nature.com", "science.org", "cell.com", "thelancet.com", "pnas.org", "nih.gov", "pubmed.ncbi.nlm.nih.gov", "nejm.org", "arxiv.org")
    for a in container.find_all("a", href=True):
        href = a["href"].strip()
        if not href.startswith("http"):
            continue
        host = urlparse(href).netloc.lower()
        if host == article_host:
            continue
        if any(ah in host for ah in academic_hosts):
            label = " ".join(a.get_text(" ", strip=True).split())[:50] or host
            return href, label
    return "", ""


def extract_article_evidence(url: str, timeout: int = 14) -> dict[str, Any]:
    """Fetch an article page and return full evidence metadata + clean paragraphs."""
    from bs4 import BeautifulSoup

    resp = requests.get(url, headers=HEADERS, timeout=timeout, allow_redirects=True)
    http_status = resp.status_code
    raw_bytes = len(resp.content)
    final_url = resp.url or url
    fetched_at = now_shanghai_iso()

    if http_status != 200 or raw_bytes == 0:
        return {
            "url": final_url,
            "http_status": http_status,
            "bytes": raw_bytes,
            "fetched_at": fetched_at,
            "author": "",
            "paragraphs": [],
            "body_words": 0,
            "primary_source_url": "",
            "primary_source_label": "",
        }

    soup = BeautifulSoup(resp.text, "html.parser")
    author = _extract_author(soup)

    for tag in soup.select("script, style, nav, header, footer, aside, form, figure, figcaption, noscript, .advertisement, .newsletter"):
        tag.decompose()

    container = (
        soup.select_one("article")
        or soup.select_one("main")
        or soup.select_one("[role='main']")
        or soup.select_one("#text")
        or soup.body
    )
    if container is None:
        return {
            "url": final_url,
            "http_status": http_status,
            "bytes": raw_bytes,
            "fetched_at": fetched_at,
            "author": author,
            "paragraphs": [],
            "body_words": 0,
            "primary_source_url": "",
            "primary_source_label": "",
        }

    primary_url, primary_label = _extract_primary_link(container, final_url)

    paragraphs: list[str] = []
    seen: set[str] = set()
    for p in container.find_all("p"):
        text = " ".join(p.get_text(" ", strip=True).split())
        # Normalize unusual whitespace
        text = text.replace("\u00a0", " ").strip()
        if count_words(text) < 12:
            continue
        if NOISE_PATTERNS.search(text):
            continue
        key = text[:80].lower()
        if key in seen:
            continue
        seen.add(key)
        paragraphs.append(text)

    body_words = sum(count_words(p) for p in paragraphs)
    return {
        "url": final_url,
        "http_status": http_status,
        "bytes": raw_bytes,
        "fetched_at": fetched_at,
        "author": author,
        "paragraphs": paragraphs,
        "body_words": body_words,
        "primary_source_url": primary_url,
        "primary_source_label": primary_label,
    }


def collect_candidates(
    sources_path: Path,
    ledger_state: dict[str, Any],
    force_source_type: str = "auto",
    max_candidates: int = 5,
    min_body_words: int = 600,
) -> tuple[str, list[dict[str, Any]], list[str]]:
    """Collect 3-5 verified full-text candidates satisfying Gate 1 evidence rules.

    Hard requirements:
      - Article URL (never domain homepage or index)
      - HTTP 200 and bytes > 0
      - body_words >= 600 and len(paragraphs) >= 6
      - Source type alternates relative to data/ledger.csv
      - Same source never exceeds 2 consecutive issues
    """
    import feedparser

    sources_cfg = json.loads(sources_path.read_text(encoding="utf-8"))
    cat_priority: dict[str, int] = sources_cfg.get("category_priority", {"生活": 1, "科技": 2, "兴趣": 3})
    target_type = resolve_target_source_type(ledger_state, force_source_type)
    pool: list[dict[str, Any]] = sources_cfg.get(target_type, [])

    used_urls: set[str] = ledger_state.get("recent_urls", set())
    recent_topics: list[str] = ledger_state.get("recent_topics", [])
    recent_sources: list[str] = [s.lower() for s in ledger_state.get("recent_sources", [])]
    blocked_source = recent_sources[0] if (len(recent_sources) == 2 and recent_sources[0] == recent_sources[1]) else None

    now_ts = time.time()
    diagnostics: list[str] = []
    raw_items: list[dict[str, Any]] = []

    for src in pool:
        src_name_base = src["name"].split("(")[0].strip().lower()
        if blocked_source and blocked_source in src["name"].lower():
            diagnostics.append(f"Skipped source (2 consecutive limit): {src['name']}")
            continue

        rss_url = src["rss_url"]
        try:
            resp = requests.get(rss_url, headers=HEADERS, timeout=12)
            if resp.status_code != 200:
                diagnostics.append(f"RSS HTTP {resp.status_code}: {src['name']}")
                continue
            feed = feedparser.parse(resp.content)
        except Exception as exc:
            diagnostics.append(f"RSS error: {src['name']} ({exc})")
            continue

        count = 0
        for entry in feed.entries[:14]:
            link = (entry.get("link") or "").strip()
            title = " ".join((entry.get("title") or "").split())
            summary = " ".join(re.sub(r"<[^>]+>", " ", entry.get("summary") or "").split())
            if not link or not title or link in used_urls or not is_article_url(link):
                continue
            ts = _entry_timestamp(entry)
            age_days = (now_ts - ts) / 86400.0 if ts > 0 else 1.5
            if age_days > 6.5:
                continue
            if _topic_collides(title, summary, recent_topics):
                continue

            pub_date = (
                dt.datetime.fromtimestamp(ts, tz=dt.timezone.utc).strftime("%Y-%m-%d")
                if ts > 0
                else dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")
            )
            cat_hint = src.get("category_hint", "科技")
            freshness_bucket = 0 if age_days <= 2.5 else 1
            score = (freshness_bucket, cat_priority.get(cat_hint, 9), src.get("priority", 5), age_days)
            raw_items.append(
                {
                    "title": title,
                    "url": link,
                    "summary": summary[:400],
                    "published_date": pub_date,
                    "source_name": src["name"].split("(")[0].strip() if "ScienceDaily" not in src["name"] else "ScienceDaily",
                    "source_feed": src["name"],
                    "source_type": target_type,
                    "source_type_zh": source_type_zh(target_type),
                    "category_hint": cat_hint,
                    "_score": score,
                }
            )
            count += 1
        diagnostics.append(f"RSS OK: {src['name']} ({count} eligible entries)")

    raw_items.sort(key=lambda x: x["_score"])

    candidates: list[dict[str, Any]] = []
    robots_cache: dict[str, RobotFileParser | None] = {}
    attempts = 0
    max_attempts = 18

    for item in raw_items:
        if len(candidates) >= max_candidates or attempts >= max_attempts:
            break
        url = item["url"]
        if any(c["url"] == url for c in candidates):
            continue
        attempts += 1
        if not _robots_allowed(url, robots_cache):
            diagnostics.append(f"REJECT robots.txt | {item['source_feed']} | {url}")
            continue
        try:
            ev = extract_article_evidence(url)
        except Exception as exc:
            diagnostics.append(f"REJECT fetch error | {item['source_feed']} | {url} | {exc}")
            continue

        if ev["http_status"] != 200 or ev["bytes"] <= 0:
            diagnostics.append(f"REJECT HTTP {ev['http_status']} ({ev['bytes']}B) | {item['source_feed']} | {url}")
            continue
        if not is_article_url(ev["url"]):
            diagnostics.append(f"REJECT redirected to non-article URL | {ev['url']}")
            continue
        if ev["body_words"] < min_body_words or len(ev["paragraphs"]) < 6:
            diagnostics.append(
                f"REJECT too short ({ev['body_words']}w/{len(ev['paragraphs'])}p < {min_body_words}w/6p) | {item['source_feed']} | {ev['url']}"
            )
            continue

        clean = {k: v for k, v in item.items() if k != "_score"}
        clean.update(ev)
        candidates.append(clean)
        diagnostics.append(
            f"ACCEPT HTTP 200 ({ev['bytes']}B, {ev['body_words']}w, {len(ev['paragraphs'])}p) | {item['source_feed']} | {item['title'][:60]}"
        )

    return target_type, candidates, diagnostics


def main() -> None:
    import sys

    root = Path(__file__).resolve().parent.parent
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    from scripts.ledger import get_ledger_state

    parser = argparse.ArgumentParser(description="Test Gate 1 RSS fetching for Daily English Press")
    parser.add_argument("--test-rss", action="store_true", help="Print fetched RSS candidates & evidence")
    parser.add_argument("--source-type", choices=["auto", "institutional", "media"], default="auto")
    args = parser.parse_args()

    state = get_ledger_state(root / "data" / "ledger.csv")
    target_type, candidates, diagnostics = collect_candidates(
        root / "config" / "sources.json",
        state,
        force_source_type=args.source_type,
        max_candidates=5,
    )
    print(f"Ledger next issue: #{state['next_issue_num']} | last_source_type: {state['last_source_type']}")
    print(f"Target source type: {target_type} ({source_type_zh(target_type)})")
    for line in diagnostics:
        print("  ", line)
    print(f"\nVerified full-text candidates (>=600w, HTTP 200): {len(candidates)}")
    for idx, c in enumerate(candidates, 1):
        print(f"  [{idx}] {c['source_name']} | {c['published_date']} | {c['body_words']}w / {len(c['paragraphs'])}p | {c['title']}")
        print(f"      {c['url']}")


if __name__ == "__main__":
    main()
