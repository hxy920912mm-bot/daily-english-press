"""Automated DOM, offline purity, responsive CSS, and JS verifier."""

from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
import tempfile
from html.parser import HTMLParser
from pathlib import Path


class _SimpleDOMCounter(HTMLParser):
    """Fallback stdlib parser used only if bs4 is not installed."""

    def __init__(self) -> None:
        super().__init__()
        self.counts = {
            "section.block": 0,
            ".jump a": 0,
            ".fw": 0,
            ".wt": 0,
            ".wt-b": 0,
            ".wt-card.hi": 0,
            ".fw-step.fw-quiz": 0,
        }
        self.jump_hrefs: list[str] = []
        self._in_jump = False
        self._jump_depth = 0
        self._tag_stack: list[str] = []
        self.external_assets: list[str] = []
        self.scripts: list[str] = []
        self._in_script = False
        self._cur_script: list[str] = []
        self.styles: list[str] = []
        self._in_style = False
        self._cur_style: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = {k.lower(): (v or "") for k, v in attrs}
        classes = set(attr_map.get("class", "").split())
        self._tag_stack.append(tag.lower())

        if tag == "section" and "block" in classes:
            self.counts["section.block"] += 1
        if "jump" in classes:
            self._in_jump = True
            self._jump_depth = len(self._tag_stack)
        if self._in_jump and tag == "a":
            self.counts[".jump a"] += 1
            self.jump_hrefs.append(attr_map.get("href", ""))
        if "fw" in classes:
            self.counts[".fw"] += 1
        if "wt" in classes:
            self.counts[".wt"] += 1
        if "wt-b" in classes:
            self.counts[".wt-b"] += 1
        if "wt-card" in classes and "hi" in classes:
            self.counts[".wt-card.hi"] += 1
        if "fw-step" in classes and "fw-quiz" in classes:
            self.counts[".fw-step.fw-quiz"] += 1

        if tag == "img" and re.match(r"^https?://", attr_map.get("src", ""), re.I):
            self.external_assets.append(f"<img src={attr_map['src']}>")
        if tag == "script" and re.match(r"^https?://", attr_map.get("src", ""), re.I):
            self.external_assets.append(f"<script src={attr_map['src']}>")
        if tag == "link" and re.match(r"^https?://", attr_map.get("href", ""), re.I):
            self.external_assets.append(f"<link href={attr_map['href']}>")

        if tag == "script" and not attr_map.get("src"):
            self._in_script = True
            self._cur_script = []
        if tag == "style":
            self._in_style = True
            self._cur_style = []

    def handle_data(self, data: str) -> None:
        if self._in_script:
            self._cur_script.append(data)
        if self._in_style:
            self._cur_style.append(data)

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t == "script" and self._in_script:
            self.scripts.append("".join(self._cur_script))
            self._in_script = False
        if t == "style" and self._in_style:
            self.styles.append("".join(self._cur_style))
            self._in_style = False
        if self._in_jump and len(self._tag_stack) == self._jump_depth:
            self._in_jump = False
        if self._tag_stack:
            self._tag_stack.pop()


def _parse_html(raw: str) -> dict:
    try:
        from bs4 import BeautifulSoup

        soup = BeautifulSoup(raw, "html.parser")
        counts = {
            "section.block": len(soup.select("section.block")),
            ".jump a": len(soup.select(".jump a")),
            ".fw": len(soup.select(".fw")),
            ".wt": len(soup.select(".wt")),
            ".wt-b": len(soup.select(".wt-b")),
            ".wt-card.hi": len(soup.select(".wt-card.hi")),
            ".fw-step.fw-quiz": len(soup.select(".fw-step.fw-quiz")),
        }
        jump_hrefs = [a.get("href", "") for a in soup.select(".jump a")]
        external_assets = []
        for img in soup.find_all("img", src=True):
            if re.match(r"^https?://", img["src"], re.I):
                external_assets.append(f"<img src={img['src']}>")
        for sc in soup.find_all("script", src=True):
            if re.match(r"^https?://", sc["src"], re.I):
                external_assets.append(f"<script src={sc['src']}>")
        for lk in soup.find_all("link", href=True):
            if re.match(r"^https?://", lk["href"], re.I):
                external_assets.append(f"<link href={lk['href']}>")
        scripts = [sc.string or sc.get_text() for sc in soup.find_all("script") if not sc.get("src")]
        styles = [st.string or st.get_text() for st in soup.find_all("style")]
        return {
            "counts": counts,
            "jump_hrefs": jump_hrefs,
            "external_assets": external_assets,
            "scripts": scripts,
            "styles": styles,
        }
    except ImportError:
        p = _SimpleDOMCounter()
        p.feed(raw)
        return {
            "counts": p.counts,
            "jump_hrefs": p.jump_hrefs,
            "external_assets": p.external_assets,
            "scripts": p.scripts,
            "styles": p.styles,
        }


def _check_js_syntax(js_code: str) -> str | None:
    node = shutil.which("node")
    if not node:
        return None
    with tempfile.NamedTemporaryFile("w", suffix=".js", encoding="utf-8", delete=False) as tf:
        tf.write(js_code)
        tmp_path = Path(tf.name)
    try:
        proc = subprocess.run([node, "--check", str(tmp_path)], capture_output=True, text=True, timeout=10)
        if proc.returncode != 0:
            return (proc.stderr or proc.stdout).strip()
        return None
    finally:
        tmp_path.unlink(missing_ok=True)


def verify_issue_html(path: Path) -> list[str]:
    """Return a list of verification error messages for an issue HTML file."""
    errors: list[str] = []
    if not path.exists() or path.stat().st_size < 1000:
        return [f"File missing or unexpectedly small: {path}"]

    raw = path.read_text(encoding="utf-8")
    parsed = _parse_html(raw)

    expected = {
        "section.block": 8,
        ".jump a": 8,
        ".fw": 5,
        ".wt": 5,
        ".wt-b": 15,
        ".wt-card.hi": 5,
        ".fw-step.fw-quiz": 1,
    }
    for sel, exp in expected.items():
        actual = parsed["counts"][sel]
        if actual != exp:
            errors.append(f"DOM count mismatch for '{sel}': expected {exp}, got {actual}")

    hrefs = parsed["jump_hrefs"]
    if len(hrefs) >= 4 and hrefs[3] != "#fsw":
        errors.append(f"4th .jump link must be '#fsw', got '{hrefs[3]}'")

    if parsed["external_assets"]:
        errors.append(f"External assets forbidden: {parsed['external_assets']}")

    joined_css = "\n".join(parsed["styles"])
    for bad_token in ("@import", "fonts.googleapis", "miaoda", "feishu"):
        if bad_token in joined_css.lower():
            errors.append(f"Forbidden CSS token found: '{bad_token}'")
    if re.search(r"url\(\s*['\"]?https?://", joined_css, re.I):
        errors.append("External url(http...) found inside <style>")

    if not re.search(r"@media\s*\(\s*max-width\s*:\s*760px\s*\)", joined_css):
        errors.append("Missing responsive @media (max-width: 760px) rule for .wt-cols")

    for bad_word in ("省略同上", "TBD", "TODO:"):
        if bad_word in raw:
            errors.append(f"Placeholder text found: '{bad_word}'")

    joined_js = "\n".join(parsed["scripts"])
    if not joined_js.strip():
        errors.append("Inline <script> is missing or empty")
    else:
        for req_marker in ("speechSynthesis", "checkBlanksBtn", "qa-toggle", "writingToggleBtn", "toTopBtn"):
            if req_marker not in joined_js:
                errors.append(f"Missing JS handler marker: '{req_marker}'")
        js_err = _check_js_syntax(joined_js)
        if js_err:
            errors.append(f"Inline JS syntax error: {js_err}")

    return errors


def verify_site(root_dir: Path) -> list[str]:
    """Verify homepage, PWA files, and all issue HTML pages inside site/."""
    errors: list[str] = []
    site = root_dir / "site"
    required = [
        site / "index.html",
        site / "每日外刊精读主页.html",
        site / "manifest.webmanifest",
        site / "sw.js",
        site / "icons" / "icon-192.png",
        site / "icons" / "icon-512.png",
        site / "icons" / "icon.svg",
    ]
    for req in required:
        if not req.exists() or req.stat().st_size == 0:
            errors.append(f"Missing or empty site file: {req}")

    issues_dir = site / "issues"
    if issues_dir.exists():
        for html_file in sorted(issues_dir.glob("*.html")):
            if "暂停说明" in html_file.name:
                continue
            file_errs = verify_issue_html(html_file)
            for err in file_errs:
                errors.append(f"[{html_file.name}] {err}")
    return errors


def main() -> None:
    parser = argparse.ArgumentParser(description="Verify Daily English Press HTML output")
    parser.add_argument("file", nargs="?", help="Path to a single issue HTML file")
    parser.add_argument("--site", action="store_true", help="Verify full site/ directory and all issues")
    args = parser.parse_args()

    root = Path(__file__).resolve().parent.parent
    if args.site:
        errs = verify_site(root)
    elif args.file:
        errs = verify_issue_html(Path(args.file))
    else:
        errs = verify_site(root)

    if errs:
        print("VERIFICATION FAILED:")
        for e in errs:
            print(f"  - {e}")
        sys.exit(1)
    print("VERIFICATION PASSED: All DOM counts, offline checks, responsive CSS, and JS checks succeeded.")


if __name__ == "__main__":
    main()
