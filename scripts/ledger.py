"""Authoritative CSV ledger helper (data/ledger.csv) for Daily English Press."""

from __future__ import annotations

import csv
import hashlib
from pathlib import Path
from typing import Any

FIELDNAMES = ["issue_no", "date", "source_type", "source", "filename", "md5", "url", "topics"]


def file_md5(path: Path) -> str:
    return hashlib.md5(path.read_text(encoding="utf-8").encode("utf-8")).hexdigest()


def load_ledger_rows(ledger_csv: Path) -> list[dict[str, str]]:
    if not ledger_csv.exists():
        return []
    with ledger_csv.open("r", encoding="utf-8", newline="") as fh:
        rows = [r for r in csv.DictReader(fh) if (r.get("issue_no") or "").strip()]
    rows.sort(key=lambda r: (int(r["issue_no"]), r.get("date", "")))
    return rows


def save_ledger_rows(ledger_csv: Path, rows: list[dict[str, Any]]) -> None:
    ledger_csv.parent.mkdir(parents=True, exist_ok=True)
    ordered = sorted(rows, key=lambda r: (int(r["issue_no"]), str(r.get("date", ""))))
    with ledger_csv.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=FIELDNAMES, extrasaction="ignore")
        writer.writeheader()
        for r in ordered:
            writer.writerow({k: str(r.get(k, "")).strip() for k in FIELDNAMES})


def append_ledger_row(ledger_csv: Path, row: dict[str, Any]) -> None:
    rows = load_ledger_rows(ledger_csv)
    fname = str(row.get("filename", "")).strip()
    issue_no = str(row.get("issue_no", "")).strip()
    rows = [r for r in rows if r.get("filename") != fname and r.get("issue_no") != issue_no]
    rows.append({k: str(row.get(k, "")).strip() for k in FIELDNAMES})
    save_ledger_rows(ledger_csv, rows)


def get_ledger_state(ledger_csv: Path) -> dict[str, Any]:
    """Return authoritative state derived ONLY from data/ledger.csv."""
    rows = load_ledger_rows(ledger_csv)
    if not rows:
        return {
            "next_issue_num": 1,
            "last_issue": None,
            "last_source_type": None,
            "recent_sources": [],
            "recent_urls": set(),
            "recent_topics": [],
            "rows": [],
        }

    last = rows[-1]
    next_num = max(int(r["issue_no"]) for r in rows) + 1
    last_st = last.get("source_type", "").strip()
    if last_st not in ("机构稿", "媒体稿"):
        last_st = None

    recent_8 = rows[-8:]
    recent_sources = [r.get("source", "").strip() for r in rows[-2:] if r.get("source", "").strip()]
    recent_urls = {r.get("url", "").strip() for r in rows if r.get("url", "").strip()}
    recent_topics: list[str] = []
    for r in rows[-6:]:
        raw_t = (r.get("topics") or "").strip()
        if raw_t:
            for part in raw_t.replace("；", ";").replace("，", ",").replace("|", ";").split(";"):
                for sub in part.split(","):
                    if sub.strip():
                        recent_topics.append(sub.strip())

    return {
        "next_issue_num": next_num,
        "last_issue": {
            "issue_num": int(last["issue_no"]),
            "date": last.get("date", ""),
            "source_type": last.get("source_type", ""),
            "source_name": last.get("source", ""),
            "filename": last.get("filename", ""),
            "url": last.get("url", ""),
            "zh_title": (last.get("topics") or "").split(";")[0] if last.get("topics") else last.get("filename", ""),
        },
        "last_source_type": last_st,
        "recent_sources": recent_sources,
        "recent_urls": recent_urls,
        "recent_topics": recent_topics,
        "recent_count": len(recent_8),
        "rows": rows,
    }
