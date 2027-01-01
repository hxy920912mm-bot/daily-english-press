"""Editorial Notebook (Personal Design Studio) offline single-file HTML renderer v3."""

from __future__ import annotations

import html
import json
import re
from pathlib import Path
from typing import Any

from scripts.schema import count_words
from scripts.svg_art import generate_island_svg
from scripts.theme_tokens import get_editorial_tokens_css


def _esc(val: Any) -> str:
    return html.escape(str(val), quote=True)


def _fmt_bold(val: Any) -> str:
    """Escape HTML first, then convert safe **bold** markers to <b>."""
    escaped = _esc(val)
    return re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", escaped)


def _fmt_strong(val: Any) -> str:
    """Escape HTML first, then convert safe **bold** markers to <strong> (keeps .notes .note b clean)."""
    escaped = _esc(val)
    return re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", escaped)


def _rich_paras(text: str, dropcap_first: bool = False) -> str:
    """Split text on blank lines into clean editorial paragraphs with safe bold."""
    chunks = [c.strip() for c in re.split(r"\n{2,}", text.strip()) if c.strip()]
    if not chunks:
        return ""
    out = []
    for i, ch in enumerate(chunks):
        cls = ' class="ds-dropcap"' if (dropcap_first and i == 0) else ""
        inner = _fmt_bold(ch).replace("\n", "<br>")
        out.append(f"<p{cls}>{inner}</p>")
    return "".join(out)


def _safe_json_for_script(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False).replace("</", "<\\/")


ISSUE_LAYOUT_CSS = r"""
*, *::before, *::after { box-sizing: border-box; }
html { scroll-behavior: smooth; -webkit-text-size-adjust: 100%; text-size-adjust: 100%; }
body {
  margin: 0;
  background-color: var(--ds-bg);
  background-image: var(--ds-canvas-pattern);
  color: var(--ds-text-primary);
  font-family: var(--ds-font-sans);
  font-size: 16.5px;
  line-height: var(--ds-body-lh, 1.8);
  -webkit-font-smoothing: antialiased;
  overflow-x: hidden;
  transition: background-color 260ms ease, color 260ms ease;
}

a { color: var(--ds-accent); text-decoration: none; }
a:hover { text-decoration: underline; }
a, button { -webkit-tap-highlight-color: transparent; }
button:focus-visible, a:focus-visible, input:focus-visible, textarea:focus-visible, select:focus-visible {
  outline: 2px solid var(--ds-accent-alt);
  outline-offset: 2px;
}

/* --- Masthead & Reading Progress Hairline --- */
.topbar {
  position: sticky;
  top: 0;
  z-index: 200;
  background: var(--ds-bg);
  border-bottom: 1px solid var(--ds-border-strong);
}
.topbar-inner {
  max-width: 1120px;
  margin: 0 auto;
  padding: 10px 20px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}
.brand-group { display: flex; align-items: center; gap: 14px; }
.brand {
  font-family: var(--ds-font-heading);
  font-size: 1.08rem;
  font-weight: 700;
  color: var(--ds-text-primary);
  letter-spacing: -0.01em;
}
.brand span { color: var(--ds-accent-alt); font-style: italic; margin-left: 2px; }
.brand:hover { text-decoration: none; }
.home-link {
  font-size: 0.84rem;
  color: var(--ds-text-secondary);
  border-left: 1px solid var(--ds-border-strong);
  padding-left: 12px;
  white-space: nowrap;
}
.home-link:hover { color: var(--ds-accent-alt); text-decoration: none; }
.mode-btn {
  min-height: 40px;
  padding: 0 12px;
  border: 1px solid var(--ds-border-strong);
  border-radius: 2px;
  background: transparent;
  color: var(--ds-text-primary);
  font-family: var(--ds-font-serif);
  font-size: 0.84rem;
  cursor: pointer;
  white-space: nowrap;
}
.mode-btn:hover { border-color: var(--ds-accent-alt); color: var(--ds-accent-alt); }

.read-progress {
  position: relative;
  height: 2px;
  width: 100%;
  background: var(--ds-border);
}
.read-progress-fill {
  position: relative;
  height: 100%;
  width: 0%;
  background: var(--ds-text-primary);
  transition: width 80ms linear;
}
.read-progress-fill::after {
  content: "";
  position: absolute;
  right: -4px;
  top: 50%;
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: var(--ds-accent-alt);
  transform: translateY(-50%);
}

/* --- Editorial Front-Page Hero (Paper & Double Ink Rule) --- */
.hero {
  max-width: 1120px;
  width: 100%;
  min-width: 0;
  margin: 0 auto;
  padding: 28px 20px 26px;
}
.hero-frame {
  min-width: 0;
  max-width: 100%;
  border-top: 3px solid var(--ds-text-primary);
  border-bottom: 1px solid var(--ds-border-strong);
  padding: 26px 0 28px;
  display: grid;
  grid-template-columns: minmax(0, 1.38fr) minmax(240px, 0.82fr);
  gap: 32px;
  align-items: center;
}
.badges {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px 12px;
  margin-bottom: 14px;
}
.badge {
  font-family: var(--ds-font-serif);
  font-style: italic;
  font-size: 0.82rem;
  color: var(--ds-text-secondary);
  padding: 2px 8px;
  border: 1px solid var(--ds-border-strong);
  border-radius: 2px;
  background: transparent;
}
.badge.cat {
  border-color: var(--ds-accent-alt);
  color: var(--ds-accent-alt);
  font-style: normal;
  font-weight: 700;
  font-size: 0.78rem;
  letter-spacing: 0.04em;
}
.badge.no {
  border-color: var(--ds-text-primary);
  background: var(--ds-text-primary);
  color: var(--ds-bg);
  font-style: normal;
  font-family: var(--ds-font-mono);
  font-variant-numeric: tabular-nums;
  font-size: 0.76rem;
}
.badge.type {
  border-style: dashed;
  color: var(--ds-accent);
  border-color: var(--ds-border-strong);
}

.hero h1 {
  margin: 0 0 14px;
  font-family: var(--ds-font-heading);
  font-size: clamp(1.18rem, 2.1vw, 1.48rem);
  font-weight: 400;
  font-style: italic;
  color: var(--ds-text-secondary);
  line-height: 1.4;
}
.hero h1 .zh {
  display: block;
  margin-top: 10px;
  font-style: normal;
  font-size: clamp(1.85rem, 3.6vw, 2.6rem);
  font-weight: 700;
  line-height: 1.2;
  letter-spacing: -0.02em;
  color: var(--ds-text-primary);
}
.meta {
  font-size: 0.9rem;
  color: var(--ds-text-muted);
  margin: 0 0 20px;
  line-height: 1.7;
  font-variant-numeric: tabular-nums;
}
.meta b { color: var(--ds-text-primary); font-weight: 600; }
.hero-actions { display: flex; flex-wrap: wrap; gap: 10px; }

.btn-orig, .btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  min-height: 42px;
  padding: 0 18px;
  border-radius: 2px;
  border: 1px solid var(--ds-text-primary);
  font-family: var(--ds-font-sans);
  font-size: 0.88rem;
  font-weight: 600;
  cursor: pointer;
  transition: background 200ms ease, color 200ms ease, border-color 200ms ease;
}
.btn-orig, .btn-primary {
  background: var(--ds-text-primary);
  color: var(--ds-bg);
}
.btn-orig:hover, .btn-primary:hover {
  background: var(--ds-accent-alt);
  border-color: var(--ds-accent-alt);
  color: #FAF8F5;
  text-decoration: none;
}
.btn-ghost, .btn-outline, .btn-soft {
  background: transparent;
  color: var(--ds-text-primary);
  border-color: var(--ds-border-strong);
}
.btn-ghost:hover, .btn-outline:hover, .btn-soft:hover {
  border-color: var(--ds-text-primary);
  background: var(--ds-surface-alt);
  text-decoration: none;
}

.hero-art svg.island { width: 100%; height: auto; display: block; }

/* --- Editorial Shell: Left Sticky TOC + 760px Paper Column --- */
.editorial-shell {
  max-width: 1120px;
  width: 100%;
  min-width: 0;
  margin: 0 auto;
  padding: 18px 20px 64px;
  display: grid;
  grid-template-columns: 188px minmax(0, 760px);
  gap: 44px;
  align-items: start;
}
.toc-aside {
  position: sticky;
  top: 76px;
  min-width: 0;
  max-width: 100%;
}
.toc-label {
  font-family: var(--ds-font-mono);
  font-size: 0.72rem;
  letter-spacing: 0.14em;
  text-transform: uppercase;
  color: var(--ds-text-muted);
  margin: 0 0 10px 12px;
}
.jump {
  display: flex;
  flex-direction: column;
  gap: 2px;
}
.jump a {
  display: block;
  padding: 6px 12px;
  border-left: 2px solid var(--ds-border);
  font-size: 0.85rem;
  color: var(--ds-text-muted);
  font-family: var(--ds-font-serif);
  transition: color 180ms ease, border-color 180ms ease;
}
.jump a:hover {
  color: var(--ds-text-primary);
  border-left-color: var(--ds-border-strong);
  text-decoration: none;
}
.jump a.is-active {
  color: var(--ds-text-primary);
  border-left-color: var(--ds-accent-alt);
  font-weight: 700;
}

main.column { min-width: 0; max-width: 100%; }

/* --- Paper-Topline Sections (Zero Carditis!) --- */
section.block {
  min-width: 0;
  max-width: 100%;
  border-top: 2px solid var(--ds-text-primary);
  padding: 26px 0 18px;
  margin-bottom: 34px;
  scroll-margin-top: 76px;
}
.sec-head {
  display: flex;
  align-items: baseline;
  flex-wrap: wrap;
  gap: 12px;
  padding-bottom: 12px;
  margin-bottom: 18px;
  border-bottom: 1px solid var(--ds-border);
}
.sec-num {
  font-family: var(--ds-font-heading);
  font-style: italic;
  font-size: 1.5rem;
  font-weight: 600;
  color: var(--ds-accent-alt);
  line-height: 1;
  font-variant-numeric: oldstyle-nums;
}
.sec-title {
  margin: 0;
  font-family: var(--ds-font-heading);
  font-size: 1.48rem;
  font-weight: 600;
  color: var(--ds-text-primary);
  letter-spacing: -0.01em;
}
.sec-sub {
  margin-left: auto;
  font-family: var(--ds-font-serif);
  font-style: italic;
  font-size: 0.84rem;
  color: var(--ds-text-muted);
}

.ds-editorial-divider {
  text-align: center;
  letter-spacing: 0.5em;
  color: var(--ds-accent-alt);
  font-family: var(--ds-font-serif);
  font-size: 0.9rem;
  margin: 26px 0 6px;
  opacity: 0.72;
}
.ds-editorial-quote {
  margin: 12px 0;
  padding: 12px 18px;
  background: var(--ds-surface-alt);
  border-left: 3px solid var(--ds-accent-alt);
  font-family: var(--ds-font-kai);
  font-size: 0.98rem;
  line-height: 1.8;
  color: var(--ds-text-primary);
}
.ds-editorial-note {
  margin-top: 20px;
  padding: 18px 20px;
  background: var(--ds-bg-secondary);
  border-top: 1.5px solid var(--ds-text-primary);
  border-bottom: 1px solid var(--ds-border-strong);
}
.ds-dropcap::first-letter {
  float: left;
  font-family: var(--ds-font-heading);
  font-size: 3.1em;
  line-height: 0.84;
  padding-right: 9px;
  padding-top: 4px;
  color: var(--ds-accent-alt);
  font-weight: 700;
}

/* 01 Guide (Column prose directly on paper) */
.guide-sub {
  margin: 22px 0 8px;
  font-family: var(--ds-font-heading);
  font-size: 1.05rem;
  font-weight: 700;
  color: var(--ds-text-primary);
  display: flex;
  align-items: center;
  gap: 8px;
}
.guide-sub::before {
  content: "";
  width: 14px;
  height: 2px;
  background: var(--ds-accent-alt);
  display: inline-block;
}
.guide-sub:first-of-type { margin-top: 4px; }
.guide-prose p {
  margin: 0 0 12px;
  font-size: 1.01rem;
  line-height: 1.86;
  color: var(--ds-text-secondary);
}
.guide-prose b { color: var(--ds-text-primary); font-weight: 700; }
.pre-q h3 { margin: 0 0 8px; font-family: var(--ds-font-heading); font-size: 0.98rem; color: var(--ds-accent-alt); }
.pre-q ol { margin: 0; padding-left: 22px; font-size: 0.95rem; color: var(--ds-text-secondary); }
.pre-q li + li { margin-top: 6px; }

/* 02 Reading & Marginalia */
.speech-bar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px 16px;
  padding: 10px 0 12px;
  margin-bottom: 18px;
  border-bottom: 1px dashed var(--ds-border-strong);
  font-size: 0.86rem;
  color: var(--ds-text-secondary);
}
.speech-bar select, .speech-bar input[type="range"] { accent-color: var(--ds-accent-alt); }
.speech-bar select {
  padding: 3px 8px;
  border-radius: 2px;
  border: 1px solid var(--ds-border-strong);
  background: var(--ds-surface);
  color: var(--ds-text-primary);
}
.hintx { margin-left: auto; font-style: italic; font-family: var(--ds-font-serif); font-size: 0.82rem; color: var(--ds-text-muted); }
.bar-toggles { display: flex; flex-wrap: wrap; gap: 8px; }
.bar-btn {
  display: inline-flex;
  align-items: center;
  min-height: 32px;
  padding: 0 10px;
  border: 1px solid var(--ds-border-strong);
  border-radius: 2px;
  background: transparent;
  color: var(--ds-text-secondary);
  font-size: 0.8rem;
  font-family: var(--ds-font-sans);
  cursor: pointer;
}
.bar-btn:hover { border-color: var(--ds-text-primary); color: var(--ds-text-primary); }
.bar-btn.active {
  background: var(--ds-text-primary);
  border-color: var(--ds-text-primary);
  color: var(--ds-bg);
}
#reading.hide-notes .notes { display: none; }

.para {
  min-width: 0;
  max-width: 100%;
  padding: 18px 0 20px;
  border-bottom: 1px solid var(--ds-border);
  transition: background-color 220ms ease;
}
.para:last-of-type { border-bottom: none; }
.para.speaking {
  background: var(--dep-hl-bg);
  padding-left: 14px;
  padding-right: 12px;
  border-left: 3px solid var(--ds-accent-alt);
}
.para-head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px 10px;
  margin-bottom: 10px;
}
.para-no {
  font-family: var(--ds-font-mono);
  font-size: 0.75rem;
  letter-spacing: 0.08em;
  color: var(--ds-accent-alt);
  font-weight: 700;
}
.spk, .zh-btn {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  min-height: 30px;
  padding: 0 10px;
  border: 1px solid var(--ds-border-strong);
  border-radius: 2px;
  background: transparent;
  color: var(--ds-text-secondary);
  font-size: 0.8rem;
  font-family: var(--ds-font-sans);
  cursor: pointer;
}
.spk:hover, .zh-btn:hover { border-color: var(--ds-text-primary); color: var(--ds-text-primary); }
.spk.active, .zh-btn.active {
  background: var(--ds-text-primary);
  border-color: var(--ds-text-primary);
  color: var(--ds-bg);
}
.para p.en {
  margin: 0;
  font-family: var(--ds-font-serif);
  font-size: 1.12rem;
  line-height: 1.88;
  color: var(--ds-text-primary);
}
.notes {
  margin-top: 16px;
  padding: 4px 14px;
  background: var(--ds-bg-secondary);
  border-top: 1.5px solid var(--ds-border-strong);
  border-bottom: 1px solid var(--ds-border);
  display: flex;
  flex-direction: column;
  gap: 0;
}
.notes::before {
  content: "语块精讲 · 中英分行";
  display: block;
  font-size: 0.72rem;
  letter-spacing: 0.08em;
  color: var(--ds-text-muted);
  padding: 7px 0 6px;
  border-bottom: 1px solid var(--ds-border);
}
.notes .note {
  display: block;
  padding: 11px 0;
  border-bottom: 1px dashed var(--ds-border);
  font-size: 0.9rem;
  line-height: 1.62;
  color: var(--ds-text-secondary);
}
.notes .note:last-child { border-bottom: none; }
.notes .note b {
  display: block;
  font-family: var(--ds-font-serif);
  font-size: 0.95rem;
  line-height: 1.48;
  color: var(--dep-chunk, var(--ds-accent));
  font-weight: 700;
  margin: 0 0 5px;
}
.notes .note-zh {
  display: block;
  font-size: 0.92rem;
  font-weight: 600;
  color: var(--ds-text-primary);
  line-height: 1.55;
  margin-bottom: 4px;
}
.notes .note-tip {
  display: block;
  font-size: 0.84rem;
  color: var(--ds-text-muted);
  line-height: 1.68;
}
.notes .note-tip strong {
  color: var(--ds-text-secondary);
  font-weight: 600;
}

/* 03 Vocab Classic Three-Line Academic Table */
.table-wrap { width: 100%; overflow-x: auto; }
table.vocab {
  width: 100%;
  border-collapse: collapse;
  min-width: 640px;
  font-size: 0.92rem;
  border-top: 2px solid var(--ds-text-primary);
  border-bottom: 2px solid var(--ds-text-primary);
}
.vocab th {
  text-align: left;
  padding: 10px 10px;
  border-bottom: 1px solid var(--ds-text-primary);
  font-family: var(--ds-font-serif);
  font-size: 0.86rem;
  color: var(--ds-text-primary);
  font-weight: 700;
  white-space: nowrap;
}
.vocab td {
  padding: 10px 10px;
  border-bottom: 1px solid var(--ds-border);
  vertical-align: top;
  line-height: 1.55;
}
.vocab tr:last-child td { border-bottom: none; }
.vw { font-family: var(--ds-font-serif); font-weight: 700; color: var(--ds-text-primary); white-space: nowrap; }
.ph { font-family: var(--ds-font-mono); font-size: 0.78rem; color: var(--ds-text-muted); white-space: nowrap; }
.pos { font-family: var(--ds-font-serif); font-style: italic; font-size: 0.86rem; color: var(--ds-accent-alt); white-space: nowrap; }
.ex { font-family: var(--ds-font-serif); font-style: italic; font-size: 0.88rem; color: var(--ds-text-secondary); }

/* 04 FSW (Paper Editorial Word Families + Responsive Tree) */
.fsw-intro { margin: 0 0 22px; font-size: 0.94rem; color: var(--ds-text-secondary); }
.fw {
  min-width: 0;
  max-width: 100%;
  padding: 22px 0 26px;
  border-top: 1.5px solid var(--ds-border-strong);
}
.fw:first-of-type { border-top: none; padding-top: 4px; }
.fw-head {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: 8px 12px;
  margin-bottom: 14px;
}
.fw-idx {
  font-family: var(--ds-font-heading);
  font-style: italic;
  font-weight: 700;
  font-size: 1.3rem;
  color: var(--ds-accent-alt);
}
.fw-word { font-family: var(--ds-font-heading); font-size: 1.52rem; font-weight: 700; color: var(--ds-text-primary); }
.fw-phon { font-family: var(--ds-font-mono); font-size: 0.82rem; color: var(--ds-text-muted); }
.fw-pos { font-family: var(--ds-font-serif); font-style: italic; font-size: 0.92rem; color: var(--ds-accent); font-weight: 700; }
.fw-brief { font-size: 0.96rem; color: var(--ds-text-secondary); }

.fw-step {
  margin-top: 16px;
  padding-top: 14px;
  border-top: 1px dashed var(--ds-border);
}
.fw-step-title {
  margin: 0 0 10px;
  font-family: var(--ds-font-serif);
  font-size: 0.92rem;
  font-weight: 700;
  color: var(--ds-text-primary);
  display: flex;
  align-items: center;
  gap: 8px;
}
.fw-step-tag {
  font-family: var(--ds-font-mono);
  font-size: 0.72rem;
  padding: 1px 7px;
  border: 1px solid var(--ds-accent-alt);
  color: var(--ds-accent-alt);
  border-radius: 2px;
}
.morph-line { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; margin-bottom: 8px; font-size: 0.92rem; }
.morph-summary { margin: 0 0 12px; font-size: 0.9rem; color: var(--ds-text-secondary); }
.k-pre, .k-rt, .k-suf {
  display: inline-flex;
  align-items: baseline;
  gap: 4px;
  padding: 2px 8px;
  border-radius: 2px;
  font-weight: 700;
  border: 1px solid transparent;
}
.k-pre { color: var(--dep-pre); background: var(--dep-pre-bg); border-color: var(--dep-pre-bd); }
.k-rt  { color: var(--dep-rt);  background: var(--dep-rt-bg);  border-color: var(--dep-rt-bd); }
.k-suf { color: var(--dep-suf); background: var(--dep-suf-bg); border-color: var(--dep-suf-bd); }
.morph-line small { font-weight: 400; opacity: 0.9; font-size: 0.8rem; }
.morph-plus { color: var(--ds-text-muted); font-weight: 700; }

.wt {
  min-width: 0;
  max-width: 100%;
  margin-top: 10px;
  padding: 14px 12px 12px;
  background: var(--ds-bg-secondary);
  border-top: 1px solid var(--ds-border-strong);
  border-bottom: 1px solid var(--ds-border-strong);
}
.wt-root {
  max-width: 390px;
  margin: 0 auto;
  text-align: center;
  padding: 8px 14px;
  border-top: 2px solid var(--ds-text-primary);
  border-bottom: 1px solid var(--ds-border-strong);
  background: var(--ds-surface);
  color: var(--ds-text-primary);
  font-size: 0.9rem;
}
.wt-root strong { font-family: var(--ds-font-heading); font-size: 1.02rem; color: var(--ds-accent-alt); margin-right: 6px; }
.wt-conn { width: 100%; height: 28px; display: block; }
.wt-cols { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 12px; }
.wt-b {
  display: flex;
  flex-direction: column;
  gap: 8px;
  border-top: 2px solid var(--ds-accent);
  padding-top: 8px;
  min-width: 0;
}
.wt-b:nth-child(2) { border-top-color: var(--ds-accent-alt); }
.wt-b:nth-child(3) { border-top-color: var(--dep-suf); }
.wt-b-label { font-size: 0.78rem; font-weight: 700; color: var(--ds-text-primary); text-align: center; letter-spacing: 0.02em; }
.wt-card {
  background: var(--ds-surface);
  border: 1px solid var(--ds-border);
  border-radius: 2px;
  padding: 8px 10px;
  font-size: 0.84rem;
  line-height: 1.48;
  overflow-wrap: anywhere;
}
.wt-card.hi {
  background: var(--dep-core-bg);
  border: 1.5px solid var(--dep-core-bd);
}
.wt-card-top { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 4px; }
.wt-card-word { font-family: var(--ds-font-serif); font-weight: 700; color: var(--ds-text-primary); font-size: 0.94rem; }
.wt-badge { font-size: 0.68rem; font-weight: 700; padding: 1px 6px; border-radius: 2px; background: var(--dep-core-badge); color: #FAF8F5; white-space: nowrap; }
.wt-card-meta { font-size: 0.78rem; color: var(--ds-text-muted); }
.wt-card-bd { font-size: 0.76rem; color: var(--ds-accent); margin-top: 2px; }

.ety-anchors { display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 8px; align-items: center; font-size: 0.88rem; }
.anchor-pill { font-family: var(--ds-font-serif); font-style: italic; font-weight: 700; color: var(--ds-accent); border-bottom: 1px solid var(--ds-border-strong); padding: 0 4px; }
.ety-story { margin: 0 0 8px; font-size: 0.95rem; color: var(--ds-text-secondary); line-height: 1.8; }

.en-def { margin: 0 0 12px; font-family: var(--ds-font-serif); font-style: italic; font-size: 0.96rem; color: var(--ds-text-primary); border-left: 2px solid var(--ds-accent); padding: 2px 0 2px 12px; }
.sense-list { display: flex; flex-direction: column; gap: 10px; }
.sense-item { padding: 8px 0; border-bottom: 1px solid var(--ds-border); }
.sense-item:last-child { border-bottom: none; }
.sense-head { font-size: 0.92rem; margin-bottom: 4px; color: var(--ds-text-primary); }
.sense-ctx { font-family: var(--ds-font-serif); font-style: italic; font-size: 0.82rem; font-weight: 700; color: var(--ds-accent-alt); margin-right: 8px; }
.sense-ex { margin: 4px 0 0; font-size: 0.89rem; line-height: 1.62; }
.sense-ex .en { display: block; margin-bottom: 2px; font-family: var(--ds-font-serif); color: var(--ds-text-primary); }
.sense-ex .zh { display: block; color: var(--ds-text-muted); font-size: 0.86rem; }

.disc-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 16px; }
.disc-box { border-top: 1.5px solid var(--ds-border-strong); padding-top: 8px; font-size: 0.87rem; }
.disc-box h4 { margin: 0 0 6px; font-family: var(--ds-font-serif); font-size: 0.88rem; color: var(--ds-text-primary); }
.disc-box ul { margin: 0; padding-left: 16px; color: var(--ds-text-secondary); }
.disc-box li + li { margin-top: 5px; }
.disc-box strong { font-family: var(--ds-font-serif); color: var(--ds-text-primary); }

.fw-step.fw-quiz {
  margin-top: 22px;
  padding: 18px 20px;
  background: var(--ds-bg-secondary);
  border-top: 2px solid var(--ds-text-primary);
  border-bottom: 1px solid var(--ds-border-strong);
}
.fw-quiz ol { margin: 0 0 12px; padding-left: 20px; font-size: 0.94rem; }
.fw-quiz li + li { margin-top: 8px; }
.fw-quiz .q-en { display: block; font-family: var(--ds-font-serif); color: var(--ds-text-primary); }
.fw-quiz .q-hint { display: block; font-size: 0.83rem; color: var(--ds-text-muted); margin: 3px 0 0; }
details.ans-box { margin-top: 10px; border-top: 1px dashed var(--ds-border-strong); padding-top: 10px; }
details.ans-box summary { cursor: pointer; font-weight: 700; color: var(--ds-accent-alt); font-size: 0.9rem; }
details.ans-box ol { margin: 10px 0 0; padding-left: 20px; font-size: 0.89rem; color: var(--ds-text-secondary); }

/* 05 Hard sentences */
.hard { padding: 18px 0 22px; border-bottom: 1px solid var(--ds-border); }
.hard:last-of-type { border-bottom: none; }
.hard .orig { font-family: var(--ds-font-serif); font-size: 1.09rem; line-height: 1.78; color: var(--ds-text-primary); margin: 0 0 10px; }
.hard .hl { background: var(--dep-hl-bg); padding: 1px 4px; border-radius: 2px; }
.hard .backbone { font-size: 0.92rem; margin: 6px 0 10px; color: var(--ds-text-secondary); }
.ls-label { font-weight: 700; color: var(--ds-accent-alt); margin-right: 4px; }
.hard .ls-notes { margin: 6px 0 12px; padding-left: 20px; font-size: 0.93rem; line-height: 1.8; color: var(--ds-text-secondary); }
.hard .ls-notes li + li { margin-top: 6px; }
.hard .tr { margin: 0; }

/* 06 Gist */
.sum-list { list-style: none; padding: 0; margin: 0; counter-reset: sum; }
.sum-list li {
  counter-increment: sum;
  display: flex;
  gap: 14px;
  align-items: flex-start;
  padding: 12px 0;
  border-bottom: 1px solid var(--ds-border);
  font-size: 0.97rem;
  line-height: 1.78;
  color: var(--ds-text-secondary);
}
.sum-list li:last-child { border-bottom: none; }
.sum-list li b { color: var(--ds-text-primary); }
.sum-list li::before {
  content: "0" counter(sum);
  flex-shrink: 0;
  font-family: var(--ds-font-mono);
  font-size: 0.84rem;
  font-weight: 700;
  color: var(--ds-accent-alt);
  margin-top: 3px;
}

/* 07 Practice (Workbook style) */
.sub-h { font-family: var(--ds-font-heading); font-size: 1.06rem; color: var(--ds-text-primary); margin: 22px 0 10px; }
.sub-h:first-of-type { margin-top: 4px; }
.blank-item { padding: 12px 0; border-bottom: 1px solid var(--ds-border); }
.blank-sent { font-family: var(--ds-font-serif); font-size: 1.02rem; margin: 0 0 6px; line-height: 1.75; }
.blank-input {
  width: min(195px, 100%);
  padding: 2px 6px;
  border: none;
  border-bottom: 1.5px solid var(--ds-text-primary);
  background: transparent;
  font-family: var(--ds-font-serif);
  font-size: 1rem;
  color: var(--ds-accent);
  font-weight: 700;
}
.blank-hint { font-size: 0.83rem; color: var(--ds-text-muted); }
.blank-fb { margin-top: 7px; font-size: 0.88rem; padding: 6px 12px; display: none; border-left: 3px solid transparent; }
.blank-fb.show { display: block; }
.blank-fb.ok { background: var(--ds-positive-soft); color: var(--ds-positive); border-left-color: var(--ds-positive); }
.blank-fb.warn { background: var(--ds-warning-soft); color: var(--ds-warning); border-left-color: var(--ds-warning); }
.blank-fb.bad { background: var(--ds-danger-soft); color: var(--ds-danger); border-left-color: var(--ds-danger); }
.practice-actions { display: flex; flex-wrap: wrap; gap: 8px; margin: 16px 0 22px; }

.qa-card { padding: 14px 0; border-bottom: 1px solid var(--ds-border); }
.qa-q { margin: 0 0 8px; font-weight: 700; color: var(--ds-text-primary); font-size: 0.96rem; }
.qa-a { display: none; margin-top: 10px; }
.qa-a.open { display: block; }

.writing-box {
  padding: 18px 20px;
  background: var(--ds-bg-secondary);
  border-top: 2px solid var(--ds-text-primary);
  border-bottom: 1px solid var(--ds-border-strong);
}
.pattern-pill { font-family: var(--ds-font-serif); font-style: italic; font-weight: 700; font-size: 1.02rem; color: var(--ds-accent); margin-bottom: 6px; }
.writing-ta {
  width: 100%;
  min-height: 98px;
  padding: 10px 12px;
  border: 1px solid var(--ds-border-strong);
  border-radius: 2px;
  background: var(--ds-surface);
  color: var(--ds-text-primary);
  font-family: var(--ds-font-serif);
  font-size: 0.98rem;
  resize: vertical;
  margin: 10px 0 12px;
}
.writing-sample { display: none; margin-top: 12px; }
.writing-sample.open { display: block; }
.craft-note { margin: 8px 0 0; font-size: 0.89rem; color: var(--ds-text-secondary); line-height: 1.72; }

/* 08 Further */
.ext-links { display: flex; flex-wrap: wrap; gap: 10px; margin-bottom: 16px; }
.ext-block { margin: 14px 0; padding: 12px 16px; border-left: 3px solid var(--ds-accent); background: var(--ds-bg-secondary); font-size: 0.92rem; line-height: 1.75; color: var(--ds-text-secondary); }
.ext-block strong { color: var(--ds-text-primary); }
.culture-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 16px; margin: 16px 0; }
.culture-item { border-top: 1.5px solid var(--ds-border-strong); padding-top: 10px; }
.culture-item h4 { margin: 0 0 6px; font-family: var(--ds-font-heading); font-size: 0.98rem; color: var(--ds-text-primary); }
.culture-item p { margin: 0; font-size: 0.89rem; line-height: 1.75; color: var(--ds-text-secondary); }
.tip-list { margin: 10px 0 16px; padding-left: 20px; font-size: 0.93rem; color: var(--ds-text-secondary); line-height: 1.75; }
.tip-list li + li { margin-top: 6px; }
.tag-row { display: flex; flex-wrap: wrap; gap: 8px; }
.tag { font-family: var(--ds-font-serif); font-style: italic; font-size: 0.82rem; padding: 2px 9px; border: 1px solid var(--ds-border-strong); border-radius: 2px; color: var(--ds-text-secondary); }

/* Footer Pager */
.pager {
  max-width: 1120px;
  margin: 0 auto 32px;
  padding: 20px 20px 0;
  border-top: 2px solid var(--ds-text-primary);
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 16px;
}
.pg {
  display: block;
  padding: 12px 0;
  color: var(--ds-text-primary);
  font-family: var(--ds-font-serif);
  font-weight: 700;
  font-size: 0.95rem;
}
.pg:hover { color: var(--ds-accent-alt); text-decoration: none; }
.pg.disabled { color: var(--ds-text-muted); font-weight: 400; font-style: italic; cursor: default; }
.pg.next { text-align: right; }

.to-top {
  position: fixed;
  right: 18px;
  bottom: max(20px, calc(12px + env(safe-area-inset-bottom)));
  width: 44px;
  height: 44px;
  border-radius: 2px;
  border: 1px solid var(--ds-text-primary);
  background: var(--ds-bg);
  color: var(--ds-text-primary);
  font-size: 1.1rem;
  cursor: pointer;
  opacity: 0;
  pointer-events: none;
  transition: opacity 200ms ease, background 180ms ease;
}
.to-top.show { opacity: 1; pointer-events: auto; }
.to-top:hover { background: var(--ds-text-primary); color: var(--ds-bg); }
.site-foot { text-align: center; color: var(--ds-text-muted); font-size: 0.82rem; font-family: var(--ds-font-serif); font-style: italic; padding: 8px 20px max(40px, calc(24px + env(safe-area-inset-bottom))); }

/* Responsive collapse */
@media (max-width: 1024px) {
  .topbar-inner { padding: 8px 20px; }
  .editorial-shell { grid-template-columns: minmax(0, 1fr); gap: 20px; padding-top: 8px; }
  .toc-aside {
    position: sticky;
    top: 59px;
    z-index: 150;
    width: 100%;
    min-width: 0;
    max-width: 100%;
    overflow: hidden;
    background: var(--ds-bg);
    border-bottom: 1px solid var(--ds-border-strong);
    margin: 0;
    padding: 4px 0;
  }
  .toc-label { display: none; }
  .jump {
    flex-direction: row;
    overflow-x: auto;
    -webkit-overflow-scrolling: touch;
    scrollbar-width: none;
    gap: 14px;
    padding-bottom: 0;
    padding-right: 28px;
    -webkit-mask-image: linear-gradient(to right, #000 86%, transparent 100%);
    mask-image: linear-gradient(to right, #000 86%, transparent 100%);
  }
  .jump::-webkit-scrollbar { display: none; }
  .jump a {
    display: inline-flex;
    align-items: center;
    min-height: 40px;
    border-left: none;
    border-bottom: 2px solid transparent;
    padding: 0 2px;
    white-space: nowrap;
    font-size: 0.84rem;
  }
  .jump a.is-active { border-left-color: transparent; border-bottom-color: var(--ds-accent-alt); }
  section.block { scroll-margin-top: 118px; }
}
@media (max-width: 820px) {
  .hero-frame { grid-template-columns: minmax(0, 1fr); gap: 20px; }
  .disc-grid { grid-template-columns: minmax(0, 1fr); }
  .culture-grid { grid-template-columns: minmax(0, 1fr); }
}
@media (max-width: 760px) {
  .wt-cols { grid-template-columns: minmax(0, 1fr); }
  .wt-conn { display: none; }
  .pager { grid-template-columns: minmax(0, 1fr); }
  .pg.next { text-align: left; }
  .hintx { margin-left: 0; width: 100%; }
  .sec-sub { margin-left: 0; width: 100%; }
  .spk, .zh-btn, .bar-btn { min-height: 40px; padding: 0 13px; font-size: 0.84rem; }
  .btn, .btn-orig { min-height: 44px; }
  .blank-input, .writing-ta, .speech-bar select { font-size: 16px; }
  .blank-input { min-height: 40px; }
  .speech-bar select { min-height: 40px; padding: 4px 10px; }
  details.ans-box summary { min-height: 40px; display: flex; align-items: center; }
}
@media (max-width: 640px) {
  body { font-size: 15.5px; line-height: 1.74; }
  .topbar { position: static; }
  .read-progress { position: fixed; top: 0; left: 0; right: 0; z-index: 210; }
  .toc-aside { top: 2px; padding: 2px 0; }
  section.block { scroll-margin-top: 56px; }
  .topbar-inner { padding: 8px 16px; gap: 8px; }
  .brand-group { gap: 10px; min-width: 0; }
  .home-link { padding-left: 10px; font-size: 0.82rem; }
  .mode-btn { padding: 0 10px; font-size: 0.8rem; }
  .hero { padding: 20px 16px 20px; }
  .hero-frame { padding: 20px 0 22px; }
  .hero h1 { font-size: 1.08rem; line-height: 1.42; }
  .hero h1 .zh { font-size: clamp(1.52rem, 6.2vw, 2.05rem); line-height: 1.28; }
  .sec-title { font-size: 1.28rem; }
  .editorial-shell { padding: 8px 16px 52px; }
  .guide-prose p { font-size: 0.96rem; line-height: 1.8; }
  .ds-dropcap::first-letter { font-size: 2.45em; padding-right: 7px; }
  .para { padding: 14px 0 18px; }
  .para p.en { font-size: 1.03rem; line-height: 1.72; letter-spacing: 0.005em; overflow-wrap: break-word; }
  .notes { padding: 2px 12px; margin-top: 14px; }
  .notes .note { padding: 10px 0; }
  .notes .note b { font-size: 0.93rem; line-height: 1.46; }
  .notes .note-zh { font-size: 0.9rem; }
  .notes .note-tip { font-size: 0.83rem; line-height: 1.65; }
  .hard .orig { font-size: 1.02rem; line-height: 1.7; }
  .ds-editorial-quote { padding: 10px 14px; font-size: 0.93rem; line-height: 1.72; }
  .fw-brief { width: 100%; margin-top: 2px; }
  .pager { padding: 20px 16px 0; }
  .site-foot { padding: 8px 16px max(40px, calc(24px + env(safe-area-inset-bottom))); }
  .table-wrap { overflow-x: visible; }
  table.vocab { min-width: 0; display: block; }
  .vocab thead { display: none; }
  .vocab tbody { display: block; }
  .vocab tr {
    display: flex;
    flex-wrap: wrap;
    align-items: baseline;
    gap: 4px 10px;
    padding: 12px 0;
    border-bottom: 1px solid var(--ds-border);
  }
  .vocab tr:last-child { border-bottom: none; }
  .vocab td { display: block; padding: 0; border: none; white-space: normal; }
  .vocab td:nth-child(4), .vocab td.ex { width: 100%; margin-top: 3px; }
  .vocab td:nth-child(4) { color: var(--ds-text-primary); }
  .vocab td.ex { margin-top: 5px; padding-left: 10px; border-left: 2px solid var(--ds-border-strong); }
  .to-top {
    right: 10px;
    width: 40px;
    height: 40px;
    border-radius: 50%;
    font-size: 1rem;
    border-color: var(--ds-border-strong);
    background: color-mix(in srgb, var(--ds-bg) 80%, transparent);
    backdrop-filter: blur(4px);
    -webkit-backdrop-filter: blur(4px);
    box-shadow: 0 2px 10px rgba(0, 0, 0, 0.18);
  }
  .to-top.show { opacity: 0.84; }
}
""".strip()


ISSUE_JS_TEMPLATE = r"""
(() => {
  const BLANKS = __BLANKS_JSON__;
  const DRAFT_KEY = "dep_writing_" + __ISSUE_KEY__;

  // Light / Dark theme mode (synced with homepage)
  const root = document.documentElement;
  const modeBtn = document.getElementById("themeToggle");
  function applyMode(m) {
    root.setAttribute("data-mode", m);
    if (modeBtn) modeBtn.textContent = m === "dark" ? "☀ 日间纸色" : "☾ 夜间护眼";
  }
  try {
    const savedMode = localStorage.getItem("dep_mode");
    const sysDark = window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches;
    applyMode(savedMode || (sysDark ? "dark" : "light"));
  } catch (_) { applyMode("light"); }
  if (modeBtn) {
    modeBtn.addEventListener("click", () => {
      const next = root.getAttribute("data-mode") === "dark" ? "light" : "dark";
      applyMode(next);
      try { localStorage.setItem("dep_mode", next); } catch (_) {}
    });
  }

  // Reading progress hairline + Back to top + TOC scrollspy
  const progFill = document.getElementById("readProgFill");
  const toTop = document.getElementById("toTopBtn");
  const jumpLinks = Array.from(document.querySelectorAll(".jump a"));
  const sections = jumpLinks.map(a => document.querySelector(a.getAttribute("href"))).filter(Boolean);

  function onScroll() {
    const doc = document.documentElement;
    const max = Math.max(1, doc.scrollHeight - window.innerHeight);
    if (progFill) progFill.style.width = Math.min(100, Math.max(0, (window.scrollY / max) * 100)).toFixed(2) + "%";
    if (toTop) toTop.classList.toggle("show", window.scrollY > 420);
    let activeId = sections.length ? sections[0].id : "";
    for (const sec of sections) {
      if (sec.getBoundingClientRect().top <= 140) activeId = sec.id;
    }
    jumpLinks.forEach(a => a.classList.toggle("is-active", a.getAttribute("href") === "#" + activeId));
  }
  window.addEventListener("scroll", onScroll, { passive: true });
  onScroll();
  if (toTop) toTop.addEventListener("click", () => window.scrollTo({ top: 0, behavior: "smooth" }));

  // Per-paragraph Chinese translation toggle
  document.querySelectorAll(".zh-btn").forEach(btn => {
    btn.addEventListener("click", () => {
      const target = document.getElementById(btn.getAttribute("aria-controls"));
      if (!target) return;
      const isHidden = target.hasAttribute("hidden");
      if (isHidden) {
        target.removeAttribute("hidden");
        btn.setAttribute("aria-expanded", "true");
        btn.classList.add("active");
        btn.textContent = "收起译文";
      } else {
        target.setAttribute("hidden", "");
        btn.setAttribute("aria-expanded", "false");
        btn.classList.remove("active");
        btn.textContent = "中文翻译";
      }
    });
  });

  // Toggle all Chinese translations & notes visibility (bilingual separation mode)
  const toggleAllZhBtn = document.getElementById("toggleAllZhBtn");
  const toggleNotesBtn = document.getElementById("toggleNotesBtn");
  const readingSec = document.getElementById("reading");
  if (toggleAllZhBtn) {
    let allOpen = false;
    toggleAllZhBtn.addEventListener("click", () => {
      allOpen = !allOpen;
      document.querySelectorAll(".zh-btn").forEach(btn => {
        const target = document.getElementById(btn.getAttribute("aria-controls"));
        if (!target) return;
        if (allOpen) {
          target.removeAttribute("hidden");
          btn.setAttribute("aria-expanded", "true");
          btn.classList.add("active");
          btn.textContent = "收起译文";
        } else {
          target.setAttribute("hidden", "");
          btn.setAttribute("aria-expanded", "false");
          btn.classList.remove("active");
          btn.textContent = "中文翻译";
        }
      });
      toggleAllZhBtn.classList.toggle("active", allOpen);
      toggleAllZhBtn.setAttribute("aria-pressed", allOpen ? "true" : "false");
      toggleAllZhBtn.textContent = allOpen ? "收起全部译文" : "展开全部译文";
    });
  }
  if (toggleNotesBtn && readingSec) {
    toggleNotesBtn.addEventListener("click", () => {
      const hidden = readingSec.classList.toggle("hide-notes");
      toggleNotesBtn.classList.toggle("active", hidden);
      toggleNotesBtn.setAttribute("aria-pressed", hidden ? "true" : "false");
      toggleNotesBtn.textContent = hidden ? "显示语块批注" : "隐去语块批注";
    });
  }

  // Web Speech TTS
  const synth = window.speechSynthesis || null;
  const accentSel = document.getElementById("accent");
  const rateInput = document.getElementById("rate");
  const rateVal = document.getElementById("rateVal");
  const ttsHint = document.getElementById("ttsHint");
  let activeBtn = null;
  let activeCard = null;

  function clearSpeaking() {
    if (activeBtn) { activeBtn.classList.remove("active"); activeBtn.textContent = "🔊 朗读"; activeBtn = null; }
    if (activeCard) { activeCard.classList.remove("speaking"); activeCard = null; }
  }
  function pickVoice(langPref) {
    if (!synth) return null;
    const voices = synth.getVoices() || [];
    const target = langPref.toLowerCase();
    return (
      voices.find(v => v.lang && v.lang.toLowerCase() === target) ||
      voices.find(v => v.lang && v.lang.toLowerCase().startsWith(target.slice(0, 5))) ||
      voices.find(v => v.lang && v.lang.toLowerCase().startsWith("en")) || null
    );
  }
  if (rateInput && rateVal) {
    rateInput.addEventListener("input", () => { rateVal.textContent = Number(rateInput.value).toFixed(2) + "×"; });
  }
  document.querySelectorAll(".spk").forEach(btn => {
    btn.addEventListener("click", () => {
      const card = btn.closest(".para");
      const text = card ? card.querySelector("p.en").textContent : "";
      if (!synth) { if (ttsHint) ttsHint.textContent = "当前浏览器不支持系统朗读"; return; }
      const wasActive = activeBtn === btn;
      synth.cancel(); clearSpeaking();
      if (wasActive) { if (ttsHint) ttsHint.textContent = "已停止朗读"; return; }
      const utter = new SpeechSynthesisUtterance(text);
      const langPref = accentSel ? accentSel.value : "en-GB";
      utter.lang = langPref;
      const v = pickVoice(langPref);
      if (v) utter.voice = v;
      utter.rate = rateInput ? parseFloat(rateInput.value) : 0.9;
      utter.onend = () => { clearSpeaking(); if (ttsHint) ttsHint.textContent = "朗读完成"; };
      utter.onerror = () => { clearSpeaking(); if (ttsHint) ttsHint.textContent = "朗读中断"; };
      activeBtn = btn; activeCard = card;
      btn.classList.add("active"); btn.textContent = "⏹ 停止";
      if (card) card.classList.add("speaking");
      if (ttsHint) ttsHint.textContent = "正在朗读（" + (langPref === "en-GB" ? "英音" : "美音") + "）…";
      synth.speak(utter);
    });
  });

  // Practice blanks (3-state feedback)
  const checkBtn = document.getElementById("checkBlanksBtn");
  const showBtn = document.getElementById("showBlanksBtn");
  const resetBtn = document.getElementById("resetBlanksBtn");
  function setFb(idx, kind, msg) {
    const fb = document.getElementById("blank-fb-" + idx);
    if (!fb) return;
    fb.className = "blank-fb show " + kind;
    fb.textContent = msg;
  }
  if (checkBtn) {
    checkBtn.addEventListener("click", () => {
      BLANKS.forEach((item, idx) => {
        const input = document.getElementById("blank-in-" + idx);
        if (!input) return;
        const val = input.value.trim().toLowerCase();
        const ans = item.answer.trim().toLowerCase();
        const alts = (item.acceptable_alts || []).map(x => x.trim().toLowerCase());
        if (!val) setFb(idx, "warn", "还未填写，提示：" + item.hint);
        else if (val === ans) setFb(idx, "ok", "✓ 正确！就是本期词「" + item.answer + "」。");
        else if (alts.includes(val)) setFb(idx, "warn", "该词也成立；但本题考查本期词「" + item.answer + "」。");
        else setFb(idx, "bad", "再试试看。提示：" + item.hint);
      });
    });
  }
  if (showBtn) {
    showBtn.addEventListener("click", () => {
      BLANKS.forEach((item, idx) => {
        const input = document.getElementById("blank-in-" + idx);
        if (input) input.value = item.answer;
        const altStr = (item.acceptable_alts && item.acceptable_alts.length)
          ? "（常见替代：" + item.acceptable_alts.join(" / ") + "）" : "";
        setFb(idx, "ok", "参考答案：" + item.answer + altStr);
      });
    });
  }
  if (resetBtn) {
    resetBtn.addEventListener("click", () => {
      BLANKS.forEach((_, idx) => {
        const input = document.getElementById("blank-in-" + idx);
        const fb = document.getElementById("blank-fb-" + idx);
        if (input) input.value = "";
        if (fb) { fb.className = "blank-fb"; fb.textContent = ""; }
      });
    });
  }

  // Q&A toggles
  document.querySelectorAll(".qa-toggle").forEach(btn => {
    btn.addEventListener("click", () => {
      const target = document.getElementById(btn.dataset.target);
      if (!target) return;
      const open = target.classList.toggle("open");
      btn.textContent = open ? "收起参考答案" : "查看参考答案";
    });
  });

  // Writing draft & sample toggle
  const writingTa = document.getElementById("writingDraft");
  if (writingTa) {
    try {
      const saved = localStorage.getItem(DRAFT_KEY);
      if (saved) writingTa.value = saved;
      writingTa.addEventListener("input", () => localStorage.setItem(DRAFT_KEY, writingTa.value));
    } catch (_) {}
  }
  const writingToggle = document.getElementById("writingToggleBtn");
  const writingSample = document.getElementById("writingSample");
  if (writingToggle && writingSample) {
    writingToggle.addEventListener("click", () => {
      const open = writingSample.classList.toggle("open");
      writingToggle.textContent = open ? "收起参考示例与拆解" : "展开参考示例与拆解";
    });
  }
})();
""".strip()


def _tree_html(tree: dict[str, Any]) -> str:
    conn_svg = (
        '<svg class="wt-conn" viewBox="0 0 600 28" preserveAspectRatio="none" aria-hidden="true">'
        '<line x1="300" y1="0" x2="300" y2="12" stroke="var(--ds-border-strong)" stroke-width="1.6"/>'
        '<line x1="100" y1="12" x2="500" y2="12" stroke="var(--ds-border-strong)" stroke-width="1.6"/>'
        '<line x1="100" y1="12" x2="100" y2="28" stroke="var(--ds-accent)" stroke-width="2"/>'
        '<line x1="300" y1="12" x2="300" y2="28" stroke="var(--ds-accent-alt)" stroke-width="2"/>'
        '<line x1="500" y1="12" x2="500" y2="28" stroke="var(--dep-suf)" stroke-width="2"/>'
        "</svg>"
    )
    branches_html: list[str] = []
    for branch in tree["branches"]:
        cards_html: list[str] = []
        for card in branch["cards"]:
            is_core = bool(card.get("is_core"))
            cls = "wt-card hi" if is_core else "wt-card"
            badge = '<span class="wt-badge">本期核心</span>' if is_core else ""
            cards_html.append(
                f'<div class="{cls}">'
                f'<div class="wt-card-top"><span class="wt-card-word">{_esc(card["word"])}</span>{badge}</div>'
                f'<div class="wt-card-meta">{_esc(card["pos"])} · {_esc(card["meaning"])}</div>'
                f'<div class="wt-card-bd">{_esc(card["breakdown"])}</div>'
                "</div>"
            )
        branches_html.append(
            f'<div class="wt-b"><div class="wt-b-label">{_esc(branch["label"])}</div>{"".join(cards_html)}</div>'
        )
    return (
        '<div class="wt">'
        f'<div class="wt-root"><strong>{_esc(tree["root"])}</strong><span>{_esc(tree["root_meaning"])}</span></div>'
        f"{conn_svg}"
        f'<div class="wt-cols">{"".join(branches_html)}</div>'
        "</div>"
    )


def _word_html(idx: int, w: dict[str, Any]) -> str:
    kind_cls = {"pre": "k-pre", "rt": "k-rt", "suf": "k-suf"}
    morph_parts = []
    for m_i, m in enumerate(w["morphemes"]):
        if m_i > 0:
            morph_parts.append('<span class="morph-plus">+</span>')
        cls = kind_cls.get(m["kind"], "k-rt")
        morph_parts.append(
            f'<span class="{cls}">{_esc(m["part"])}<small>（{_esc(m["meaning"])}）</small></span>'
        )
    msum = f'<p class="morph-summary">{_fmt_bold(w["morph_summary"])}</p>' if w.get("morph_summary") else ""

    ety = w["etymology"]
    anchors = "".join(f'<span class="anchor-pill">{_esc(a)}</span>' for a in ety["anchor_words"])
    meanings = w["meanings"]
    senses_html = []
    for s in meanings["senses"]:
        exs = "".join(
            f'<p class="sense-ex"><span class="en">{_esc(ex["en"])}</span>'
            f'<span class="zh">{_esc(ex["zh"])}</span></p>'
            for ex in s["examples"]
        )
        senses_html.append(
            '<div class="sense-item">'
            f'<div class="sense-head"><span class="sense-ctx">{_esc(s["context"])}</span>{_esc(s["meaning"])}</div>'
            f"{exs}</div>"
        )
    disc = w["discrimination"]
    syn_li = "".join(f'<li><strong>{_esc(s["word"])}</strong>：{_esc(s["diff"])}</li>' for s in disc["synonyms"])
    ant_li = "".join(f'<li><strong>{_esc(a["word"])}</strong>：{_esc(a["meaning"])}</li>' for a in disc["antonyms"])
    conf_li = "".join(f'<li><strong>{_esc(c["word"])}</strong>：{_esc(c["tip"])}</li>' for c in disc["confusables"])

    return (
        '<article class="fw">'
        '<div class="fw-head">'
        f'<span class="fw-idx">{idx}.</span>'
        f'<span class="fw-word">{_esc(w["word"])}</span>'
        f'<span class="fw-phon">{_esc(w["phonetic"])}</span>'
        f'<span class="fw-pos">{_esc(w["pos"])}</span>'
        f'<span class="fw-brief">{_esc(w["brief_meaning"])}</span>'
        "</div>"
        '<div class="fw-step">'
        '<h4 class="fw-step-title"><span class="fw-step-tag">一</span>构词与同根词树</h4>'
        f'<div class="morph-line">{"".join(morph_parts)}</div>'
        f"{msum}"
        f'{_tree_html(w["tree"])}'
        "</div>"
        '<div class="fw-step">'
        '<h4 class="fw-step-title"><span class="fw-step-tag">二</span>词源溯源</h4>'
        f'<div class="ety-anchors"><span>熟词搭桥：</span>{anchors}</div>'
        f'<p class="ety-story">{_fmt_bold(ety["origin_story"])}</p>'
        f'<div class="ds-editorial-quote"><strong>词源彩蛋：</strong>{_fmt_bold(ety["fun_fact"])}</div>'
        "</div>"
        '<div class="fw-step">'
        '<h4 class="fw-step-title"><span class="fw-step-tag">三</span>词义拓展</h4>'
        f'<p class="en-def">{_esc(meanings["en_def"])}</p>'
        f'<div class="sense-list">{"".join(senses_html)}</div>'
        "</div>"
        '<div class="fw-step">'
        '<h4 class="fw-step-title"><span class="fw-step-tag">四</span>近反与辨析</h4>'
        '<div class="disc-grid">'
        f'<div class="disc-box"><h4>同义辨析</h4><ul>{syn_li}</ul></div>'
        f'<div class="disc-box"><h4>反义对照</h4><ul>{ant_li}</ul></div>'
        f'<div class="disc-box"><h4>形近易混</h4><ul>{conf_li}</ul></div>'
        "</div></div>"
        "</article>"
    )


def _build_fsw_section(fsw: dict[str, Any]) -> str:
    words_html = "".join(_word_html(i, w) for i, w in enumerate(fsw["words"], 1))
    quiz_q = "".join(
        f'<li><span class="q-en">{_esc(q["sentence"])}</span>'
        f'<span class="q-hint">（提示：{_esc(q["hint"])}）</span></li>'
        for q in fsw["quiz"]
    )
    quiz_a = "".join(
        f'<li><strong>{_esc(q["answer"])}</strong> — {_fmt_bold(q["explanation"])}</li>'
        for q in fsw["quiz"]
    )
    return (
        '<section class="block" id="fsw">'
        '<div class="sec-head">'
        '<span class="sec-num">04</span>'
        '<h2 class="sec-title">词汇四步法</h2>'
        '<span class="sec-sub">5 个核心词根家族 · 构词 / 词源 / 词义 / 辨析</span>'
        "</div>"
        '<p class="fsw-intro">从本期词表精选 5 个构词能力最强的词根家族，按「构词树 → 词源 → 多义语境 → 辨析」四步打通记忆网。棕色前缀、赤红词根、梅紫后缀一眼拆解，金色卡片为本期核心词。</p>'
        f"{words_html}"
        '<div class="fw-step fw-quiz">'
        '<h4 class="fw-step-title"><span class="fw-step-tag">五</span>随堂自测</h4>'
        f"<ol>{quiz_q}</ol>"
        '<details class="ans-box"><summary>点击展开参考答案与解析</summary>'
        f"<ol>{quiz_a}</ol>"
        "</details></div>"
        '<div class="ds-editorial-divider">* * *</div>'
        "</section>"
    )


def render_next_nav_html(next_issue: dict[str, Any] | None) -> str:
    if next_issue and next_issue.get("filename"):
        return (
            f'<a class="pg next" href="{_esc(next_issue["filename"])}">'
            f'下一期 · 第 {next_issue["issue_num"]} 期《{_esc(next_issue["zh_title"])}》 →</a>'
        )
    return '<span class="pg next disabled">这是目前最新一期</span>'


def render_issue_html(
    issue_data: dict[str, Any],
    prev_issue: dict[str, Any] | None = None,
    next_issue: dict[str, Any] | None = None,
) -> str:
    """Render an offline single-file v3 Editorial Notebook issue HTML."""
    issue_num = issue_data["issue_num"]
    date_str = issue_data["date"]
    cat = issue_data["category"]
    stars = issue_data.get("difficulty_stars") or "★★★☆☆"
    hero_svg = generate_island_svg(f"{date_str}-{issue_num}", category=cat, compact=False, css_class="island")

    selected_words = issue_data.get("selected_words") or sum(count_words(p["en"]) for p in issue_data["paragraphs"])
    body_words = issue_data.get("body_words") or 0
    ratio_str = f" / 占原文 {selected_words / body_words:.1%}" if body_words else ""

    # 01 Guide
    guide = issue_data["guide"]
    pre_qs = "".join(f"<li>{_fmt_bold(q)}</li>" for q in guide["pre_questions"])

    # 02 Reading
    para_cards = []
    for p_i, para in enumerate(issue_data["paragraphs"], 1):
        chunks = para.get("chunks") or []
        notes_html = "".join(
            f'<span class="note"><b>{_esc(ch["phrase"])}</b>'
            f'<span class="note-zh">{_esc(ch["meaning"])}</span>'
            f'<span class="note-tip">{_fmt_strong(ch["note"])}</span></span>'
            for ch in chunks
        )
        para_cards.append(
            f'<div class="para" id="p{p_i}">'
            '<div class="para-head">'
            f'<span class="para-no">PARA {p_i:02d}</span>'
            f'<button class="spk" type="button" data-say="p{p_i}" aria-label="朗读第{p_i}段">🔊 朗读</button>'
            f'<button class="zh-btn" type="button" data-zh="p{p_i}" aria-expanded="false" aria-controls="zh-p{p_i}">中文翻译</button>'
            "</div>"
            f'<p class="en">{_esc(para["en"])}</p>'
            f'<div class="ds-editorial-quote zh-trans" id="zh-p{p_i}" hidden>{_esc(para["zh"])}</div>'
            f'<div class="notes">{notes_html}</div>'
            "</div>"
        )

    # 03 Vocab
    vocab_rows = "".join(
        "<tr>"
        f'<td class="vw">{_esc(v["word"])}</td>'
        f'<td class="ph">{_esc(v["phonetic"])}</td>'
        f'<td class="pos">{_esc(v["pos"])}</td>'
        f'<td>{_esc(v["meaning"])}</td>'
        f'<td class="ex">{_esc(v["example"])}</td>'
        "</tr>"
        for v in issue_data["vocab"]
    )

    # 04 FSW
    fsw_html = _build_fsw_section(issue_data["fsw"])

    # 05 Hard sentences
    ls_cards = []
    for s in issue_data["long_sentences"]:
        notes_li = "".join(f"<li>{_fmt_bold(n)}</li>" for n in s["structure_notes"])
        ls_cards.append(
            '<div class="hard">'
            f'<p class="orig"><span class="hl">{_esc(s["en"])}</span></p>'
            f'<p class="backbone"><span class="ls-label">主干：</span>{_esc(s["backbone"])}</p>'
            f'<ul class="ls-notes">{notes_li}</ul>'
            f'<div class="ds-editorial-quote tr"><span class="ls-label">参考译文：</span>{_esc(s["zh"])}</div>'
            "</div>"
        )

    # 06 Gist
    sum_items = "".join(f"<li><span>{_fmt_bold(pt)}</span></li>" for pt in issue_data["summary"])

    # 07 Practice
    practice = issue_data["practice"]
    blanks_html = []
    for idx, b in enumerate(practice["blanks"]):
        sent_esc = _esc(b["sentence"])
        input_tag = (
            f'<input type="text" class="blank-input" id="blank-in-{idx}" '
            'autocomplete="off" spellcheck="false" aria-label="填空作答">'
        )
        sent_rendered = (
            sent_esc.replace("______", input_tag, 1)
            if "______" in sent_esc
            else sent_esc.replace("____", input_tag, 1) if "____" in sent_esc else sent_esc + " " + input_tag
        )
        blanks_html.append(
            '<div class="blank-item">'
            f'<p class="blank-sent">{idx + 1}. {sent_rendered}</p>'
            f'<div class="blank-hint">提示：{_esc(b["hint"])}</div>'
            f'<div class="blank-fb" id="blank-fb-{idx}"></div>'
            "</div>"
        )

    qa_html = "".join(
        '<div class="qa-card">'
        f'<p class="qa-q">Q{idx + 1}：{_esc(q["question"])}</p>'
        f'<button type="button" class="btn btn-soft qa-toggle" data-target="qa-a-{idx}">查看参考答案</button>'
        f'<div class="ds-editorial-quote qa-a" id="qa-a-{idx}">{_fmt_bold(q["answer"])}</div>'
        "</div>"
        for idx, q in enumerate(practice["qa"])
    )
    writing = practice["writing"]
    craft_html = (
        f'<p class="craft-note"><strong>仿写拆解：</strong>{_fmt_bold(writing["craft_notes"])}</p>'
        if writing.get("craft_notes")
        else ""
    )

    # 08 Further
    ext = issue_data["extend"]
    primary_line = ""
    primary_btn = ""
    if issue_data.get("primary_source_url"):
        label = issue_data.get("primary_source_label") or "一手来源（论文 / 公告）"
        primary_line = f'原论文/官方稿：<b>{_esc(label)}</b><br>'
        primary_btn = (
            f'<a class="btn btn-soft" href="{_esc(issue_data["primary_source_url"])}" '
            f'target="_blank" rel="noopener">一手来源 · {_esc(label)} ↗</a>'
        )
    src_ctx_html = (
        f'<div class="ext-block"><strong>刊物 / 机构背景：</strong>{_fmt_bold(ext["source_context"])}</div>'
        if ext.get("source_context")
        else ""
    )
    pri_note_html = (
        f'<div class="ext-block"><strong>研究核验与延伸：</strong>{_fmt_bold(ext["primary_study_note"])}</div>'
        if ext.get("primary_study_note")
        else ""
    )
    culture_cards = ""
    if ext.get("cultural_notes"):
        citems = "".join(
            f'<div class="culture-item"><h4>{_esc(cn["title"])}</h4><p>{_fmt_bold(cn["body"])}</p></div>'
            for cn in ext["cultural_notes"]
        )
        culture_cards = f'<div class="culture-grid">{citems}</div>'
    tips_li = "".join(f"<li>{_fmt_bold(t)}</li>" for t in ext["shadowing_tips"])
    tags_html = "".join(f'<span class="tag"># {_esc(t)}</span>' for t in ext["culture_tags"])

    prev_nav = (
        f'<a class="pg prev" href="{_esc(prev_issue["filename"])}">'
        f'← 上一期 · 第 {prev_issue["issue_num"]} 期《{_esc(prev_issue["zh_title"])}》</a>'
        if (prev_issue and prev_issue.get("filename"))
        else '<span class="pg prev disabled">← 已是最早一期</span>'
    )
    next_nav = render_next_nav_html(next_issue)

    tokens_css = get_editorial_tokens_css()
    js_code = ISSUE_JS_TEMPLATE.replace(
        "__BLANKS_JSON__", _safe_json_for_script(practice["blanks"])
    ).replace("__ISSUE_KEY__", _safe_json_for_script(f"{date_str}-{issue_num}"))

    return f"""<!DOCTYPE html>
<html lang="zh-CN" data-theme="editorial-notebook" data-mode="light">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0, viewport-fit=cover">
  <meta name="theme-color" content="#FAF8F5">
  <title>第 {issue_num} 期 · {_esc(issue_data["zh_title"])} | 每日外刊精读</title>
  <style>
{tokens_css}
{ISSUE_LAYOUT_CSS}
  </style>
</head>
<body>
  <header class="topbar">
    <div class="topbar-inner">
      <div class="brand-group">
        <a class="brand" href="../index.html">每日外刊<span>精读</span></a>
        <a class="home-link" href="../index.html">← 返回主页</a>
      </div>
      <button type="button" class="mode-btn" id="themeToggle" aria-label="切换日间或夜间阅读模式">☾ 夜间护眼</button>
    </div>
    <div class="read-progress" aria-hidden="true"><div class="read-progress-fill" id="readProgFill"></div></div>
  </header>

  <div class="hero">
    <div class="hero-frame">
      <div>
        <div class="badges">
          <span class="badge cat">{_esc(cat)}</span>
          <span class="badge no">第 {issue_num} 期</span>
          <span class="badge type">{_esc(issue_data["source_type"])} · {_esc(issue_data["source_name"])}</span>
          <span class="badge">{_esc(date_str)}</span>
          <span class="badge">难度 {_esc(stars)}</span>
        </div>
        <h1>{_esc(issue_data["en_title"])}<span class="zh">{_esc(issue_data["zh_title"])}</span></h1>
        <div class="meta">
          来源：<b>{_esc(issue_data["source_name"])}</b> · {_esc(issue_data["source_date"])}<br>
          {primary_line}本期精读：逐字节选 {len(issue_data["paragraphs"])} 段（{selected_words} 词{ratio_str}）· 建议 15–20 分钟
        </div>
        <div class="hero-actions">
          <a class="btn-orig" href="{_esc(issue_data["source_url"])}" target="_blank" rel="noopener">阅读英文原文（{_esc(issue_data["source_name"])}） ↗</a>
          <a class="btn btn-ghost" href="#reading">跳至原文精读</a>
        </div>
      </div>
      <div class="hero-art">{hero_svg}</div>
    </div>
  </div>

  <div class="editorial-shell">
    <aside class="toc-aside" aria-label="本期目录">
      <div class="toc-label">Contents</div>
      <nav class="jump" aria-label="章节快速跳转">
        <a href="#lead">01 中文导读</a>
        <a href="#reading">02 原文精读</a>
        <a href="#vocab">03 重点词汇</a>
        <a href="#fsw">04 词汇四步法</a>
        <a href="#hard">05 长难句拆解</a>
        <a href="#gist">06 中文总结</a>
        <a href="#practice">07 学以致用</a>
        <a href="#further">08 拓展与跟读</a>
      </nav>
    </aside>

    <main class="column">
      <section class="block" id="lead">
        <div class="sec-head">
          <span class="sec-num">01</span>
          <h2 class="sec-title">中文导读</h2>
          <span class="sec-sub">Editorial Note</span>
        </div>
        <h3 class="guide-sub">背景</h3>
        <div class="guide-prose">{_rich_paras(guide["background"], dropcap_first=True)}</div>
        <h3 class="guide-sub">讲了什么</h3>
        <div class="guide-prose">{_rich_paras(guide["what_it_says"])}</div>
        <h3 class="guide-sub">为什么值得读</h3>
        <div class="guide-prose">{_rich_paras(guide["why_read"])}</div>
        <div class="ds-editorial-note pre-q">
          <h3>读前思考题</h3>
          <ol>{pre_qs}</ol>
        </div>
        <div class="ds-editorial-divider">* * *</div>
      </section>

      <section class="block" id="reading">
        <div class="sec-head">
          <span class="sec-num">02</span>
          <h2 class="sec-title">原文精读</h2>
          <span class="sec-sub">逐字节选 {len(issue_data["paragraphs"])} 段 · 纸边语块批注</span>
        </div>
        <div class="speech-bar" aria-label="语音朗读">
          <b>语音朗读</b>
          <select id="accent" aria-label="口音">
            <option value="en-GB">英音 UK</option>
            <option value="en-US">美音 US</option>
          </select>
          <label>语速
            <input type="range" id="rate" min="0.6" max="1.3" step="0.05" value="0.9" aria-label="语速">
            <span id="rateVal">0.90×</span>
          </label>
          <div class="bar-toggles">
            <button type="button" class="bar-btn" id="toggleAllZhBtn" aria-pressed="false">展开全部译文</button>
            <button type="button" class="bar-btn" id="toggleNotesBtn" aria-pressed="false">隐去语块批注</button>
          </div>
          <span class="hintx" id="ttsHint">点击朗读开始，再点一次停止</span>
        </div>
        {"".join(para_cards)}
        <div class="ds-editorial-divider">* * *</div>
      </section>

      <section class="block" id="vocab">
        <div class="sec-head">
          <span class="sec-num">03</span>
          <h2 class="sec-title">重点词汇</h2>
          <span class="sec-sub">本期共 {len(issue_data["vocab"])} 词 · 例句逐字取自原文</span>
        </div>
        <div class="table-wrap">
          <table class="vocab">
            <thead>
              <tr><th>单词</th><th>音标</th><th>词性</th><th>释义</th><th>原文例句</th></tr>
            </thead>
            <tbody>{vocab_rows}</tbody>
          </table>
        </div>
        <div class="ds-editorial-divider">* * *</div>
      </section>

      {fsw_html}

      <section class="block" id="hard">
        <div class="sec-head">
          <span class="sec-num">05</span>
          <h2 class="sec-title">长难句拆解</h2>
          <span class="sec-sub">名师精析 4 条逐字原句</span>
        </div>
        {"".join(ls_cards)}
        <div class="ds-editorial-divider">* * *</div>
      </section>

      <section class="block" id="gist">
        <div class="sec-head">
          <span class="sec-num">06</span>
          <h2 class="sec-title">中文总结</h2>
          <span class="sec-sub">Key Takeaways</span>
        </div>
        <ol class="sum-list">{sum_items}</ol>
        <div class="ds-editorial-divider">* * *</div>
      </section>

      <section class="block" id="practice">
        <div class="sec-head">
          <span class="sec-num">07</span>
          <h2 class="sec-title">学以致用</h2>
          <span class="sec-sub">填空 · 问答 · 仿写练习册</span>
        </div>
        <h3 class="sub-h">一、词汇填空（避开四步法 5 词，覆盖本期其他高频词）</h3>
        {"".join(blanks_html)}
        <div class="practice-actions">
          <button type="button" class="btn btn-primary" id="checkBlanksBtn">核对答案</button>
          <button type="button" class="btn btn-soft" id="showBlanksBtn">显示答案</button>
          <button type="button" class="btn btn-outline" id="resetBlanksBtn">清空重填</button>
        </div>
        <h3 class="sub-h">二、理解问答</h3>
        {qa_html}
        <h3 class="sub-h">三、句型仿写</h3>
        <div class="writing-box">
          <div class="pattern-pill">{_esc(writing["pattern_formula"])}</div>
          <p style="margin:4px 0 8px;font-size:0.88rem;color:var(--ds-text-muted);">{_esc(writing["pattern_note"])}</p>
          <p style="margin:0 0 4px;font-size:0.94rem;"><strong>仿写题目：</strong>{_esc(writing["prompt"])}</p>
          <textarea class="writing-ta" id="writingDraft" aria-label="写下你的仿写句子"></textarea>
          <button type="button" class="btn btn-soft" id="writingToggleBtn">展开参考示例与拆解</button>
          <div class="writing-sample" id="writingSample">
            <div class="ds-editorial-quote">
              <p style="margin:0 0 6px;font-family:var(--ds-font-serif);color:var(--ds-text-primary);">{_esc(writing["sample_en"])}</p>
              <p style="margin:0;color:var(--ds-text-muted);font-size:0.9rem;">{_esc(writing["sample_zh"])}</p>
            </div>
            {craft_html}
          </div>
        </div>
        <div class="ds-editorial-divider">* * *</div>
      </section>

      <section class="block" id="further">
        <div class="sec-head">
          <span class="sec-num">08</span>
          <h2 class="sec-title">拓展与跟读</h2>
          <span class="sec-sub">Colophon &amp; Further Reading</span>
        </div>
        <div class="ext-links">
          <a class="btn btn-primary" href="{_esc(issue_data["source_url"])}" target="_blank" rel="noopener">阅读原文 · {_esc(issue_data["source_name"])} ↗</a>
          {primary_btn}
        </div>
        {src_ctx_html}
        {pri_note_html}
        {culture_cards}
        <h3 class="sub-h">逐段跟读与语音建议</h3>
        <ul class="tip-list">{tips_li}</ul>
        <div class="tag-row">{tags_html}</div>
      </section>
    </main>
  </div>

  <nav class="pager" aria-label="期数导航">
    {prev_nav}
    <!-- NAV_NEXT:START -->{next_nav}<!-- NAV_NEXT:END -->
  </nav>

  <footer class="site-foot">
    每日外刊精读 · Editorial Notebook 离线版 ｜ 仅节选核心段落做学习精读，版权归原作者与出版方所有。
  </footer>
  <button type="button" class="to-top" id="toTopBtn" aria-label="回到顶部">↑</button>
  <script>{js_code}</script>
</body>
</html>
"""


def render_fallback_notice_html(date_str: str, reason: str, attempted_sources: list[str]) -> str:
    items = "".join(f"<li>{_esc(s)}</li>" for s in attempted_sources[:24]) or "<li>无可用抓取记录</li>"
    tokens_css = get_editorial_tokens_css()
    return f"""<!DOCTYPE html>
<html lang="zh-CN" data-theme="editorial-notebook" data-mode="light">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0, viewport-fit=cover">
  <title>{_esc(date_str)} 今日未出稿说明 | 每日外刊精读</title>
  <style>
{tokens_css}
    body {{ margin:0; background:var(--ds-bg); background-image:var(--ds-canvas-pattern); color:var(--ds-text-primary); font-family:var(--ds-font-sans); line-height:1.8; }}
    .box {{ max-width:740px; margin:56px auto; padding:28px 24px; border-top:3px solid var(--ds-text-primary); border-bottom:1px solid var(--ds-border-strong); }}
    h1 {{ font-family:var(--ds-font-heading); margin-top:0; }}
    a {{ color:var(--ds-accent-alt); font-weight:700; }}
    ul {{ font-size:0.9rem; color:var(--ds-text-secondary); }}
  </style>
</head>
<body>
  <div class="box">
    <h1>{_esc(date_str)} 今日未出稿说明</h1>
    <p>今日未能抓到符合<strong>取证标准（文章页 + HTTP 200 + 正文 ≥ 600 词 + robots.txt 合规）</strong>的外刊原文。系统<strong>绝不编造文章，也不消耗期号</strong>。</p>
    <p><strong>原因：</strong>{_esc(reason)}</p>
    <h3>本次尝试与拒绝记录</h3>
    <ul>{items}</ul>
    <p><a href="../index.html">← 返回每日外刊精读主页</a></p>
  </div>
</body>
</html>
"""


def patch_prev_issue_next_link(prev_html_path: Path, next_filename: str, next_issue_num: int, next_zh_title: str) -> bool:
    if not prev_html_path.exists():
        return False
    text = prev_html_path.read_text(encoding="utf-8")
    replacement = render_next_nav_html(
        {"filename": next_filename, "issue_num": next_issue_num, "zh_title": next_zh_title}
    )
    pattern = re.compile(r"<!-- NAV_NEXT:START -->.*?<!-- NAV_NEXT:END -->", re.DOTALL)
    if pattern.search(text):
        prev_html_path.write_text(pattern.sub("<!-- NAV_NEXT:START -->" + replacement + "<!-- NAV_NEXT:END -->", text, count=1), encoding="utf-8")
        return True
    old_span = '<span class="pg disabled">这是目前最新一期</span>'
    if old_span in text:
        prev_html_path.write_text(text.replace(old_span, replacement, 1), encoding="utf-8")
        return True
    return False
