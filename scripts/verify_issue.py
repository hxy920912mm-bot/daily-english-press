"""Automated DOM, offline purity, JS syntax, and verbatim evidence verifier (v2)."""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.schema import is_verbatim_substring  # noqa: E402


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


def _extract_dom_info(raw: str) -> dict:
    from bs4 import BeautifulSoup

    soup = BeautifulSoup(raw, "html.parser")
    counts = {
        "section.block": len(soup.select("section.block")),
        ".jump a": len(soup.select(".jump a")),
        ".para": len(soup.select(".para")),
        ".notes .note": len(soup.select(".notes .note")),
        ".vocab tbody tr": len(soup.select(".vocab tbody tr")),
        ".fw": len(soup.select(".fw")),
        ".wt": len(soup.select(".wt")),
        ".wt-b": len(soup.select(".wt-b")),
        ".wt-card.hi": len(soup.select(".wt-card.hi")),
        ".fw-step.fw-quiz": len(soup.select(".fw-step.fw-quiz")),
        ".hard": len(soup.select(".hard")),
        ".blank-item": len(soup.select(".blank-item")),
        ".qa-card": len(soup.select(".qa-card")),
    }
    jump_hrefs = [a.get("href", "") for a in soup.select(".jump a")]
    paras_en = [p.get_text(" ", strip=True) for p in soup.select(".para p.en")]
    chunk_phrases = [b.get_text(" ", strip=True) for b in soup.select(".notes .note b")]
    chunk_per_para = [
        [b.get_text(" ", strip=True) for b in para.select(".notes .note b")]
        for para in soup.select(".para")
    ]
    vocab_examples = [td.get_text(" ", strip=True) for td in soup.select(".vocab tbody td.ex")]
    hard_ens = [el.get_text(" ", strip=True) for el in soup.select(".hard .orig .hl")]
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
    orig_link = soup.select_one("a.btn-orig")
    return {
        "counts": counts,
        "jump_hrefs": jump_hrefs,
        "paras_en": paras_en,
        "chunk_phrases": chunk_phrases,
        "chunk_per_para": chunk_per_para,
        "vocab_examples": vocab_examples,
        "hard_ens": hard_ens,
        "external_assets": external_assets,
        "scripts": scripts,
        "styles": styles,
        "orig_url": orig_link.get("href", "") if orig_link else "",
    }


def _extract_dom_info_fallback(raw: str) -> dict:
    """Stdlib fallback if bs4 is absent (e.g. quick offline test)."""
    def _cnt(pat: str) -> int:
        return len(re.findall(pat, raw, re.S))

    jump_block = re.search(r'<nav class="jump"[^>]*>(.*?)</nav>', raw, re.S)
    jump_hrefs = re.findall(r'href="([^"]+)"', jump_block.group(1)) if jump_block else []
    para_blocks = re.findall(r'<div class="para"[^>]*>(.*?)</div>\s*(?=<div class="para"|</section>)', raw, re.S)
    paras_en = []
    chunk_per_para = []
    chunk_phrases = []
    for pb in para_blocks:
        mp = re.search(r'<p class="en">(.*?)</p>', pb, re.S)
        paras_en.append(re.sub(r"<[^>]+>", "", mp.group(1)) if mp else "")
        chs = [re.sub(r"<[^>]+>", "", x) for x in re.findall(r'<span class="note"><b>(.*?)</b>', pb, re.S)]
        chunk_per_para.append(chs)
        chunk_phrases.extend(chs)
    vocab_examples = [re.sub(r"<[^>]+>", "", x) for x in re.findall(r'<td class="ex">(.*?)</td>', raw, re.S)]
    hard_ens = [re.sub(r"<[^>]+>", "", x) for x in re.findall(r'<p class="orig"><span class="hl">(.*?)</span></p>', raw, re.S)]
    import html as _h
    paras_en = [_h.unescape(x).strip() for x in paras_en]
    chunk_per_para = [[_h.unescape(c).strip() for c in lst] for lst in chunk_per_para]
    chunk_phrases = [_h.unescape(c).strip() for c in chunk_phrases]
    vocab_examples = [_h.unescape(x).strip() for x in vocab_examples]
    hard_ens = [_h.unescape(x).strip() for x in hard_ens]
    counts = {
        "section.block": _cnt(r'<section class="block"'),
        ".jump a": len(jump_hrefs),
        ".para": _cnt(r'<div class="para"'),
        ".notes .note": _cnt(r'<span class="note">'),
        ".vocab tbody tr": _cnt(r'<td class="vw">'),
        ".fw": _cnt(r'<article class="fw"'),
        ".wt": _cnt(r'<div class="wt"'),
        ".wt-b": _cnt(r'<div class="wt-b"'),
        ".wt-card.hi": _cnt(r'class="wt-card hi"'),
        ".fw-step.fw-quiz": _cnt(r'class="fw-step fw-quiz"'),
        ".hard": _cnt(r'<div class="hard"'),
        ".blank-item": _cnt(r'<div class="blank-item"'),
        ".qa-card": _cnt(r'<div class="qa-card"'),
    }
    ext = re.findall(r'<(?:img|script|link)[^>]+(?:src|href)="(https?://[^"]+)"', raw, re.I)
    scripts = re.findall(r"<script(?:\s[^>]*)?>(.*?)</script>", raw, re.S | re.I)
    styles = re.findall(r"<style(?:\s[^>]*)?>(.*?)</style>", raw, re.S | re.I)
    orig_m = re.search(r'<a class="btn-orig" href="([^"]+)"', raw)
    return {
        "counts": counts,
        "jump_hrefs": jump_hrefs,
        "paras_en": paras_en,
        "chunk_phrases": chunk_phrases,
        "chunk_per_para": chunk_per_para,
        "vocab_examples": vocab_examples,
        "hard_ens": hard_ens,
        "external_assets": ext,
        "scripts": scripts,
        "styles": styles,
        "orig_url": orig_m.group(1) if orig_m else "",
    }


def verify_issue_html(
    path: Path,
    evidence_json: Path | None = None,
    words_json: Path | None = None,
    print_report: bool = False,
) -> list[str]:
    """Verify DOM structure, offline purity, JS syntax, and 100% verbatim quote hits."""
    errors: list[str] = []
    if not path.exists() or path.stat().st_size < 1000:
        return [f"File missing or unexpectedly small: {path}"]

    raw = path.read_text(encoding="utf-8")
    try:
        info = _extract_dom_info(raw)
    except ImportError:
        info = _extract_dom_info_fallback(raw)

    # 1. Exact DOM contract checks
    exact = {
        "section.block": 8,
        ".jump a": 8,
        ".fw": 5,
        ".wt": 5,
        ".wt-b": 15,
        ".wt-card.hi": 5,
        ".fw-step.fw-quiz": 1,
        ".hard": 4,
        ".blank-item": 5,
        ".qa-card": 3,
    }
    for sel, exp in exact.items():
        actual = info["counts"][sel]
        if actual != exp:
            errors.append(f"DOM count mismatch '{sel}': expected {exp}, got {actual}")

    if not (4 <= info["counts"][".para"] <= 5):
        errors.append(f"Expected 4-5 paragraphs (.para), got {info['counts']['.para']}")
    if not (14 <= info["counts"][".vocab tbody tr"] <= 16):
        errors.append(f"Expected 14-16 vocab rows, got {info['counts']['.vocab tbody tr']}")
    if info["counts"][".notes .note"] != info["counts"][".para"] * 3:
        errors.append(
            f"Expected 3 verbatim chunks per paragraph ({info['counts']['.para']*3}), got {info['counts']['.notes .note']}"
        )

    hrefs = info["jump_hrefs"]
    if len(hrefs) >= 4 and hrefs[3] != "#fsw":
        errors.append(f"4th .jump link must be '#fsw', got '{hrefs[3]}'")

    # 2. Anti-demo & offline purity
    if re.search(r"Demo\s+Sample|MIT\s+News\s*\(Demo", raw, re.I):
        errors.append("Forbidden Demo Sample content detected.")
    if "每日外刊精读主页.html" in raw:
        errors.append("Legacy backlink '每日外刊精读主页.html' found; must use '../index.html'.")
    if info["external_assets"]:
        errors.append(f"External assets forbidden: {info['external_assets']}")
    joined_css = "\n".join(info["styles"])
    for bad_token in ("@import", "@font-face", "fonts.googleapis", "miaoda", "feishu"):
        if bad_token in joined_css.lower():
            errors.append(f"Forbidden CSS token found: '{bad_token}'")
    if re.search(r"url\(\s*['\"]?https?://", joined_css, re.I):
        errors.append("External url(http...) found inside <style>")
    if not re.search(r"@media\s*\(\s*max-width\s*:\s*760px\s*\)", joined_css):
        errors.append("Missing responsive @media (max-width: 760px) rule for .wt-cols")

    # 3. Verbatim hit checks directly on the rendered HTML
    combined_en = "\n".join(info["paras_en"])
    v_total = len(info["vocab_examples"])
    v_hit = sum(1 for ex in info["vocab_examples"] if is_verbatim_substring(ex, combined_en))
    if v_hit != v_total:
        misses = [ex for ex in info["vocab_examples"] if not is_verbatim_substring(ex, combined_en)]
        errors.append(f"VERBATIM vocab examples {v_hit}/{v_total} (misses: {misses[:3]})")

    c_total = len(info["chunk_phrases"])
    c_hit = 0
    c_misses = []
    for p_en, chs in zip(info["paras_en"], info["chunk_per_para"]):
        for ch in chs:
            if is_verbatim_substring(ch, p_en):
                c_hit += 1
            else:
                c_misses.append(ch)
    if c_hit != c_total:
        errors.append(f"VERBATIM chunks {c_hit}/{c_total} (misses: {c_misses[:3]})")

    h_total = len(info["hard_ens"])
    h_hit = sum(1 for s in info["hard_ens"] if is_verbatim_substring(s, combined_en))
    if h_hit != h_total:
        misses = [s[:60] for s in info["hard_ens"] if not is_verbatim_substring(s, combined_en)]
        errors.append(f"VERBATIM long sentences {h_hit}/{h_total} (misses: {misses[:2]})")

    # 4. Evidence JSON checks (if provided)
    ev_summary = "skipped"
    if evidence_json and evidence_json.exists():
        ev = json.loads(evidence_json.read_text(encoding="utf-8"))
        if ev.get("http_status") != 200:
            errors.append(f"Evidence http_status={ev.get('http_status')} != 200")
        if int(ev.get("bytes", 0)) <= 0:
            errors.append("Evidence bytes <= 0")
        if int(ev.get("body_words", 0)) < 600:
            errors.append(f"Evidence body_words={ev.get('body_words')} < 600")
        ratio = float(ev.get("quote_ratio", 1.0))
        if ratio > 0.45:
            errors.append(f"Evidence quote_ratio={ratio:.1%} > 45.0%")
        ev_summary = f"HTTP {ev.get('http_status')} | {ev.get('bytes')}B | body={ev.get('body_words')}w | ratio={ratio:.1%}"

    if words_json and words_json.exists():
        w_list = json.loads(words_json.read_text(encoding="utf-8"))
        if not (14 <= len(w_list) <= 16):
            errors.append(f"words.json count={len(w_list)} not in 14..16")

    # 5. Inline JS syntax & handler checks
    joined_js = "\n".join(info["scripts"])
    if not joined_js.strip():
        errors.append("Inline <script> is missing or empty")
    else:
        for req_marker in ("speechSynthesis", "checkBlanksBtn", "qa-toggle", "writingToggleBtn", "toTopBtn", "zh-btn"):
            if req_marker not in joined_js:
                errors.append(f"Missing JS handler marker: '{req_marker}'")
        js_err = _check_js_syntax(joined_js)
        if js_err:
            errors.append(f"Inline JS syntax error: {js_err}")

    if print_report:
        print(f"VERBATIM SCORECARD: vocab={v_hit}/{v_total} | chunks={c_hit}/{c_total} | hard={h_hit}/{h_total}")
        print(f"EVIDENCE: {ev_summary}")
        print(f"STRUCTURE: sections={info['counts']['section.block']} jump={info['counts']['.jump a']} para={info['counts']['.para']} vocab={info['counts']['.vocab tbody tr']} fsw={info['counts']['.fw']} branches={info['counts']['.wt-b']} hi={info['counts']['.wt-card.hi']}")

    return errors


def main() -> None:
    parser = argparse.ArgumentParser(description="Verify v2 issue HTML & verbatim evidence")
    parser.add_argument("file", help="Path to issue HTML file")
    parser.add_argument("--evidence", type=str, help="Path to data/<date>.json")
    parser.add_argument("--words", type=str, help="Path to data/<date>-words.json")
    args = parser.parse_args()

    errs = verify_issue_html(
        Path(args.file),
        evidence_json=Path(args.evidence) if args.evidence else None,
        words_json=Path(args.words) if args.words else None,
        print_report=True,
    )
    if errs:
        print("VERIFICATION FAILED:")
        for e in errs:
            print(f"  - {e}")
        sys.exit(1)
    print("VERIFICATION PASSED: All v2 verbatim, evidence, DOM, offline, and JS checks succeeded.")


if __name__ == "__main__":
    main()
