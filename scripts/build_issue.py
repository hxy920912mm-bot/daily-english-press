"""Deterministic offline HTML renderer, homepage builder, and PWA updater."""

from __future__ import annotations

import datetime as dt
import html
import json
import re
from pathlib import Path
from typing import Any

from scripts.svg_art import generate_island_svg


def _esc(val: Any) -> str:
    return html.escape(str(val), quote=True)


def _safe_json_for_script(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False).replace("</", "<\\/")


# Shared visual system CSS (100% offline, system fonts only)
ISSUE_CSS = r"""
:root {
  --deep: #123038;
  --deep-2: #1b4450;
  --teal: #3f7d8c;
  --teal-soft: #e6eff1;
  --orange: #e0804c;
  --orange-soft: #faece3;
  --paper: #f6f2e9;
  --card: #fffdf9;
  --ink: #1e2d31;
  --muted: #55666b;
  --line: #dcd4c4;
  --gold: #c98a1c;
  --gold-bg: #fff6dc;
  --gold-bd: #e3b34c;
  --pre: #8b5a2b;
  --pre-bg: #f5ebe0;
  --rt: #b83227;
  --rt-bg: #fbeaea;
  --suf: #6c3483;
  --suf-bg: #f2e9f7;
  --ok: #1f6f50;
  --ok-bg: #e6f4ee;
  --warn: #9a6400;
  --warn-bg: #fff5da;
  --bad: #a62c2b;
  --bad-bg: #fdeaea;
  --serif: Georgia, "Songti SC", "STSong", "Noto Serif CJK SC", serif;
  --sans: "Microsoft YaHei", "PingFang SC", "Hiragino Sans GB", sans-serif;
  --radius: 14px;
  --shadow: 0 6px 24px rgba(18, 48, 56, 0.08);
}

*, *::before, *::after { box-sizing: border-box; }
html { scroll-behavior: smooth; }
body {
  margin: 0;
  background: var(--paper);
  color: var(--ink);
  font-family: var(--sans);
  line-height: 1.72;
  font-size: 16px;
  -webkit-font-smoothing: antialiased;
  overflow-x: hidden;
}

a { color: var(--teal); text-decoration: none; }
a:hover { text-decoration: underline; }

.topbar {
  position: sticky;
  top: 0;
  z-index: 50;
  background: rgba(18, 48, 56, 0.96);
  color: var(--paper);
  border-bottom: 2px solid var(--orange);
  backdrop-filter: blur(6px);
}
.topbar-inner {
  max-width: 1080px;
  margin: 0 auto;
  padding: 10px 18px;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}
.brand-group {
  display: flex;
  align-items: center;
  gap: 12px;
}
.brand {
  font-family: var(--serif);
  font-weight: 700;
  font-size: 1.05rem;
  color: var(--paper);
  letter-spacing: 0.02em;
}
.brand:hover { text-decoration: none; opacity: 0.9; }
.home-link {
  font-size: 0.82rem;
  padding: 4px 10px;
  border-radius: 999px;
  background: rgba(246, 242, 233, 0.14);
  color: var(--paper);
  white-space: nowrap;
}
.home-link:hover { background: rgba(246, 242, 233, 0.24); text-decoration: none; }

.jump {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  align-items: center;
}
.jump a {
  font-size: 0.78rem;
  color: #e4ecef;
  padding: 4px 9px;
  border-radius: 999px;
  border: 1px solid rgba(246, 242, 233, 0.2);
  white-space: nowrap;
  transition: background 0.15s, color 0.15s;
}
.jump a:hover {
  background: var(--orange);
  border-color: var(--orange);
  color: #fff;
  text-decoration: none;
}

.hero {
  background: linear-gradient(135deg, var(--deep) 0%, var(--deep-2) 60%, #245764 100%);
  color: var(--paper);
  padding: 36px 18px 42px;
  border-bottom: 4px solid var(--orange);
}
.hero-inner {
  max-width: 1080px;
  margin: 0 auto;
  display: grid;
  grid-template-columns: minmax(0, 1.35fr) minmax(260px, 0.95fr);
  gap: 28px;
  align-items: center;
}
.badges {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 14px;
}
.badge {
  display: inline-flex;
  align-items: center;
  padding: 4px 11px;
  border-radius: 999px;
  font-size: 0.78rem;
  font-weight: 600;
  letter-spacing: 0.02em;
}
.badge-cat { background: var(--orange); color: #fff; }
.badge-meta { background: rgba(246, 242, 233, 0.14); color: var(--paper); }
.badge-src { background: rgba(63, 125, 140, 0.55); color: #eef7f9; border: 1px solid rgba(255,255,255,0.18); }

.hero-en {
  font-family: var(--serif);
  font-size: clamp(1.1rem, 2vw, 1.35rem);
  font-weight: 400;
  color: #d6e4e7;
  margin: 0 0 10px;
  line-height: 1.4;
}
.hero-zh {
  font-family: var(--serif);
  font-size: clamp(1.75rem, 3.2vw, 2.45rem);
  line-height: 1.28;
  margin: 0 0 14px;
  color: var(--paper);
}
.hero-meta {
  font-size: 0.9rem;
  color: #c8d8dc;
  margin: 0 0 20px;
}
.hero-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
}
.btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  padding: 9px 16px;
  border-radius: 10px;
  border: 1px solid transparent;
  font-family: var(--sans);
  font-size: 0.88rem;
  font-weight: 600;
  cursor: pointer;
  transition: transform 0.12s, background 0.15s, border-color 0.15s;
}
.btn:active { transform: translateY(1px); }
.btn-primary { background: var(--orange); color: #fff; }
.btn-primary:hover { background: #cc6d3a; text-decoration: none; }
.btn-ghost {
  background: rgba(246, 242, 233, 0.12);
  color: var(--paper);
  border-color: rgba(246, 242, 233, 0.35);
}
.btn-ghost:hover { background: rgba(246, 242, 233, 0.22); text-decoration: none; }
.btn-soft {
  background: var(--teal-soft);
  color: var(--deep);
  border-color: #c3d8dd;
}
.btn-soft:hover { background: #d5e5e9; }
.btn-outline {
  background: #fff;
  color: var(--deep);
  border-color: var(--line);
}
.btn-outline:hover { background: var(--paper); }

.hero-art svg {
  width: 100%;
  height: auto;
  display: block;
  border-radius: 18px;
  box-shadow: 0 14px 36px rgba(0, 0, 0, 0.28);
}

.wrap {
  max-width: 1020px;
  margin: 0 auto;
  padding: 28px 18px 60px;
}

section.block {
  background: var(--card);
  border: 1px solid var(--line);
  border-radius: var(--radius);
  padding: 26px 26px 28px;
  margin-bottom: 24px;
  box-shadow: var(--shadow);
  scroll-margin-top: 76px;
}
.sec-head {
  display: flex;
  align-items: baseline;
  gap: 12px;
  padding-bottom: 12px;
  margin-bottom: 18px;
  border-bottom: 2px solid var(--paper);
}
.sec-num {
  font-family: var(--serif);
  font-size: 1.5rem;
  font-weight: 700;
  color: var(--orange);
  line-height: 1;
}
.sec-title {
  margin: 0;
  font-family: var(--serif);
  font-size: 1.38rem;
  color: var(--deep);
}
.sec-sub {
  margin-left: auto;
  font-size: 0.82rem;
  color: var(--muted);
}

/* 01 Guide */
.guide-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 14px;
  margin-bottom: 18px;
}
.guide-card {
  background: var(--paper);
  border-left: 4px solid var(--teal);
  border-radius: 10px;
  padding: 14px 16px;
}
.guide-card h3 {
  margin: 0 0 6px;
  font-size: 0.94rem;
  color: var(--deep);
}
.guide-card p { margin: 0; font-size: 0.92rem; color: var(--ink); }
.pre-q {
  background: var(--orange-soft);
  border: 1px solid #f0cfb9;
  border-radius: 10px;
  padding: 14px 18px;
}
.pre-q h3 { margin: 0 0 8px; font-size: 0.95rem; color: #8c3d15; }
.pre-q ol { margin: 0; padding-left: 20px; font-size: 0.92rem; }
.pre-q li + li { margin-top: 6px; }

/* 02 Text & TTS */
.tts-bar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px 14px;
  background: var(--paper);
  border: 1px solid var(--line);
  border-radius: 10px;
  padding: 10px 14px;
  margin-bottom: 18px;
  font-size: 0.86rem;
}
.tts-group { display: inline-flex; align-items: center; gap: 6px; }
.tts-bar select, .tts-bar input[type="range"] {
  accent-color: var(--orange);
  font-family: var(--sans);
}
.tts-bar select {
  padding: 4px 8px;
  border-radius: 8px;
  border: 1px solid var(--line);
  background: #fff;
  color: var(--deep);
}
.tts-status { margin-left: auto; color: var(--muted); font-size: 0.82rem; }

.para-card {
  border: 1px solid #e6dfd2;
  border-radius: 12px;
  padding: 16px 18px;
  margin-bottom: 14px;
  background: #fff;
  transition: background 0.2s, border-color 0.2s, box-shadow 0.2s;
}
.para-card.speaking {
  background: #fffaf0;
  border-color: var(--orange);
  box-shadow: 0 0 0 3px rgba(224, 128, 76, 0.16);
}
.para-top {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}
.para-en {
  margin: 0;
  font-family: var(--serif);
  font-size: 1.07rem;
  line-height: 1.82;
  color: #16262a;
}
.speak-btn {
  flex-shrink: 0;
  display: inline-flex;
  align-items: center;
  gap: 4px;
  border: 1px solid #c9d9dd;
  background: var(--teal-soft);
  color: var(--deep);
  border-radius: 999px;
  padding: 5px 11px;
  font-size: 0.78rem;
  font-weight: 600;
  cursor: pointer;
  white-space: nowrap;
}
.speak-btn:hover { background: #d2e4e8; }
.speak-btn.active { background: var(--orange); color: #fff; border-color: var(--orange); }
.gloss-row {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 12px;
  padding-top: 10px;
  border-top: 1px dashed #e3dccf;
}
.gloss-chip {
  font-size: 0.83rem;
  background: var(--paper);
  color: var(--deep);
  padding: 3px 10px;
  border-radius: 8px;
  border: 1px solid #e2dacb;
}
.gloss-chip b { color: var(--deep); font-family: var(--serif); }
.gloss-chip em { font-style: italic; color: var(--teal); margin: 0 4px; }

/* 03 Vocab table */
.table-wrap {
  width: 100%;
  overflow-x: auto;
  border: 1px solid var(--line);
  border-radius: 10px;
}
table.vocab-tbl {
  width: 100%;
  border-collapse: collapse;
  min-width: 680px;
  font-size: 0.9rem;
}
.vocab-tbl th {
  background: var(--deep);
  color: var(--paper);
  text-align: left;
  padding: 10px 12px;
  font-weight: 600;
  white-space: nowrap;
}
.vocab-tbl td {
  padding: 10px 12px;
  border-bottom: 1px solid #ece5d8;
  vertical-align: top;
}
.vocab-tbl tr:nth-child(even) td { background: #fbf8f2; }
.vocab-tbl tr:last-child td { border-bottom: none; }
.v-word { font-family: var(--serif); font-weight: 700; color: var(--deep); white-space: nowrap; }
.v-phon { font-family: var(--sans); font-size: 0.82rem; color: var(--muted); white-space: nowrap; }
.v-pos { font-size: 0.82rem; color: var(--teal); font-weight: 600; white-space: nowrap; }
.v-ex { font-family: var(--serif); font-size: 0.88rem; color: #314449; line-height: 1.55; }

/* 04 词汇四步法 (FSW) */
.fsw-intro {
  background: var(--paper);
  border-left: 4px solid var(--orange);
  padding: 11px 15px;
  border-radius: 8px;
  margin: 0 0 20px;
  font-size: 0.9rem;
  color: var(--ink);
}
.fw {
  border: 1px solid var(--line);
  border-top: 4px solid var(--deep);
  border-radius: 12px;
  padding: 18px 20px;
  margin-bottom: 22px;
  background: #fff;
}
.fw-head {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: 10px;
  padding-bottom: 10px;
  margin-bottom: 14px;
  border-bottom: 1px solid #eae2d3;
}
.fw-idx {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 26px;
  height: 26px;
  border-radius: 50%;
  background: var(--deep);
  color: var(--paper);
  font-size: 0.82rem;
  font-weight: 700;
}
.fw-word {
  font-family: var(--serif);
  font-size: 1.45rem;
  font-weight: 700;
  color: var(--deep);
}
.fw-phon { font-size: 0.88rem; color: var(--muted); }
.fw-pos { font-size: 0.84rem; font-weight: 700; color: var(--orange); }
.fw-brief { font-size: 0.94rem; color: var(--ink); }

.fw-step {
  margin-top: 16px;
  padding: 14px 16px;
  border-radius: 10px;
  background: #faf7f1;
  border: 1px solid #ebe3d4;
}
.fw-step-title {
  margin: 0 0 10px;
  font-size: 0.95rem;
  font-weight: 700;
  color: var(--deep);
  display: flex;
  align-items: center;
  gap: 8px;
}
.fw-step-tag {
  font-size: 0.74rem;
  padding: 2px 8px;
  border-radius: 999px;
  background: var(--deep);
  color: var(--paper);
}

.morph-line {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
  margin-bottom: 14px;
  font-size: 0.92rem;
}
.k-pre, .k-rt, .k-suf {
  display: inline-flex;
  align-items: baseline;
  gap: 4px;
  padding: 3px 9px;
  border-radius: 6px;
  font-weight: 700;
  border: 1px solid transparent;
}
.k-pre { color: var(--pre); background: var(--pre-bg); border-color: #dec8ae; }
.k-rt  { color: var(--rt);  background: var(--rt-bg);  border-color: #eabcbc; }
.k-suf { color: var(--suf); background: var(--suf-bg); border-color: #d6bee3; }
.morph-line small { font-weight: 400; opacity: 0.88; font-size: 0.8rem; }
.morph-plus { color: var(--muted); font-weight: 700; }

/* Responsive Word Tree */
.wt {
  margin-top: 10px;
  padding: 14px 12px 12px;
  background: #fff;
  border: 1px dashed #d6cbb7;
  border-radius: 10px;
}
.wt-root {
  max-width: 340px;
  margin: 0 auto;
  text-align: center;
  padding: 8px 14px;
  border-radius: 10px;
  background: var(--deep);
  color: var(--paper);
  font-size: 0.9rem;
}
.wt-root strong {
  font-family: var(--serif);
  font-size: 1.04rem;
  color: #f6c278;
  margin-right: 6px;
}
.wt-conn {
  width: 100%;
  height: 30px;
  display: block;
}
.wt-cols {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
}
.wt-b {
  display: flex;
  flex-direction: column;
  gap: 8px;
  background: var(--paper);
  border: 1px solid #e2dacb;
  border-top: 3px solid var(--teal);
  border-radius: 9px;
  padding: 10px;
  min-width: 0;
}
.wt-b:nth-child(2) { border-top-color: var(--orange); }
.wt-b:nth-child(3) { border-top-color: var(--suf); }
.wt-b-label {
  font-size: 0.78rem;
  font-weight: 700;
  color: var(--deep);
  text-align: center;
  padding-bottom: 4px;
  border-bottom: 1px solid #e3dacb;
}
.wt-card {
  background: #fff;
  border: 1px solid #dfd7c7;
  border-radius: 8px;
  padding: 8px 10px;
  font-size: 0.84rem;
  line-height: 1.45;
  overflow-wrap: anywhere;
}
.wt-card.hi {
  background: var(--gold-bg);
  border: 2px solid var(--gold-bd);
  box-shadow: 0 3px 10px rgba(201, 138, 28, 0.16);
}
.wt-card-top {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 4px;
}
.wt-card-word { font-family: var(--serif); font-weight: 700; color: var(--deep); font-size: 0.92rem; }
.wt-badge {
  font-size: 0.68rem;
  font-weight: 700;
  padding: 1px 6px;
  border-radius: 999px;
  background: var(--gold);
  color: #fff;
  white-space: nowrap;
}
.wt-card-meta { font-size: 0.78rem; color: var(--muted); }
.wt-card-bd { font-size: 0.76rem; color: var(--teal); margin-top: 2px; }

.ety-anchors { display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 8px; align-items: center; font-size: 0.88rem; }
.anchor-pill { background: var(--teal-soft); color: var(--deep); border-radius: 999px; padding: 2px 10px; font-family: var(--serif); font-weight: 700; font-size: 0.85rem; }
.ety-story { margin: 0 0 8px; font-size: 0.92rem; }
.ety-fun { margin: 0; font-size: 0.87rem; color: #5b4322; background: #fcf3e1; border-left: 3px solid var(--gold); padding: 7px 11px; border-radius: 6px; }

.en-def { margin: 0 0 10px; font-family: var(--serif); font-style: italic; font-size: 0.92rem; color: var(--deep-2); background: #fff; padding: 8px 12px; border-radius: 8px; border: 1px solid #e4ddd0; }
.sense-list { display: flex; flex-direction: column; gap: 10px; }
.sense-item { background: #fff; border: 1px solid #e5dfd3; border-radius: 8px; padding: 10px 12px; }
.sense-head { font-size: 0.9rem; margin-bottom: 4px; }
.sense-ctx { display: inline-block; font-size: 0.76rem; font-weight: 700; color: var(--teal); background: var(--teal-soft); padding: 1px 7px; border-radius: 6px; margin-right: 6px; }
.sense-ex { margin: 4px 0 0; font-size: 0.86rem; color: #2b3d42; }
.sense-ex .en { font-family: var(--serif); }
.sense-ex .zh { color: var(--muted); display: block; font-size: 0.84rem; }

.disc-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 10px; }
.disc-box { background: #fff; border: 1px solid #e4ddd0; border-radius: 8px; padding: 10px 12px; font-size: 0.86rem; }
.disc-box h4 { margin: 0 0 6px; font-size: 0.84rem; color: var(--deep); border-bottom: 1px solid #eee7da; padding-bottom: 4px; }
.disc-box ul { margin: 0; padding-left: 16px; }
.disc-box li + li { margin-top: 5px; }
.disc-box strong { font-family: var(--serif); color: var(--deep); }

.fw-step.fw-quiz {
  margin-top: 18px;
  background: var(--orange-soft);
  border: 1px solid #edc9b0;
}
.fw-quiz ol { margin: 0 0 12px; padding-left: 20px; font-size: 0.93rem; }
.fw-quiz li + li { margin-top: 8px; }
.fw-quiz .q-en { font-family: var(--serif); }
.fw-quiz .q-hint { font-size: 0.82rem; color: #7e4b2c; margin-left: 6px; }
details.ans-box {
  background: #fff;
  border: 1px solid #e2d8c7;
  border-radius: 8px;
  padding: 10px 14px;
}
details.ans-box summary {
  cursor: pointer;
  font-weight: 700;
  color: var(--deep);
  font-size: 0.9rem;
}
details.ans-box ol { margin: 10px 0 0; padding-left: 20px; font-size: 0.88rem; }

/* 05 Long sentences */
.ls-card {
  border: 1px solid #e2dacb;
  border-left: 4px solid var(--teal);
  border-radius: 10px;
  padding: 15px 18px;
  margin-bottom: 14px;
  background: #fff;
}
.ls-en { font-family: var(--serif); font-size: 1.03rem; line-height: 1.72; color: var(--deep); margin: 0 0 10px; }
.ls-meta { font-size: 0.89rem; margin: 6px 0; }
.ls-label { font-weight: 700; color: var(--orange); margin-right: 4px; }
.ls-notes { margin: 6px 0 8px; padding-left: 18px; font-size: 0.88rem; color: var(--ink); }
.ls-zh { background: var(--paper); padding: 8px 12px; border-radius: 8px; font-size: 0.92rem; margin: 0; }

/* 06 Summary */
.sum-list { list-style: none; padding: 0; margin: 0; counter-reset: sum; display: grid; gap: 10px; }
.sum-list li {
  counter-increment: sum;
  display: flex;
  gap: 12px;
  align-items: flex-start;
  background: var(--paper);
  padding: 12px 15px;
  border-radius: 10px;
  font-size: 0.94rem;
}
.sum-list li::before {
  content: counter(sum);
  flex-shrink: 0;
  width: 24px;
  height: 24px;
  border-radius: 50%;
  background: var(--deep);
  color: var(--paper);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-size: 0.8rem;
  font-weight: 700;
  margin-top: 2px;
}

/* 07 Practice */
.sub-h { font-size: 1.02rem; color: var(--deep); margin: 20px 0 10px; padding-left: 10px; border-left: 4px solid var(--orange); }
.sub-h:first-of-type { margin-top: 4px; }

.blank-item {
  border: 1px solid #e3dacb;
  border-radius: 10px;
  padding: 12px 14px;
  margin-bottom: 10px;
  background: #fff;
}
.blank-sent { font-family: var(--serif); font-size: 0.98rem; margin: 0 0 8px; }
.blank-input {
  width: min(210px, 100%);
  padding: 5px 10px;
  border: 1px solid #b9c8cc;
  border-radius: 7px;
  font-family: var(--serif);
  font-size: 0.96rem;
  color: var(--deep);
  background: #fafcfd;
}
.blank-hint { font-size: 0.82rem; color: var(--muted); }
.blank-fb { margin-top: 7px; font-size: 0.86rem; padding: 6px 10px; border-radius: 7px; display: none; }
.blank-fb.show { display: block; }
.blank-fb.ok { background: var(--ok-bg); color: var(--ok); }
.blank-fb.warn { background: var(--warn-bg); color: var(--warn); }
.blank-fb.bad { background: var(--bad-bg); color: var(--bad); }
.practice-actions { display: flex; flex-wrap: wrap; gap: 8px; margin: 12px 0 18px; }

.qa-card { border: 1px solid #e3dacb; border-radius: 10px; padding: 12px 14px; margin-bottom: 10px; background: #fff; }
.qa-q { margin: 0 0 8px; font-weight: 600; color: var(--deep); font-size: 0.94rem; }
.qa-a { display: none; margin-top: 8px; background: var(--paper); border-radius: 8px; padding: 10px 12px; font-size: 0.9rem; }
.qa-a.open { display: block; }

.writing-box { border: 1px solid #e3dacb; background: #fbf8f2; border-radius: 10px; padding: 15px 16px; }
.pattern-pill { display: inline-block; font-family: var(--serif); font-weight: 700; color: var(--deep); background: var(--teal-soft); padding: 4px 10px; border-radius: 7px; font-size: 0.9rem; margin-bottom: 6px; }
.writing-ta {
  width: 100%;
  min-height: 92px;
  padding: 10px 12px;
  border: 1px solid #c9c0af;
  border-radius: 8px;
  font-family: var(--serif);
  font-size: 0.96rem;
  resize: vertical;
  margin: 8px 0 10px;
}
.writing-sample { display: none; margin-top: 10px; background: #fff; border-left: 4px solid var(--ok); padding: 10px 14px; border-radius: 8px; font-size: 0.9rem; }
.writing-sample.open { display: block; }

/* 08 Extend */
.ext-links { display: flex; flex-wrap: wrap; gap: 10px; margin-bottom: 14px; }
.tip-list { margin: 0 0 14px; padding-left: 20px; font-size: 0.92rem; }
.tip-list li + li { margin-top: 6px; }
.tag-row { display: flex; flex-wrap: wrap; gap: 8px; }
.tag { font-size: 0.8rem; padding: 4px 11px; border-radius: 999px; background: var(--teal-soft); color: var(--deep); font-weight: 600; }

/* Footer issue nav */
.issue-nav {
  max-width: 1020px;
  margin: 0 auto 38px;
  padding: 0 18px;
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 14px;
}
.nav-card {
  display: block;
  background: var(--card);
  border: 1px solid var(--line);
  border-radius: 12px;
  padding: 14px 18px;
  color: var(--deep);
  box-shadow: var(--shadow);
}
.nav-card:hover { border-color: var(--orange); text-decoration: none; }
.nav-card.disabled { opacity: 0.58; cursor: default; background: #f1ece2; }
.nav-card.next { text-align: right; }
.nav-dir { font-size: 0.78rem; color: var(--muted); display: block; margin-bottom: 2px; }
.nav-title { font-weight: 700; font-size: 0.94rem; }

.to-top {
  position: fixed;
  right: 18px;
  bottom: 20px;
  width: 42px;
  height: 42px;
  border-radius: 50%;
  border: none;
  background: var(--deep);
  color: var(--paper);
  font-size: 1.15rem;
  cursor: pointer;
  box-shadow: 0 6px 18px rgba(18, 48, 56, 0.28);
  opacity: 0;
  pointer-events: none;
  transition: opacity 0.2s, background 0.15s;
}
.to-top.show { opacity: 1; pointer-events: auto; }
.to-top:hover { background: var(--orange); }

.site-foot {
  text-align: center;
  color: var(--muted);
  font-size: 0.8rem;
  padding: 0 18px 34px;
}

@media (max-width: 860px) {
  .hero-inner { grid-template-columns: 1fr; }
  .guide-grid { grid-template-columns: 1fr; }
  .disc-grid { grid-template-columns: 1fr; }
}

@media (max-width: 760px) {
  .wt-cols { grid-template-columns: 1fr; }
  .wt-conn { display: none; }
  section.block { padding: 20px 16px 22px; }
  .fw { padding: 14px 13px; }
  .issue-nav { grid-template-columns: 1fr; }
  .nav-card.next { text-align: left; }
  .tts-status { margin-left: 0; width: 100%; }
  .para-top { flex-direction: column; }
}
""".strip()


ISSUE_JS_TEMPLATE = r"""
(() => {
  const BLANKS = __BLANKS_JSON__;
  const DRAFT_KEY = "dep_writing_" + __ISSUE_KEY__;

  // --- Back to top ---
  const toTop = document.getElementById("toTopBtn");
  if (toTop) {
    window.addEventListener("scroll", () => {
      toTop.classList.toggle("show", window.scrollY > 360);
    }, { passive: true });
    toTop.addEventListener("click", () => {
      window.scrollTo({ top: 0, behavior: "smooth" });
    });
  }

  // --- Web Speech TTS ---
  const synth = window.speechSynthesis || null;
  const accentSel = document.getElementById("ttsAccent");
  const rateInput = document.getElementById("ttsRate");
  const rateVal = document.getElementById("ttsRateVal");
  const ttsStatus = document.getElementById("ttsStatus");
  let activeBtn = null;
  let activeCard = null;

  function clearSpeaking() {
    if (activeBtn) {
      activeBtn.classList.remove("active");
      activeBtn.textContent = "🔊 朗读";
      activeBtn = null;
    }
    if (activeCard) {
      activeCard.classList.remove("speaking");
      activeCard = null;
    }
  }

  function pickVoice(langPref) {
    if (!synth) return null;
    const voices = synth.getVoices() || [];
    const target = langPref.toLowerCase();
    return (
      voices.find(v => v.lang && v.lang.toLowerCase() === target) ||
      voices.find(v => v.lang && v.lang.toLowerCase().startsWith(target.slice(0, 5))) ||
      voices.find(v => v.lang && v.lang.toLowerCase().startsWith("en")) ||
      null
    );
  }

  if (rateInput && rateVal) {
    rateInput.addEventListener("input", () => {
      rateVal.textContent = Number(rateInput.value).toFixed(2) + "x";
    });
  }

  document.querySelectorAll(".speak-btn").forEach(btn => {
    btn.addEventListener("click", () => {
      const card = btn.closest(".para-card");
      const text = btn.dataset.text || (card ? card.querySelector(".para-en").textContent : "");
      if (!synth) {
        if (ttsStatus) ttsStatus.textContent = "当前浏览器不支持系统朗读（speechSynthesis）";
        return;
      }
      const wasActive = activeBtn === btn;
      synth.cancel();
      clearSpeaking();
      if (wasActive) {
        if (ttsStatus) ttsStatus.textContent = "已停止朗读";
        return;
      }
      const utter = new SpeechSynthesisUtterance(text);
      const langPref = accentSel ? accentSel.value : "en-US";
      utter.lang = langPref;
      const v = pickVoice(langPref);
      if (v) utter.voice = v;
      utter.rate = rateInput ? parseFloat(rateInput.value) : 0.95;
      utter.onend = () => {
        clearSpeaking();
        if (ttsStatus) ttsStatus.textContent = "朗读完成";
      };
      utter.onerror = () => {
        clearSpeaking();
        if (ttsStatus) ttsStatus.textContent = "朗读中断，请再试一次";
      };
      activeBtn = btn;
      activeCard = card;
      btn.classList.add("active");
      btn.textContent = "⏹ 停止";
      if (card) card.classList.add("speaking");
      if (ttsStatus) ttsStatus.textContent = "正在朗读（" + (langPref === "en-GB" ? "英音" : "美音") + "）…";
      synth.speak(utter);
    });
  });

  if (synth && "onvoiceschanged" in synth) {
    synth.onvoiceschanged = () => { /* warm up voices */ };
  }

  // --- Practice blanks ---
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
        if (!val) {
          setFb(idx, "warn", "还没有填写哦，提示：" + item.hint);
        } else if (val === ans) {
          setFb(idx, "ok", "✅ 正确！就是本期核心词「" + item.answer + "」。");
        } else if (alts.includes(val)) {
          setFb(idx, "warn", "👍 该词也对，语法和语境都成立；但本题考查本期词「" + item.answer + "」。");
        } else {
          setFb(idx, "bad", "❌ 再试试看。提示：" + item.hint);
        }
      });
    });
  }

  if (showBtn) {
    showBtn.addEventListener("click", () => {
      BLANKS.forEach((item, idx) => {
        const input = document.getElementById("blank-in-" + idx);
        if (input) input.value = item.answer;
        const altStr = (item.acceptable_alts && item.acceptable_alts.length)
          ? "（常见近义替代：" + item.acceptable_alts.join(" / ") + "）"
          : "";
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
        if (fb) {
          fb.className = "blank-fb";
          fb.textContent = "";
        }
      });
    });
  }

  // --- Q&A toggles ---
  document.querySelectorAll(".qa-toggle").forEach(btn => {
    btn.addEventListener("click", () => {
      const target = document.getElementById(btn.dataset.target);
      if (!target) return;
      const open = target.classList.toggle("open");
      btn.textContent = open ? "收起参考答案" : "查看参考答案";
    });
  });

  // --- Writing draft & sample toggle ---
  const writingTa = document.getElementById("writingDraft");
  if (writingTa) {
    try {
      const saved = localStorage.getItem(DRAFT_KEY);
      if (saved) writingTa.value = saved;
      writingTa.addEventListener("input", () => {
        localStorage.setItem(DRAFT_KEY, writingTa.value);
      });
    } catch (_) { /* ignore storage errors */ }
  }
  const writingToggle = document.getElementById("writingToggleBtn");
  const writingSample = document.getElementById("writingSample");
  if (writingToggle && writingSample) {
    writingToggle.addEventListener("click", () => {
      const open = writingSample.classList.toggle("open");
      writingToggle.textContent = open ? "收起参考示例" : "展开参考示例";
    });
  }
})();
""".strip()


def _tree_html(tree: dict[str, Any]) -> str:
    conn_svg = (
        '<svg class="wt-conn" viewBox="0 0 600 30" preserveAspectRatio="none" aria-hidden="true">'
        '<line x1="300" y1="0" x2="300" y2="14" stroke="#3f7d8c" stroke-width="2"/>'
        '<line x1="100" y1="14" x2="500" y2="14" stroke="#3f7d8c" stroke-width="2"/>'
        '<line x1="100" y1="14" x2="100" y2="30" stroke="#3f7d8c" stroke-width="2"/>'
        '<line x1="300" y1="14" x2="300" y2="30" stroke="#e0804c" stroke-width="2"/>'
        '<line x1="500" y1="14" x2="500" y2="30" stroke="#6c3483" stroke-width="2"/>'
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
        f'<span class="fw-idx">{idx}</span>'
        f'<span class="fw-word">{_esc(w["word"])}</span>'
        f'<span class="fw-phon">{_esc(w["phonetic"])}</span>'
        f'<span class="fw-pos">{_esc(w["pos"])}</span>'
        f'<span class="fw-brief">{_esc(w["brief_meaning"])}</span>'
        "</div>"
        '<div class="fw-step">'
        '<h4 class="fw-step-title"><span class="fw-step-tag">一</span>构词与同根词树</h4>'
        f'<div class="morph-line">{"".join(morph_parts)}</div>'
        f'{_tree_html(w["tree"])}'
        "</div>"
        '<div class="fw-step">'
        '<h4 class="fw-step-title"><span class="fw-step-tag">二</span>词源溯源</h4>'
        f'<div class="ety-anchors"><span>熟词搭桥：</span>{anchors}</div>'
        f'<p class="ety-story">{_esc(ety["origin_story"])}</p>'
        f'<p class="ety-fun">彩蛋：{_esc(ety["fun_fact"])}</p>'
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
        f'<li><strong>{_esc(q["answer"])}</strong> — {_esc(q["explanation"])}</li>'
        for q in fsw["quiz"]
    )
    return (
        '<section class="block" id="fsw">'
        '<div class="sec-head">'
        '<span class="sec-num">04</span>'
        '<h2 class="sec-title">词汇四步法</h2>'
        '<span class="sec-sub">5 个核心词根家族 · 构词 / 词源 / 词义 / 辨析</span>'
        "</div>"
        '<p class="fsw-intro">从本期重点词表中精选 5 个构词能力最强的词根家族，按「构词树 → 词源 → 多义语境 → 辨析」四步彻底打通记忆网。棕色前缀、红色词根、紫色后缀一眼拆解，金色卡片为本期核心词。</p>'
        f"{words_html}"
        '<div class="fw-step fw-quiz">'
        '<h4 class="fw-step-title"><span class="fw-step-tag">五</span>随堂自测（5 题覆盖上述词根词）</h4>'
        f"<ol>{quiz_q}</ol>"
        '<details class="ans-box"><summary>点击展开参考答案与解析</summary>'
        f"<ol>{quiz_a}</ol>"
        "</details></div>"
        "</section>"
    )


def render_next_nav_html(next_issue: dict[str, Any] | None) -> str:
    if next_issue and next_issue.get("filename"):
        return (
            f'<a class="nav-card next" href="{_esc(next_issue["filename"])}">'
            '<span class="nav-dir">下一期 →</span>'
            f'<span class="nav-title">第 {next_issue["issue_num"]} 期 · {_esc(next_issue["zh_title"])}</span>'
            "</a>"
        )
    return (
        '<div class="nav-card next disabled" aria-disabled="true">'
        '<span class="nav-dir">下一期 →</span>'
        '<span class="nav-title">下期敬请期待</span>'
        "</div>"
    )


def render_issue_html(
    issue_data: dict[str, Any],
    prev_issue: dict[str, Any] | None = None,
    next_issue: dict[str, Any] | None = None,
) -> str:
    """Render a complete, offline-ready single-file issue HTML page."""
    issue_num = issue_data["issue_num"]
    date_str = issue_data["date"]
    cat = issue_data["category"]
    hero_svg = generate_island_svg(f"{date_str}-{issue_num}", category=cat, compact=False)

    # 01 Guide
    guide = issue_data["guide"]
    pre_qs = "".join(f"<li>{_esc(q)}</li>" for q in guide["pre_questions"])

    # 02 Paragraphs
    para_cards = []
    for p_i, para in enumerate(issue_data["paragraphs"], 1):
        gloss_html = "".join(
            f'<span class="gloss-chip"><b>{_esc(g["word"])}</b><em>{_esc(g["pos"])}</em>{_esc(g["meaning"])}</span>'
            for g in para["gloss"]
        )
        para_cards.append(
            f'<div class="para-card" data-para="{p_i}">'
            '<div class="para-top">'
            f'<p class="para-en">{_esc(para["en"])}</p>'
            f'<button type="button" class="speak-btn" data-text="{_esc(para["en"])}">🔊 朗读</button>'
            "</div>"
            f'<div class="gloss-row">{gloss_html}</div>'
            "</div>"
        )

    # 03 Vocab table
    vocab_rows = "".join(
        "<tr>"
        f'<td class="v-word">{_esc(v["word"])}</td>'
        f'<td class="v-phon">{_esc(v["phonetic"])}</td>'
        f'<td class="v-pos">{_esc(v["pos"])}</td>'
        f'<td>{_esc(v["meaning"])}</td>'
        f'<td class="v-ex">{_esc(v["example"])}</td>'
        "</tr>"
        for v in issue_data["vocab"]
    )

    # 04 FSW
    fsw_html = _build_fsw_section(issue_data["fsw"])

    # 05 Long sentences
    ls_cards = []
    for idx, s in enumerate(issue_data["long_sentences"], 1):
        notes_li = "".join(f"<li>{_esc(n)}</li>" for n in s["structure_notes"])
        ls_cards.append(
            '<div class="ls-card">'
            f'<p class="ls-en"><strong>句 {idx}：</strong>{_esc(s["en"])}</p>'
            f'<p class="ls-meta"><span class="ls-label">主干提取：</span>{_esc(s["backbone"])}</p>'
            f'<ul class="ls-notes">{notes_li}</ul>'
            f'<p class="ls-zh"><span class="ls-label">参考译文：</span>{_esc(s["zh"])}</p>'
            "</div>"
        )

    # 06 Summary
    sum_items = "".join(f"<li><span>{_esc(pt)}</span></li>" for pt in issue_data["summary"])

    # 07 Practice
    practice = issue_data["practice"]
    blanks_html = []
    for idx, b in enumerate(practice["blanks"]):
        sent_esc = _esc(b["sentence"])
        input_tag = (
            f'<input type="text" class="blank-input" id="blank-in-{idx}" '
            'autocomplete="off" spellcheck="false" aria-label="填空作答">'
        )
        if "______" in sent_esc:
            sent_rendered = sent_esc.replace("______", input_tag, 1)
        elif "____" in sent_esc:
            sent_rendered = sent_esc.replace("____", input_tag, 1)
        else:
            sent_rendered = sent_esc + " " + input_tag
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
        f'<div class="qa-a" id="qa-a-{idx}">{_esc(q["answer"])}</div>'
        "</div>"
        for idx, q in enumerate(practice["qa"])
    )

    writing = practice["writing"]

    # 08 Extend
    ext = issue_data["extend"]
    primary_btn = ""
    if issue_data.get("primary_source_url"):
        label = issue_data.get("primary_source_label") or "一手来源（论文 / 公告）"
        primary_btn = (
            f'<a class="btn btn-soft" href="{_esc(issue_data["primary_source_url"])}" '
            f'target="_blank" rel="noopener noreferrer">🔬 {_esc(label)}</a>'
        )
    tips_li = "".join(f"<li>{_esc(t)}</li>" for t in ext["shadowing_tips"])
    tags_html = "".join(f'<span class="tag"># {_esc(t)}</span>' for t in ext["culture_tags"])

    # Footer prev / next nav
    if prev_issue and prev_issue.get("filename"):
        prev_nav = (
            f'<a class="nav-card prev" href="{_esc(prev_issue["filename"])}">'
            '<span class="nav-dir">← 上一期</span>'
            f'<span class="nav-title">第 {prev_issue["issue_num"]} 期 · {_esc(prev_issue["zh_title"])}</span>'
            "</a>"
        )
    else:
        prev_nav = (
            '<div class="nav-card prev disabled" aria-disabled="true">'
            '<span class="nav-dir">← 上一期</span>'
            '<span class="nav-title">已是第一期</span>'
            "</div>"
        )
    next_nav = render_next_nav_html(next_issue)

    js_code = ISSUE_JS_TEMPLATE.replace(
        "__BLANKS_JSON__", _safe_json_for_script(practice["blanks"])
    ).replace("__ISSUE_KEY__", _safe_json_for_script(f"{date_str}-{issue_num}"))

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <meta name="theme-color" content="#123038">
  <title>第 {issue_num} 期 · {_esc(issue_data["zh_title"])} | 每日外刊精读</title>
  <style>{ISSUE_CSS}</style>
</head>
<body>
  <header class="topbar">
    <div class="topbar-inner">
      <div class="brand-group">
        <a class="brand" href="../index.html">每日外刊精读</a>
        <a class="home-link" href="../index.html">← 返回主页</a>
      </div>
      <nav class="jump" aria-label="章节快速跳转">
        <a href="#guide">01 导读</a>
        <a href="#text">02 精读</a>
        <a href="#vocab">03 词汇</a>
        <a href="#fsw">04 四步法</a>
        <a href="#sentences">05 长难句</a>
        <a href="#summary">06 总结</a>
        <a href="#practice">07 练习</a>
        <a href="#extend">08 拓展</a>
      </nav>
    </div>
  </header>

  <div class="hero">
    <div class="hero-inner">
      <div>
        <div class="badges">
          <span class="badge badge-cat">{_esc(cat)}</span>
          <span class="badge badge-meta">第 {issue_num} 期 · {_esc(date_str)} · {_esc(issue_data["difficulty"])}</span>
          <span class="badge badge-src">{_esc(issue_data["source_type"])}</span>
        </div>
        <p class="hero-en">{_esc(issue_data["en_title"])}</p>
        <h1 class="hero-zh">{_esc(issue_data["zh_title"])}</h1>
        <p class="hero-meta">来源：{_esc(issue_data["source_name"])} ｜ 发布日期：{_esc(issue_data["source_date"])}</p>
        <div class="hero-actions">
          <a class="btn btn-primary" href="{_esc(issue_data["source_url"])}" target="_blank" rel="noopener noreferrer">阅读原文 →</a>
          <a class="btn btn-ghost" href="#text">开始精读</a>
        </div>
      </div>
      <div class="hero-art">{hero_svg}</div>
    </div>
  </div>

  <main class="wrap">
    <section class="block" id="guide">
      <div class="sec-head">
        <span class="sec-num">01</span>
        <h2 class="sec-title">中文导读</h2>
        <span class="sec-sub">读前建立背景与抓手</span>
      </div>
      <div class="guide-grid">
        <div class="guide-card">
          <h3>文章背景</h3>
          <p>{_esc(guide["background"])}</p>
        </div>
        <div class="guide-card">
          <h3>核心讲了什么</h3>
          <p>{_esc(guide["what_it_says"])}</p>
        </div>
        <div class="guide-card">
          <h3>为什么值得读</h3>
          <p>{_esc(guide["why_read"])}</p>
        </div>
      </div>
      <div class="pre-q">
        <h3>读前思考题</h3>
        <ol>{pre_qs}</ol>
      </div>
    </section>

    <section class="block" id="text">
      <div class="sec-head">
        <span class="sec-num">02</span>
        <h2 class="sec-title">原文精读</h2>
        <span class="sec-sub">精选 {len(issue_data["paragraphs"])} 个核心段落 · 点击喇叭可跟读</span>
      </div>
      <div class="tts-bar" aria-label="朗读控制">
        <div class="tts-group">
          <label for="ttsAccent">口音：</label>
          <select id="ttsAccent">
            <option value="en-US">美音 (US)</option>
            <option value="en-GB">英音 (UK)</option>
          </select>
        </div>
        <div class="tts-group">
          <label for="ttsRate">语速：</label>
          <input id="ttsRate" type="range" min="0.7" max="1.3" step="0.05" value="0.95">
          <span id="ttsRateVal">0.95x</span>
        </div>
        <span class="tts-status" id="ttsStatus">提示：再次点击按钮即可停止朗读</span>
      </div>
      {"".join(para_cards)}
    </section>

    <section class="block" id="vocab">
      <div class="sec-head">
        <span class="sec-num">03</span>
        <h2 class="sec-title">重点词汇表</h2>
        <span class="sec-sub">本期共 {len(issue_data["vocab"])} 个六级 / 考研核心词</span>
      </div>
      <div class="table-wrap">
        <table class="vocab-tbl">
          <thead>
            <tr>
              <th>单词</th>
              <th>音标</th>
              <th>词性</th>
              <th>释义</th>
              <th>原文例句</th>
            </tr>
          </thead>
          <tbody>{vocab_rows}</tbody>
        </table>
      </div>
    </section>

    {fsw_html}

    <section class="block" id="sentences">
      <div class="sec-head">
        <span class="sec-num">05</span>
        <h2 class="sec-title">长难句拆解</h2>
        <span class="sec-sub">集中精析 4 个经典句式</span>
      </div>
      {"".join(ls_cards)}
    </section>

    <section class="block" id="summary">
      <div class="sec-head">
        <span class="sec-num">06</span>
        <h2 class="sec-title">中文总结</h2>
        <span class="sec-sub">一分钟复盘核心观点</span>
      </div>
      <ol class="sum-list">{sum_items}</ol>
    </section>

    <section class="block" id="practice">
      <div class="sec-head">
        <span class="sec-num">07</span>
        <h2 class="sec-title">学以致用</h2>
        <span class="sec-sub">词汇填空 · 阅读问答 · 句型仿写</span>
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
        <p style="margin:4px 0 8px;font-size:0.86rem;color:#55666b;">{_esc(writing["pattern_note"])}</p>
        <p style="margin:0 0 4px;font-size:0.93rem;"><strong>仿写题目：</strong>{_esc(writing["prompt"])}</p>
        <textarea class="writing-ta" id="writingDraft" aria-label="写下你的仿写句子"></textarea>
        <button type="button" class="btn btn-soft" id="writingToggleBtn">展开参考示例</button>
        <div class="writing-sample" id="writingSample">
          <p style="margin:0 0 6px;font-family:var(--serif);color:var(--deep);">{_esc(writing["sample_en"])}</p>
          <p style="margin:0;color:var(--muted);">{_esc(writing["sample_zh"])}</p>
        </div>
      </div>
    </section>

    <section class="block" id="extend">
      <div class="sec-head">
        <span class="sec-num">08</span>
        <h2 class="sec-title">拓展与跟读</h2>
        <span class="sec-sub">版权署名与训练建议</span>
      </div>
      <div class="ext-links">
        <a class="btn btn-primary" href="{_esc(issue_data["source_url"])}" target="_blank" rel="noopener noreferrer">↗ 原文链接：{_esc(issue_data["source_name"])}</a>
        {primary_btn}
      </div>
      <ul class="tip-list">{tips_li}</ul>
      <div class="tag-row">{tags_html}</div>
    </section>
  </main>

  <nav class="issue-nav" aria-label="期数导航">
    {prev_nav}
    <!-- NAV_NEXT:START -->{next_nav}<!-- NAV_NEXT:END -->
  </nav>

  <footer class="site-foot">
    <p>每日外刊精读 · 离线单文件版本 ｜ 仅精选核心段落做学习精读，版权归原作者与出版方所有。</p>
  </footer>

  <button type="button" class="to-top" id="toTopBtn" aria-label="回到顶部">↑</button>
  <script>{js_code}</script>
</body>
</html>
"""


def render_fallback_notice_html(date_str: str, reason: str, attempted_sources: list[str]) -> str:
    items = "".join(f"<li>{_esc(s)}</li>" for s in attempted_sources[:18]) or "<li>无可用抓取记录</li>"
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{_esc(date_str)} 抓取暂停说明 | 每日外刊精读</title>
  <style>
    body {{ margin:0; background:#f6f2e9; color:#1e2d31; font-family:"Microsoft YaHei",sans-serif; line-height:1.7; }}
    .box {{ max-width:720px; margin:48px auto; padding:28px; background:#fffdf9; border:1px solid #dcd4c4; border-top:5px solid #e0804c; border-radius:14px; }}
    h1 {{ font-family:Georgia,"Songti SC",serif; color:#123038; margin-top:0; }}
    a {{ color:#3f7d8c; }}
  </style>
</head>
<body>
  <div class="box">
    <h1>{_esc(date_str)} 外刊抓取暂停说明</h1>
    <p>今日未找到符合版权、robots.txt 规范且可完整抓取的合适外刊正文。为确保内容真实可靠，系统<strong>绝不编造文章内容，也不消耗期号</strong>。</p>
    <p><strong>原因：</strong>{_esc(reason)}</p>
    <h3>本次尝试记录</h3>
    <ul>{items}</ul>
    <p><a href="../index.html">← 返回每日外刊精读主页</a></p>
  </div>
</body>
</html>
"""


def patch_prev_issue_next_link(prev_html_path: Path, next_filename: str, next_issue_num: int, next_zh_title: str) -> bool:
    """Update the previous issue's next-issue nav block via marker comments."""
    if not prev_html_path.exists():
        return False
    text = prev_html_path.read_text(encoding="utf-8")
    pattern = re.compile(r"<!-- NAV_NEXT:START -->.*?<!-- NAV_NEXT:END -->", re.DOTALL)
    replacement = (
        "<!-- NAV_NEXT:START -->"
        + render_next_nav_html(
            {"filename": next_filename, "issue_num": next_issue_num, "zh_title": next_zh_title}
        )
        + "<!-- NAV_NEXT:END -->"
    )
    if not pattern.search(text):
        return False
    new_text = pattern.sub(replacement, text, count=1)
    prev_html_path.write_text(new_text, encoding="utf-8")
    return True


INDEX_CSS = r"""
:root {
  --deep: #123038;
  --deep-2: #1b4450;
  --teal: #3f7d8c;
  --orange: #e0804c;
  --paper: #f6f2e9;
  --card: #fffdf9;
  --ink: #1e2d31;
  --muted: #56686e;
  --line: #dcd4c4;
  --serif: Georgia, "Songti SC", "STSong", serif;
  --sans: "Microsoft YaHei", "PingFang SC", sans-serif;
}
*, *::before, *::after { box-sizing: border-box; }
body { margin: 0; background: var(--paper); color: var(--ink); font-family: var(--sans); line-height: 1.65; overflow-x: hidden; }
a { color: inherit; text-decoration: none; }

.topbar { background: var(--deep); color: var(--paper); border-bottom: 3px solid var(--orange); position: sticky; top: 0; z-index: 20; }
.topbar-in { max-width: 1120px; margin: 0 auto; padding: 12px 20px; display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap; }
.logo { font-family: var(--serif); font-size: 1.18rem; font-weight: 700; display: flex; align-items: center; gap: 8px; }
.logo-dot { width: 10px; height: 10px; border-radius: 50%; background: var(--orange); display: inline-block; }
.top-actions { display: flex; align-items: center; gap: 10px; }
.top-link { font-size: 0.86rem; padding: 6px 14px; border-radius: 999px; background: var(--orange); color: #fff; font-weight: 600; }
.top-link:hover { opacity: 0.92; }

.hero { background: linear-gradient(135deg, var(--deep), var(--deep-2)); color: var(--paper); padding: 34px 20px 38px; }
.hero-in { max-width: 1120px; margin: 0 auto; display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 20px; }
.hero h1 { font-family: var(--serif); margin: 0 0 8px; font-size: clamp(1.7rem, 3vw, 2.3rem); }
.hero p { margin: 0; color: #cadadd; font-size: 0.95rem; }

.stats { display: flex; flex-wrap: wrap; gap: 12px; }
.stat { background: rgba(246, 242, 233, 0.12); border: 1px solid rgba(246, 242, 233, 0.22); border-radius: 12px; padding: 10px 16px; min-width: 112px; text-align: center; }
.stat-n { display: block; font-family: var(--serif); font-size: 1.5rem; font-weight: 700; color: #f6c278; line-height: 1.15; }
.stat-l { font-size: 0.78rem; color: #d6e4e7; }

.wrap { max-width: 1120px; margin: 0 auto; padding: 26px 20px 60px; }
.sec-title { font-family: var(--serif); font-size: 1.32rem; color: var(--deep); margin: 0 0 14px; display: flex; align-items: center; gap: 10px; }
.sec-title::before { content: ""; width: 6px; height: 22px; border-radius: 3px; background: var(--orange); display: inline-block; }

.today-card {
  display: grid;
  grid-template-columns: minmax(260px, 340px) minmax(0, 1fr);
  gap: 24px;
  background: var(--card);
  border: 1px solid var(--line);
  border-radius: 16px;
  padding: 20px;
  box-shadow: 0 10px 28px rgba(18, 48, 56, 0.08);
  margin-bottom: 34px;
  align-items: center;
}
.today-art svg { width: 100%; height: auto; display: block; border-radius: 12px; }
.badge-row { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 10px; }
.badge { font-size: 0.76rem; font-weight: 700; padding: 3px 10px; border-radius: 999px; }
.b-num { background: var(--deep); color: var(--paper); }
.b-cat { background: var(--orange); color: #fff; }
.b-src { background: #e6eff1; color: var(--deep); }
.today-en { font-family: var(--serif); color: var(--muted); font-size: 0.96rem; margin: 0 0 6px; }
.today-zh { font-family: var(--serif); color: var(--deep); font-size: 1.55rem; margin: 0 0 10px; line-height: 1.3; }
.today-desc { margin: 0 0 10px; font-size: 0.94rem; }
.today-meta { font-size: 0.84rem; color: var(--muted); margin: 0 0 16px; }
.read-btn { display: inline-flex; align-items: center; gap: 6px; padding: 10px 20px; border-radius: 10px; background: var(--deep); color: var(--paper); font-weight: 600; font-size: 0.9rem; }
.read-btn:hover { background: var(--orange); }

.filter-bar { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; margin-bottom: 16px; }
.search-in { flex: 1; min-width: 200px; max-width: 340px; padding: 8px 12px; border: 1px solid var(--line); border-radius: 9px; background: #fff; font-family: var(--sans); font-size: 0.9rem; }
.cat-btn { border: 1px solid var(--line); background: #fff; color: var(--deep); padding: 6px 13px; border-radius: 999px; font-size: 0.84rem; cursor: pointer; }
.cat-btn.active { background: var(--deep); color: var(--paper); border-color: var(--deep); }

.archive-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 16px; }
.a-card { display: flex; flex-direction: column; justify-content: space-between; background: var(--card); border: 1px solid var(--line); border-radius: 12px; padding: 16px; transition: transform 0.14s, border-color 0.14s; }
.a-card:hover { transform: translateY(-2px); border-color: var(--orange); }
.atop { display: flex; justify-content: space-between; gap: 8px; font-size: 0.78rem; color: var(--muted); margin-bottom: 8px; }
.a-cat { color: var(--orange); font-weight: 700; }
.a-en { font-family: var(--serif); font-size: 0.85rem; color: var(--muted); margin: 0 0 4px; }
.a-zh { font-family: var(--serif); font-size: 1.06rem; color: var(--deep); margin: 0 0 12px; line-height: 1.4; }
.a-link { font-size: 0.84rem; font-weight: 700; color: var(--teal); }
.empty { grid-column: 1 / -1; text-align: center; padding: 34px 16px; background: var(--card); border: 1px dashed var(--line); border-radius: 12px; color: var(--muted); }

footer { text-align: center; font-size: 0.8rem; color: var(--muted); padding: 0 20px 36px; }

@media (max-width: 860px) {
  .today-card { grid-template-columns: 1fr; }
  .archive-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
@media (max-width: 560px) {
  .archive-grid { grid-template-columns: 1fr; }
}
""".strip()


INDEX_JS = r"""
(() => {
  const search = document.getElementById("archiveSearch");
  const btns = document.querySelectorAll(".cat-btn");
  const cards = document.querySelectorAll(".a-card");
  let activeCat = "全部";

  function applyFilter() {
    const q = search ? search.value.trim().toLowerCase() : "";
    cards.forEach(c => {
      const cat = c.dataset.cat || "";
      const hay = (c.textContent || "").toLowerCase();
      const okCat = activeCat === "全部" || cat === activeCat;
      const okQ = !q || hay.includes(q);
      c.style.display = (okCat && okQ) ? "" : "none";
    });
  }

  if (search) search.addEventListener("input", applyFilter);
  btns.forEach(b => {
    b.addEventListener("click", () => {
      btns.forEach(x => x.classList.remove("active"));
      b.classList.add("active");
      activeCat = b.dataset.cat || "全部";
      applyFilter();
    });
  });

  if ("serviceWorker" in navigator) {
    window.addEventListener("load", () => {
      navigator.serviceWorker.register("sw.js").catch(() => {});
    });
  }
})();
""".strip()


def rebuild_homepage_and_pwa(root_dir: Path, ledger: dict[str, Any]) -> None:
    """Rebuild site/index.html, redirect shim, manifest.webmanifest, and sw.js."""
    site_dir = root_dir / "site"
    issues_dir = site_dir / "issues"
    site_dir.mkdir(parents=True, exist_ok=True)
    issues_dir.mkdir(parents=True, exist_ok=True)

    issues = sorted(
        ledger.get("issues", []),
        key=lambda x: (int(x.get("issue_num", 0)), x.get("date", "")),
        reverse=True,
    )
    total_issues = len(issues)
    inst_count = sum(1 for x in issues if x.get("source_type") == "机构稿")
    media_count = sum(1 for x in issues if x.get("source_type") == "媒体稿")

    if issues:
        latest = issues[0]
        latest_link = f'issues/{latest["filename"]}'
        latest_vocab = int(latest.get("vocab_count", 15))
        today_svg = generate_island_svg(
            f'{latest["date"]}-{latest["issue_num"]}',
            category=latest.get("category", "生活"),
            compact=True,
        )
        today_card = (
            '<article class="today-card">'
            f'<div class="today-art">{today_svg}</div>'
            "<div>"
            '<div class="badge-row">'
            f'<span class="badge b-num">第 {latest["issue_num"]} 期</span>'
            f'<span class="badge b-cat">{_esc(latest.get("category", "科技"))}</span>'
            f'<span class="badge b-src">{_esc(latest.get("source_type", "机构稿"))}</span>'
            "</div>"
            f'<p class="today-en">{_esc(latest.get("en_title", ""))}</p>'
            f'<h3 class="today-zh">{_esc(latest.get("zh_title", ""))}</h3>'
            f'<p class="today-desc">{_esc(latest.get("summary_one_liner", ""))}</p>'
            f'<p class="today-meta">{_esc(latest.get("date", ""))} · {_esc(latest.get("source_name", ""))} · {_esc(latest.get("difficulty", "六级 / 考研"))}</p>'
            f'<a class="read-btn" href="{_esc(latest_link)}">开始今日精读 →</a>'
            "</div></article>"
        )
    else:
        latest_link = "#archive"
        latest_vocab = 0
        today_card = (
            '<div class="today-card" style="grid-template-columns:1fr;text-align:center;">'
            "<div><h3>暂未生成精读期数</h3><p>运行 <code>python scripts/run_daily.py --demo</code> 或等待 GitHub Actions 首次触发。</p></div>"
            "</div>"
        )

    archive_items = issues[1:]
    if archive_items:
        archive_cards = "\n".join(
            f'<a class="a-card" href="issues/{_esc(item["filename"])}" data-cat="{_esc(item.get("category", "科技"))}">'
            "<div>"
            f'<div class="atop"><span class="a-cat">{_esc(item.get("category", "科技"))} · 第 {item["issue_num"]} 期</span><span>{_esc(item.get("date", ""))}</span></div>'
            f'<p class="a-en">{_esc(item.get("en_title", ""))}</p>'
            f'<h3 class="a-zh">{_esc(item.get("zh_title", ""))}</h3>'
            "</div>"
            f'<span class="a-link">{_esc(item.get("source_type", ""))} · 开始阅读 →</span>'
            "</a>"
            for item in archive_items
        )
    else:
        archive_cards = '<div class="empty" id="archiveEmpty">更多往期精读将在每天自动归档于此。</div>'

    index_html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <meta name="theme-color" content="#123038">
  <title>每日外刊精读 · 六级 / 考研精读库</title>
  <link rel="manifest" href="manifest.webmanifest">
  <link rel="icon" href="icons/icon.svg" type="image/svg+xml">
  <link rel="apple-touch-icon" href="icons/icon-192.png">
  <style>{INDEX_CSS}</style>
</head>
<body>
  <header class="topbar">
    <div class="topbar-in">
      <a class="logo" href="index.html"><span class="logo-dot"></span>每日外刊精读</a>
      <div class="top-actions">
        <a class="top-link" href="{_esc(latest_link)}">今日精读</a>
      </div>
    </div>
  </header>

  <section class="hero">
    <div class="hero-in">
      <div>
        <h1>每天一篇英文外刊，拆透词根与长难句</h1>
        <p>面向六级 / 考研水平 · 机构稿与媒体稿交替轮换 · 离线 PWA 可随时朗读</p>
      </div>
      <div class="stats" aria-label="学习进度">
        <div class="stat"><span class="stat-n">{total_issues}</span><span class="stat-l">已更新期数</span></div>
        <div class="stat"><span class="stat-n">{latest_vocab}</span><span class="stat-l">本期重点词</span></div>
        <div class="stat"><span class="stat-n">{inst_count}/{media_count}</span><span class="stat-l">机构 / 媒体</span></div>
      </div>
    </div>
  </section>

  <main class="wrap">
    <h2 class="sec-title">今日精读</h2>
    <!-- TODAY:START -->
    {today_card}
    <!-- TODAY:END -->

    <h2 class="sec-title" id="archive">往期归档</h2>
    <div class="filter-bar">
      <input type="search" class="search-in" id="archiveSearch" placeholder="搜索标题、关键词或来源…" aria-label="搜索往期归档">
      <button type="button" class="cat-btn active" data-cat="全部">全部</button>
      <button type="button" class="cat-btn" data-cat="生活">生活</button>
      <button type="button" class="cat-btn" data-cat="科技">科技</button>
      <button type="button" class="cat-btn" data-cat="兴趣">兴趣</button>
    </div>
    <div class="archive-grid">
      <!-- ARCHIVE:INSERT -->
      {archive_cards}
    </div>
  </main>

  <footer>
    <p>每日外刊精读 · 云端自动生成 &amp; 离线 PWA ｜ 版权归各外刊与研究机构所有</p>
  </footer>
  <script>{INDEX_JS}</script>
</body>
</html>
"""
    (site_dir / "index.html").write_text(index_html, encoding="utf-8")

    # Legacy homepage redirect shim for imported issues pointing to ../每日外刊精读主页.html
    shim_html = (
        '<!DOCTYPE html><html lang="zh-CN"><head><meta charset="UTF-8">'
        '<meta http-equiv="refresh" content="0; url=index.html">'
        '<title>跳转中…</title></head><body><a href="index.html">前往每日外刊精读主页</a></body></html>'
    )
    (site_dir / "每日外刊精读主页.html").write_text(shim_html, encoding="utf-8")

    # PWA manifest
    manifest = {
        "name": "每日外刊精读",
        "short_name": "外刊精读",
        "description": "六级 / 考研每日英文外刊精读库，含词汇四步法与离线朗读。",
        "start_url": "./index.html",
        "display": "standalone",
        "background_color": "#f6f2e9",
        "theme_color": "#123038",
        "icons": [
            {"src": "icons/icon-192.png", "sizes": "192x192", "type": "image/png"},
            {"src": "icons/icon-512.png", "sizes": "512x512", "type": "image/png"},
            {"src": "icons/icon.svg", "sizes": "any", "type": "image/svg+xml"},
        ],
    }
    (site_dir / "manifest.webmanifest").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    # Service Worker with auto-bumped cache version
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%d%H%M%S")
    cache_name = f"dep-cache-v{total_issues}-{stamp}"
    precache = [
        "./",
        "./index.html",
        "./manifest.webmanifest",
        "./icons/icon-192.png",
        "./icons/icon-512.png",
        "./icons/icon.svg",
    ]
    for item in issues[:10]:
        precache.append(f'./issues/{item["filename"]}')

    sw_js = f"""const CACHE_NAME = {json.dumps(cache_name)};
const PRECACHE = {json.dumps(precache, ensure_ascii=False, indent=2)};

self.addEventListener("install", (event) => {{
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => cache.addAll(PRECACHE)).then(() => self.skipWaiting())
  );
}});

self.addEventListener("activate", (event) => {{
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k)))
    ).then(() => self.clients.claim())
  );
}});

self.addEventListener("fetch", (event) => {{
  if (event.request.method !== "GET") return;
  const url = new URL(event.request.url);
  if (url.origin !== self.location.origin) return;
  event.respondWith(
    caches.match(event.request).then((cached) => {{
      const network = fetch(event.request).then((resp) => {{
        if (resp && resp.ok) {{
          const copy = resp.clone();
          caches.open(CACHE_NAME).then((cache) => cache.put(event.request, copy));
        }}
        return resp;
      }}).catch(() => cached);
      return cached || network;
    }})
  );
}});
"""
    (site_dir / "sw.js").write_text(sw_js, encoding="utf-8")
