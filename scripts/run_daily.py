"""Main v2 orchestration pipeline for Daily English Press.

Pipeline:
  ledger.csv -> Gate 1 (fetch HTTP 200 & >=600w) -> Gate 2/3 (LLM JSON + verbatim bind)
             -> Gate 4 (verify_issue.py 100% hit rate & quote_ratio <= 45%)
             -> save issues/*.html + append ledger.csv
             -> tools/build_site.py -> tools/verify_site.py (ALL PASS)
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import subprocess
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
    render_fallback_notice_html,
    render_issue_html,
)
from scripts.fetcher import collect_candidates, source_type_zh  # noqa: E402
from scripts.ledger import append_ledger_row, file_md5, get_ledger_state  # noqa: E402
from scripts.llm_generator import generate_issue_json  # noqa: E402
from scripts.schema import compute_verbatim_stats, sanitize_filename_part, validate_issue_data  # noqa: E402
from scripts.verify_issue import verify_issue_html  # noqa: E402


def _today_shanghai() -> str:
    try:
        from zoneinfo import ZoneInfo

        return dt.datetime.now(ZoneInfo("Asia/Shanghai")).strftime("%Y-%m-%d")
    except Exception:
        tz = dt.timezone(dt.timedelta(hours=8))
        return dt.datetime.now(tz).strftime("%Y-%m-%d")


def _run_site_build_and_verify() -> None:
    build_cmd = [sys.executable, str(ROOT / "tools" / "build_site.py"), "--root", str(ROOT), "--out", str(ROOT / "site")]
    subprocess.run(build_cmd, check=True)
    verify_cmd = [
        sys.executable,
        str(ROOT / "tools" / "verify_site.py"),
        "--site",
        str(ROOT / "site"),
        "--ledger",
        str(ROOT / "data" / "ledger.csv"),
    ]
    subprocess.run(verify_cmd, check=True)


def _write_evidence_files(
    data_dir: Path,
    date_str: str,
    issue_data: dict[str, Any],
    evidence: dict[str, Any],
) -> tuple[Path, Path]:
    data_dir.mkdir(parents=True, exist_ok=True)
    ev_path = data_dir / f"{date_str}.json"
    words_path = data_dir / f"{date_str}-words.json"

    ev_record = {
        "issue_no": issue_data["issue_num"],
        "date": date_str,
        "url": evidence["url"],
        "http_status": evidence["http_status"],
        "bytes": evidence["bytes"],
        "fetched_at": evidence["fetched_at"],
        "title": evidence["title"],
        "author": evidence.get("author", ""),
        "published": evidence.get("published_date", ""),
        "source": evidence["source_name"],
        "source_type": issue_data["source_type"],
        "body_words": evidence["body_words"],
        "selected_paragraphs": issue_data.get("selected_paragraphs", []),
        "selected_words": issue_data.get("selected_words", 0),
        "quote_ratio": issue_data.get("quote_ratio", 0.0),
    }
    ev_path.write_text(json.dumps(ev_record, ensure_ascii=False, indent=2), encoding="utf-8")
    words_path.write_text(json.dumps(issue_data["vocab"], ensure_ascii=False, indent=2), encoding="utf-8")
    return ev_path, words_path


def _publish_issue(
    issue_data: dict[str, Any],
    evidence: dict[str, Any],
    ledger_state: dict[str, Any],
    ledger_csv: Path,
    dry_run: bool = False,
) -> Path:
    errors = validate_issue_data(
        issue_data,
        source_body_words=int(evidence["body_words"]),
        allow_demo=False,
    )
    if errors:
        raise ValueError("Issue JSON failed v2 validation:\n" + "\n".join(f"  - {e}" for e in errors))

    short = sanitize_filename_part(issue_data["short_zh_title"])
    filename = f'{issue_data["date"]}-{short}.html'
    prev_issue = ledger_state.get("last_issue")
    rendered_html = render_issue_html(issue_data, prev_issue=prev_issue, next_issue=None)

    # Verify in temporary file BEFORE mutating issues/, data/, or site/
    with tempfile.TemporaryDirectory(prefix="dep_verify_") as td:
        tmp_dir = Path(td)
        tmp_html = tmp_dir / filename
        tmp_html.write_text(rendered_html, encoding="utf-8")
        tmp_ev, tmp_words = _write_evidence_files(tmp_dir, issue_data["date"], issue_data, evidence)
        verify_errors = verify_issue_html(tmp_html, evidence_json=tmp_ev, words_json=tmp_words, print_report=True)
        if verify_errors:
            raise RuntimeError(
                "Generated HTML failed v2 verification gates:\n"
                + "\n".join(f"  - {e}" for e in verify_errors)
            )

    if dry_run:
        print(f"[DRY RUN] All gates passed. Would publish issues/{filename}")
        return ROOT / "issues" / filename

    # Commit evidence + issue + ledger + site
    _write_evidence_files(ROOT / "data", issue_data["date"], issue_data, evidence)
    issues_dir = ROOT / "issues"
    issues_dir.mkdir(parents=True, exist_ok=True)
    out_path = issues_dir / filename
    out_path.write_text(rendered_html, encoding="utf-8")

    # Patch previous issue's next-issue nav link (supports both marker and Issue #46 span)
    if prev_issue and prev_issue.get("filename"):
        prev_path = issues_dir / prev_issue["filename"]
        patch_prev_issue_next_link(prev_path, filename, issue_data["issue_num"], issue_data["zh_title"])

    append_ledger_row(
        ledger_csv,
        {
            "issue_no": issue_data["issue_num"],
            "date": issue_data["date"],
            "source_type": issue_data["source_type"],
            "source": issue_data["source_name"],
            "filename": filename,
            "md5": file_md5(out_path),
            "url": evidence["url"],
            "topics": ";".join(issue_data.get("topics", [])),
        },
    )

    _run_site_build_and_verify()

    stats = compute_verbatim_stats(issue_data)
    print("=== 每日外刊精读 v2 · 发布完成 ===")
    print(f"期号与标题：第 {issue_data['issue_num']} 期｜{issue_data['zh_title']}（{issue_data['en_title']}）")
    print(f"来源与台账：{issue_data['source_name']}｜{issue_data['source_type']}｜{evidence['url']}")
    print(f"引用比例：{issue_data['selected_words']}/{evidence['body_words']} ({issue_data['quote_ratio']:.1%}, ≤45%)")
    print(
        f"逐字命中：例句 {stats['vocab_hit']}/{stats['vocab_total']} | "
        f"语块 {stats['chunk_hit']}/{stats['chunk_total']} | "
        f"长难句 {stats['hard_hit']}/{stats['hard_total']}"
    )
    print(f"产出文件：{out_path}")
    return out_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Daily English Press v2 automated pipeline")
    parser.add_argument("--force-source-type", choices=["auto", "institutional", "media"], default="auto")
    parser.add_argument("--dry-run", action="store_true", help="Fetch, generate, and verify without writing site/ledger")
    args = parser.parse_args()

    ledger_csv = ROOT / "data" / "ledger.csv"
    state = get_ledger_state(ledger_csv)
    date_str = _today_shanghai()
    issue_num = state["next_issue_num"]

    target_en, candidates, diagnostics = collect_candidates(
        ROOT / "config" / "sources.json",
        state,
        force_source_type=args.force_source_type,
        max_candidates=5,
        min_body_words=600,
    )
    target_zh = source_type_zh(target_en)
    print(f"Ledger state: next=#{issue_num} | last_type={state['last_source_type']} | target={target_zh}")
    print(f"Gate 1 accepted candidates: {len(candidates)}")

    if not candidates:
        reason = f"今日在「{target_zh}」源池中未能抓到满足 HTTP 200 且正文 ≥ 600 词的外刊文章（绝不编造、不消耗期号）。"
        print(reason)
        if not args.dry_run:
            issues_dir = ROOT / "issues"
            issues_dir.mkdir(parents=True, exist_ok=True)
            notice_path = issues_dir / f"{date_str}-今日未出稿说明.html"
            notice_path.write_text(
                render_fallback_notice_html(date_str, reason, diagnostics),
                encoding="utf-8",
            )
            _run_site_build_and_verify()
            print(f"Wrote fallback notice and rebuilt site: {notice_path}")
        return

    issue_data, chosen_evidence = generate_issue_json(
        candidates=candidates,
        issue_num=issue_num,
        date_str=date_str,
        source_type_zh=target_zh,
        recent_topics=state["recent_topics"],
    )
    _publish_issue(issue_data, chosen_evidence, state, ledger_csv, dry_run=args.dry_run)


if __name__ == "__main__":
    main()
