"""Import legacy issues/*.html into root issues/, merge into data/ledger.csv, and rebuild site/."""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "tools") not in sys.path:
    sys.path.insert(0, str(ROOT / "tools"))

import build_site  # noqa: E402
from scripts.ledger import file_md5, load_ledger_rows, save_ledger_rows  # noqa: E402


def import_legacy_dir(source_dir: Path, root_dir: Path = ROOT) -> int:
    if not source_dir.exists() or not source_dir.is_dir():
        raise FileNotFoundError(f"Source directory not found: {source_dir}")

    dest_issues = root_dir / "issues"
    dest_issues.mkdir(parents=True, exist_ok=True)
    ledger_csv = root_dir / "data" / "ledger.csv"

    existing = {r["filename"]: r for r in load_ledger_rows(ledger_csv)}
    imported = 0

    for src_file in sorted(source_dir.glob("*.html")):
        if "今日未出稿说明" in src_file.name or "暂停说明" in src_file.name:
            continue
        dst_file = dest_issues / src_file.name
        shutil.copy2(src_file, dst_file)
        # Normalize legacy homepage backlink
        raw = dst_file.read_text(encoding="utf-8", errors="replace")
        if "每日外刊精读主页.html" in raw:
            dst_file.write_text(raw.replace("../每日外刊精读主页.html", "../index.html"), encoding="utf-8")

        it = build_site.parse_issue(str(dst_file))
        if not it.get("no"):
            continue
        t_raw = it.get("type", "")
        src_raw = it.get("source", "")
        if "机构稿" in t_raw:
            st = "机构稿"
        elif "媒体稿" in t_raw:
            st = "媒体稿"
        else:
            st = "机构稿" if "sciencedaily" in src_raw.lower() else "媒体稿"

        if src_file.name not in existing:
            imported += 1
        existing[src_file.name] = {
            "issue_no": it["no"],
            "date": it["date"],
            "source_type": st,
            "source": src_raw,
            "filename": src_file.name,
            "md5": file_md5(dst_file),
            "url": it.get("url", ""),
            "topics": it.get("zh", "") or src_file.stem,
        }

    save_ledger_rows(ledger_csv, list(existing.values()))
    subprocess.run(
        [sys.executable, str(root_dir / "tools" / "build_site.py"), "--root", str(root_dir), "--out", str(root_dir / "site")],
        check=True,
    )
    subprocess.run(
        [sys.executable, str(root_dir / "tools" / "verify_site.py"), "--site", str(root_dir / "site"), "--ledger", str(ledger_csv)],
        check=True,
    )
    return imported


def main() -> None:
    parser = argparse.ArgumentParser(description="Import historical issues/*.html and rebuild verifiable site")
    parser.add_argument("source_dir", help="Path to folder containing YYYY-MM-DD-*.html files")
    args = parser.parse_args()
    count = import_legacy_dir(Path(args.source_dir))
    print(f"Imported {count} new issue(s), updated data/ledger.csv, rebuilt & verified site/.")


if __name__ == "__main__":
    main()
