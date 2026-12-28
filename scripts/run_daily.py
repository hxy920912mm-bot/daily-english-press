"""Main orchestration script for daily automated Daily English Press builds."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
import tempfile
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

try:
    from dotenv import load_dotenv

    load_dotenv(ROOT / ".env")
except ImportError:
    pass

from scripts.build_issue import (  # noqa: E402
    patch_prev_issue_next_link,
    rebuild_homepage_and_pwa,
    render_fallback_notice_html,
    render_issue_html,
)
from scripts.build_pwa_icons import build_icons  # noqa: E402
from scripts.fetcher import collect_candidates, resolve_target_source_type, source_type_zh  # noqa: E402
from scripts.llm_generator import generate_issue_json  # noqa: E402
from scripts.schema import sanitize_filename_part, validate_issue_data  # noqa: E402
from scripts.verify_issue import verify_issue_html  # noqa: E402


def _today_shanghai() -> str:
    try:
        from zoneinfo import ZoneInfo

        return dt.datetime.now(ZoneInfo("Asia/Shanghai")).strftime("%Y-%m-%d")
    except Exception:
        tz = dt.timezone(dt.timedelta(hours=8))
        return dt.datetime.now(tz).strftime("%Y-%m-%d")


def _load_ledger(ledger_path: Path) -> dict[str, Any]:
    if ledger_path.exists():
        return json.loads(ledger_path.read_text(encoding="utf-8"))
    return {"next_issue_num": 1, "last_source_type": None, "issues": []}


def _save_ledger(ledger_path: Path, ledger: dict[str, Any]) -> None:
    ledger_path.parent.mkdir(parents=True, exist_ok=True)
    ledger_path.write_text(json.dumps(ledger, ensure_ascii=False, indent=2), encoding="utf-8")


def _init_ledger(ledger_path: Path, next_issue: int, last_source_type: str | None) -> None:
    ledger = _load_ledger(ledger_path)
    ledger["next_issue_num"] = next_issue
    ledger["last_source_type"] = last_source_type
    _save_ledger(ledger_path, ledger)
    print(f"Updated ledger: next_issue_num={next_issue}, last_source_type={last_source_type}")


def _publish_issue(
    issue_data: dict[str, Any],
    ledger: dict[str, Any],
    ledger_path: Path,
    dry_run: bool = False,
) -> Path:
    errors = validate_issue_data(issue_data)
    if errors:
        raise ValueError("Issue JSON failed schema validation:\n" + "\n".join(f"  - {e}" for e in errors))

    short = sanitize_filename_part(issue_data["short_zh_title"])
    filename = f'{issue_data["date"]}-{short}.html'
    prev_issue = ledger["issues"][-1] if ledger.get("issues") else None

    rendered_html = render_issue_html(issue_data, prev_issue=prev_issue, next_issue=None)

    # Verify in temporary file BEFORE mutating ledger or site/
    with tempfile.NamedTemporaryFile("w", suffix=".html", encoding="utf-8", delete=False) as tf:
        tf.write(rendered_html)
        tmp_path = Path(tf.name)
    try:
        verify_errors = verify_issue_html(tmp_path)
        if verify_errors:
            raise RuntimeError(
                "Generated HTML failed automated verification:\n"
                + "\n".join(f"  - {e}" for e in verify_errors)
            )
    finally:
        tmp_path.unlink(missing_ok=True)

    if dry_run:
        print(f"[DRY RUN] Verified successfully. Would write site/issues/{filename}")
        return ROOT / "site" / "issues" / filename

    issues_dir = ROOT / "site" / "issues"
    issues_dir.mkdir(parents=True, exist_ok=True)
    out_path = issues_dir / filename
    out_path.write_text(rendered_html, encoding="utf-8")

    # Patch previous issue's next-issue nav link
    if prev_issue and prev_issue.get("filename"):
        prev_path = issues_dir / prev_issue["filename"]
        patch_prev_issue_next_link(prev_path, filename, issue_data["issue_num"], issue_data["zh_title"])

    # Record in ledger (deduplicate if re-running same issue filename)
    record = {
        "issue_num": issue_data["issue_num"],
        "date": issue_data["date"],
        "filename": filename,
        "category": issue_data["category"],
        "difficulty": issue_data["difficulty"],
        "en_title": issue_data["en_title"],
        "zh_title": issue_data["zh_title"],
        "summary_one_liner": issue_data["summary_one_liner"],
        "source_name": issue_data["source_name"],
        "source_type": issue_data["source_type"],
        "source_url": issue_data["source_url"],
        "vocab_count": len(issue_data["vocab"]),
        "topics": issue_data["topics"],
    }
    ledger_issues = [x for x in ledger.get("issues", []) if x.get("filename") != filename]
    ledger_issues.append(record)
    ledger_issues.sort(key=lambda x: (int(x["issue_num"]), x["date"]))
    ledger["issues"] = ledger_issues
    ledger["next_issue_num"] = max(int(x["issue_num"]) for x in ledger_issues) + 1
    ledger["last_source_type"] = issue_data["source_type"]
    _save_ledger(ledger_path, ledger)

    # Ensure PWA icons & rebuild homepage + manifest + sw.js
    build_icons(ROOT / "site" / "icons")
    rebuild_homepage_and_pwa(ROOT, ledger)

    # Print concise delivery report
    fsw_words = [w["word"] for w in issue_data["fsw"]["words"]]
    print("=== 每日外刊精读 · 构建完成 ===")
    print(f"期号与标题：第 {issue_data['issue_num']} 期｜{issue_data['zh_title']}（{issue_data['en_title']}）")
    print(f"来源与台账：{issue_data['source_name']}｜{issue_data['source_type']}｜分类：{issue_data['category']}")
    print(f"四步法词汇：{', '.join(fsw_words)}")
    print("自检结果：PASS（DOM 计数、离线纯净度、响应式 CSS 与内联 JS 校验全部通过）")
    print(f"产出文件：{out_path}")
    print(f"主页与 PWA：{ROOT / 'site' / 'index.html'}")
    return out_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Daily English Press automated build runner")
    parser.add_argument("--demo", action="store_true", help="Build from data/sample_issue.json without API key")
    parser.add_argument("--from-json", type=str, help="Build from a custom structured issue JSON file")
    parser.add_argument("--init-ledger", action="store_true", help="Initialize/adjust next issue number & source type")
    parser.add_argument("--next-issue", type=int, help="Next issue number (with --init-ledger)")
    parser.add_argument("--last-source-type", choices=["机构稿", "媒体稿", "none"], help="Previous source type (with --init-ledger)")
    parser.add_argument("--force-source-type", choices=["auto", "institutional", "media"], default="auto")
    parser.add_argument("--dry-run", action="store_true", help="Validate & render without modifying site/ or ledger")
    args = parser.parse_args()

    ledger_path = ROOT / "data" / "ledger.json"

    if args.init_ledger:
        if args.next_issue is None or args.next_issue < 1:
            parser.error("--init-ledger requires --next-issue >= 1")
        lst = None if args.last_source_type in (None, "none") else args.last_source_type
        _init_ledger(ledger_path, args.next_issue, lst)
        return

    ledger = _load_ledger(ledger_path)

    if args.demo or args.from_json:
        src_path = (ROOT / "data" / "sample_issue.json") if args.demo else Path(args.from_json)
        issue_data = json.loads(src_path.read_text(encoding="utf-8"))
        if args.demo:
            # Keep demo reproducible while honoring current next_issue_num when ledger is fresh
            if not ledger.get("issues"):
                issue_data["issue_num"] = int(ledger.get("next_issue_num", 1))
        _publish_issue(issue_data, ledger, ledger_path, dry_run=args.dry_run)
        return

    # Live cloud automated mode
    date_str = _today_shanghai()
    issue_num = int(ledger.get("next_issue_num", len(ledger.get("issues", [])) + 1))
    target_en, candidates, diagnostics = collect_candidates(
        ROOT / "config" / "sources.json",
        ledger,
        force_source_type=args.force_source_type,
        max_candidates=4,
    )
    target_zh = source_type_zh(target_en)

    if not candidates:
        reason = f"今日在「{target_zh}」源池中未能抓到符合长度与版权规范的可用英文文章（不编造内容、不消耗期号）。"
        print(reason)
        if not args.dry_run:
            issues_dir = ROOT / "site" / "issues"
            issues_dir.mkdir(parents=True, exist_ok=True)
            notice_path = issues_dir / f"{date_str}-暂停说明.html"
            notice_path.write_text(
                render_fallback_notice_html(date_str, reason, diagnostics),
                encoding="utf-8",
            )
            build_icons(ROOT / "site" / "icons")
            rebuild_homepage_and_pwa(ROOT, ledger)
            print(f"Wrote fallback notice: {notice_path}")
        return

    recent_topics: list[str] = []
    for item in ledger.get("issues", [])[-8:]:
        recent_topics.extend(item.get("topics", []))

    issue_data = generate_issue_json(
        candidates=candidates,
        issue_num=issue_num,
        date_str=date_str,
        source_type_zh=target_zh,
        recent_topics=recent_topics,
    )
    _publish_issue(issue_data, ledger, ledger_path, dry_run=args.dry_run)


if __name__ == "__main__":
    main()
