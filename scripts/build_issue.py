"""Deterministic offline HTML renderer v2 (compatible with tools/build_site.py & Issue #46 layout)."""

from __future__ import annotations

import html
import json
import re
from pathlib import Path
from typing import Any

from scripts.schema import count_words
from scripts.svg_art import generate_island_svg


def _esc(val: Any) -> str:
    return html.escape(str(val), quote=True)


def _safe_json_for_script(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False).replace("</", "<\\/")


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
.brand-group { display: flex; align-items: center; gap: 12px; }
.brand { font-family: var(--serif); font-weight: 700; font-size: 1.05rem; color: var(--paper); }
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

.jump { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; }
.jump a {
  font-size: 0.78rem;
  color: #e4ecef;
  padding: 4px 9px;
  border-radius: 999px;
  border: 1px solid rgba(246, 242, 233, 0.2);
  white-space: nowrap;
}
.jump a:hover { background: var(--orange); border-color: var(--orange); color: #fff; text-decoration: none; }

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
.badges { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 14px; }
.badge {
  display: inline-flex;
  align-items: center;
  padding: 4px 11px;
  border-radius: 999px;
  font-size: 0.78rem;
  font-weight: 600;
  background: rgba(246, 242, 233, 0.14);
  color: var(--paper);
}
.badge.cat { background: var(--orange); color: #fff; }
.badge.no { background: rgba(18, 48, 56, 0.55); border: 1px solid rgba(247, 201, 154, 0.55); color: #f7c99a; }
.badge.type { background: rgba(63, 125, 140, 0.55); color: #eef7f9; border: 1px dashed rgba(255,255,255,0.42); }

.hero h1 {
  font-family: var(--serif);
  font-size: clamp(1.18rem, 2.1vw, 1.48rem);
  font-weight: 400;
  color: #e4eef0;
  margin: 0 0 12px;
  line-height: 1.4;
}
.hero h1 .zh {
  display: block;
  margin-top: 10px;
  font-size: clamp(1.75rem, 3.2vw, 2.4rem);
  font-weight: 700;
  line-height: 1.28;
  color: var(--paper);
}
.meta { font-size: 0.9rem; color: #c8d8dc; margin: 0 0 20px; line-height: 1.7; }
.meta b { color: #f7c99a; }
.hero-actions { display: flex; flex-wrap: wrap; gap: 10px; }

.btn-orig, .btn {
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
}
.btn-orig, .btn-primary { background: var(--orange); color: #fff; }
.btn-orig:hover, .btn-primary:hover { background: #cc6d3a; text-decoration: none; }
.btn-ghost { background: rgba(246, 242, 233, 0.12); color: var(--paper); border-color: rgba(246, 242, 233, 0.35); }
.btn-ghost:hover { background: rgba(246, 242, 233, 0.22); text-decoration: none; }
.btn-soft { background: var(--teal-soft); color: var(--deep); border-color: #c3d8dd; }
.btn-soft:hover { background: #d5e5e9; }
.btn-outline { background: #fff; color: var(--deep); border-color: var(--line); }
.btn-outline:hover { background: var(--paper); }

.hero-art svg.island { width: 100%; height: auto; display: block; border-radius: 18px; box-shadow: 0 14px 36px rgba(0, 0, 0, 0.28); }

.wrap { max-width: 1020px; margin: 0 auto; padding: 28px 18px 60px; }

section.block {
  background: var(--card);
  border: 1px solid var(--line);
  border-radius: var(--radius);
  padding: 26px 26px 28px;
  margin-bottom: 24px;
  box-shadow: var(--shadow);
  scroll-margin-top: 76px;
}
.sec-head { display: flex; align-items: baseline; gap: 12px; padding-bottom: 12px; margin-bottom: 18px; border-bottom: 2px solid var(--paper); }
.sec-num { font-family: var(--serif); font-size: 1.5rem; font-weight: 700; color: var(--orange); line-height: 1; }
.sec-title { margin: 0; font-family: var(--serif); font-size: 1.38rem; color: var(--deep); }
.sec-sub { margin-left: auto; font-size: 0.82rem; color: var(--muted); }

/* 01 Guide */
.guide-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 14px; margin-bottom: 18px; }
.guide-card { background: var(--paper); border-left: 4px solid var(--teal); border-radius: 10px; padding: 14px 16px; }
.guide-card h3 { margin: 0 0 6px; font-size: 0.94rem; color: var(--deep); }
.guide-card p { margin: 0; font-size: 0.92rem; }
.pre-q { background: var(--orange-soft); border: 1px solid #f0cfb9; border-radius: 10px; padding: 14px 18px; }
.pre-q h3 { margin: 0 0 8px; font-size: 0.95rem; color: #8c3d15; }
.pre-q ol { margin: 0; padding-left: 20px; font-size: 0.92rem; }
.pre-q li + li { margin-top: 6px; }

/* 02 Reading & TTS & Verbatim Chunks */
.speech-bar {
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
.speech-bar select, .speech-bar input[type="range"] { accent-color: var(--orange); font-family: var(--sans); }
.speech-bar select { padding: 4px 8px; border-radius: 8px; border: 1px solid var(--line); background: #fff; color: var(--deep); }
.hintx { margin-left: auto; color: var(--muted); font-size: 0.82rem; }

.para {
  border: 1px solid #e6dfd2;
  border-radius: 12px;
  padding: 16px 18px;
  margin-bottom: 16px;
  background: #fff;
  transition: background 0.2s, border-color 0.2s, box-shadow 0.2s;
}
.para.speaking { background: #fffaf0; border-color: var(--orange); box-shadow: 0 0 0 3px rgba(224, 128, 76, 0.16); }
.para-head { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; margin-bottom: 10px; }
.para-no { font-size: 0.76rem; font-weight: 700; letter-spacing: 0.06em; color: var(--teal); background: var(--teal-soft); padding: 3px 9px; border-radius: 999px; }
.spk, .zh-btn {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  border: 1px solid #c9d9dd;
  background: var(--teal-soft);
  color: var(--deep);
  border-radius: 999px;
  padding: 4px 11px;
  font-size: 0.78rem;
  font-weight: 600;
  cursor: pointer;
}
.spk:hover, .zh-btn:hover { background: #d2e4e8; }
.spk.active { background: var(--orange); color: #fff; border-color: var(--orange); }
.zh-btn.active { background: var(--deep); color: var(--paper); border-color: var(--deep); }
.para p.en { margin: 0; font-family: var(--serif); font-size: 1.07rem; line-height: 1.82; color: #16262a; }
.zh-trans {
  margin-top: 12px;
  padding: 10px 14px;
  background: #f3f7f8;
  border-left: 3px solid var(--teal);
  border-radius: 8px;
  font-size: 0.92rem;
  color: #274046;
}
.notes {
  display: flex;
  flex-direction: column;
  gap: 7px;
  margin-top: 12px;
  padding-top: 11px;
  border-top: 1px dashed #e3dccf;
}
.notes .note {
  display: block;
  font-size: 0.85rem;
  background: var(--paper);
  color: var(--ink);
  padding: 7px 11px;
  border-radius: 8px;
  border: 1px solid #e4dccd;
  line-height: 1.55;
}
.notes .note b { font-family: var(--serif); color: var(--deep); }

/* 03 Vocab table */
.table-wrap { width: 100%; overflow-x: auto; border: 1px solid var(--line); border-radius: 10px; }
table.vocab { width: 100%; border-collapse: collapse; min-width: 680px; font-size: 0.9rem; }
.vocab th { background: var(--deep); color: var(--paper); text-align: left; padding: 10px 12px; font-weight: 600; white-space: nowrap; }
.vocab td { padding: 10px 12px; border-bottom: 1px solid #ece5d8; vertical-align: top; }
.vocab tr:nth-child(even) td { background: #fbf8f2; }
.vocab tr:last-child td { border-bottom: none; }
.vw { font-family: var(--serif); font-weight: 700; color: var(--deep); white-space: nowrap; }
.ph { font-size: 0.82rem; color: var(--muted); white-space: nowrap; }
.pos { font-size: 0.82rem; color: var(--teal); font-weight: 600; white-space: nowrap; }
.ex { font-family: var(--serif); font-size: 0.88rem; color: #314449; line-height: 1.55; }

/* 04 FSW */
.fsw-intro { background: var(--paper); border-left: 4px solid var(--orange); padding: 11px 15px; border-radius: 8px; margin: 0 0 20px; font-size: 0.9rem; }
.fw { border: 1px solid var(--line); border-top: 4px solid var(--deep); border-radius: 12px; padding: 18px 20px; margin-bottom: 22px; background: #fff; }
.fw-head { display: flex; flex-wrap: wrap; align-items: baseline; gap: 10px; padding-bottom: 10px; margin-bottom: 14px; border-bottom: 1px solid #eae2d3; }
.fw-idx { display: inline-flex; align-items: center; justify-content: center; width: 26px; height: 26px; border-radius: 50%; background: var(--deep); color: var(--paper); font-size: 0.82rem; font-weight: 700; }
.fw-word { font-family: var(--serif); font-size: 1.45rem; font-weight: 700; color: var(--deep); }
.fw-phon { font-size: 0.88rem; color: var(--muted); }
.fw-pos { font-size: 0.84rem; font-weight: 700; color: var(--orange); }
.fw-brief { font-size: 0.94rem; }
.fw-step { margin-top: 16px; padding: 14px 16px; border-radius: 10px; background: #faf7f1; border: 1px solid #ebe3d4; }
.fw-step-title { margin: 0 0 10px; font-size: 0.95rem; font-weight: 700; color: var(--deep); display: flex; align-items: center; gap: 8px; }
.fw-step-tag { font-size: 0.74rem; padding: 2px 8px; border-radius: 999px; background: var(--deep); color: var(--paper); }

.morph-line { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; margin-bottom: 14px; font-size: 0.92rem; }
.k-pre, .k-rt, .k-suf { display: inline-flex; align-items: baseline; gap: 4px; padding: 3px 9px; border-radius: 6px; font-weight: 700; border: 1px solid transparent; }
.k-pre { color: var(--pre); background: var(--pre-bg); border-color: #dec8ae; }
.k-rt  { color: var(--rt);  background: var(--rt-bg);  border-color: #eabcbc; }
.k-suf { color: var(--suf); background: var(--suf-bg); border-color: #d6bee3; }
.morph-line small { font-weight: 400; opacity: 0.88; font-size: 0.8rem; }
.morph-plus { color: var(--muted); font-weight: 700; }

.wt { margin-top: 10px; padding: 14px 12px 12px; background: #fff; border: 1px dashed #d6cbb7; border-radius: 10px; }
.wt-root { max-width: 360px; margin: 0 auto; text-align: center; padding: 8px 14px; border-radius: 10px; background: var(--deep); color: var(--paper); font-size: 0.9rem; }
.wt-root strong { font-family: var(--serif); font-size: 1.04rem; color: #f6c278; margin-right: 6px; }
.wt-conn { width: 100%; height: 30px; display: block; }
.wt-cols { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 12px; }
.wt-b { display: flex; flex-direction: column; gap: 8px; background: var(--paper); border: 1px solid #e2dacb; border-top: 3px solid var(--teal); border-radius: 9px; padding: 10px; min-width: 0; }
.wt-b:nth-child(2) { border-top-color: var(--orange); }
.wt-b:nth-child(3) { border-top-color: var(--suf); }
.wt-b-label { font-size: 0.78rem; font-weight: 700; color: var(--deep); text-align: center; padding-bottom: 4px; border-bottom: 1px solid #e3dacb; }
.wt-card { background: #fff; border: 1px solid #dfd7c7; border-radius: 8px; padding: 8px 10px; font-size: 0.84rem; line-height: 1.45; overflow-wrap: anywhere; }
.wt-card.hi { background: var(--gold-bg); border: 2px solid var(--gold-bd); box-shadow: 0 3px 10px rgba(201, 138, 28, 0.16); }
.wt-card-top { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 4px; }
.wt-card-word { font-family: var(--serif); font-weight: 700; color: var(--deep); font-size: 0.92rem; }
.wt-badge { font-size: 0.68rem; font-weight: 700; padding: 1px 6px; border-radius: 999px; background: var(--gold); color: #fff; white-space: nowrap; }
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

.fw-step.fw-quiz { margin-top: 18px; background: var(--orange-soft); border: 1px solid #edc9b0; }
.fw-quiz ol { margin: 0 0 12px; padding-left: 20px; font-size: 0.93rem; }
.fw-quiz li + li { margin-top: 8px; }
.fw-quiz .q-en { font-family: var(--serif); }
.fw-quiz .q-hint { font-size: 0.82rem; color: #7e4b2c; margin-left: 6px; }
details.ans-box { background: #fff; border: 1px solid #e2d8c7; border-radius: 8px; padding: 10px 14px; }
details.ans-box summary { cursor: pointer; font-weight: 700; color: var(--deep); font-size: 0.9rem; }
details.ans-box ol { margin: 10px 0 0; padding-left: 20px; font-size: 0.88rem; }

/* 05 Hard sentences */
.hard { border: 1px solid #e2dacb; border-left: 4px solid var(--teal); border-radius: 10px; padding: 15px 18px; margin-bottom: 14px; background: #fff; }
.hard .orig { font-family: var(--serif); font-size: 1.03rem; line-height: 1.72; color: var(--deep); margin: 0 0 10px; }
.hard .hl { background: #fff4df; padding: 1px 4px; border-radius: 4px; }
.hard .backbone { font-size: 0.89rem; margin: 6px 0; }
.ls-label { font-weight: 700; color: var(--orange); margin-right: 4px; }
.hard .ls-notes { margin: 6px 0 8px; padding-left: 18px; font-size: 0.88rem; }
.hard .tr { background: var(--paper); padding: 8px 12px; border-radius: 8px; font-size: 0.92rem; margin: 0; }

/* 06 Gist */
.sum-list { list-style: none; padding: 0; margin: 0; counter-reset: sum; display: grid; gap: 10px; }
.sum-list li { counter-increment: sum; display: flex; gap: 12px; align-items: flex-start; background: var(--paper); padding: 12px 15px; border-radius: 10px; font-size: 0.94rem; }
.sum-list li::before { content: counter(sum); flex-shrink: 0; width: 24px; height: 24px; border-radius: 50%; background: var(--deep); color: var(--paper); display: inline-flex; align-items: center; justify-content: center; font-size: 0.8rem; font-weight: 700; margin-top: 2px; }

/* 07 Practice */
.sub-h { font-size: 1.02rem; color: var(--deep); margin: 20px 0 10px; padding-left: 10px; border-left: 4px solid var(--orange); }
.sub-h:first-of-type { margin-top: 4px; }
.blank-item { border: 1px solid #e3dacb; border-radius: 10px; padding: 12px 14px; margin-bottom: 10px; background: #fff; }
.blank-sent { font-family: var(--serif); font-size: 0.98rem; margin: 0 0 8px; }
.blank-input { width: min(210px, 100%); padding: 5px 10px; border: 1px solid #b9c8cc; border-radius: 7px; font-family: var(--serif); font-size: 0.96rem; color: var(--deep); background: #fafcfd; }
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
.writing-ta { width: 100%; min-height: 92px; padding: 10px 12px; border: 1px solid #c9c0af; border-radius: 8px; font-family: var(--serif); font-size: 0.96rem; resize: vertical; margin: 8px 0 10px; }
.writing-sample { display: none; margin-top: 10px; background: #fff; border-left: 4px solid var(--ok); padding: 10px 14px; border-radius: 8px; font-size: 0.9rem; }
.writing-sample.open { display: block; }

/* 08 Further */
.ext-links { display: flex; flex-wrap: wrap; gap: 10px; margin-bottom: 14px; }
.tip-list { margin: 0 0 14px; padding-left: 20px; font-size: 0.92rem; }
.tip-list li + li { margin-top: 6px; }
.tag-row { display: flex; flex-wrap: wrap; gap: 8px; }
.tag { font-size: 0.8rem; padding: 4px 11px; border-radius: 999px; background: var(--teal-soft); color: var(--deep); font-weight: 600; }

/* Pager */
.pager { max-width: 1020px; margin: 0 auto 38px; padding: 0 18px; display: grid; grid-template-columns: 1fr 1fr; gap: 14px; }
.pg { display: block; background: var(--card); border: 1px solid var(--line); border-radius: 12px; padding: 14px 18px; color: var(--deep); box-shadow: var(--shadow); font-weight: 600; font-size: 0.92rem; }
.pg:hover { border-color: var(--orange); text-decoration: none; }
.pg.disabled { opacity: 0.58; cursor: default; background: #f1ece2; }
.pg.next { text-align: right; }

.to-top { position: fixed; right: 18px; bottom: 20px; width: 42px; height: 42px; border-radius: 50%; border: none; background: var(--deep); color: var(--paper); font-size: 1.15rem; cursor: pointer; box-shadow: 0 6px 18px rgba(18, 48, 56, 0.28); opacity: 0; pointer-events: none; transition: opacity 0.2s, background 0.15s; }
.to-top.show { opacity: 1; pointer-events: auto; }
.to-top:hover { background: var(--orange); }
.site-foot { text-align: center; color: var(--muted); font-size: 0.8rem; padding: 0 18px 34px; }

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
  .pager { grid-template-columns: 1fr; }
  .pg.next { text-align: left; }
  .hintx { margin-left: 0; width: 100%; }
}
""".strip()


ISSUE_JS_TEMPLATE = r"""
(() => {
  const BLANKS = __BLANKS_JSON__;
  const DRAFT_KEY = "dep_writing_" + __ISSUE_KEY__;

  // Back to top
  const toTop = document.getElementById("toTopBtn");
  if (toTop) {
    window.addEventListener("scroll", () => {
      toTop.classList.toggle("show", window.scrollY > 360);
    }, { passive: true });
    toTop.addEventListener("click", () => {
      window.scrollTo({ top: 0, behavior: "smooth" });
    });
  }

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
        btn.textContent = "收起翻译";
      } else {
        target.setAttribute("hidden", "");
        btn.setAttribute("aria-expanded", "false");
        btn.classList.remove("active");
        btn.textContent = "中文翻译";
      }
    });
  });

  // Web Speech TTS
  const synth = window.speechSynthesis || null;
  const accentSel = document.getElementById("accent");
  const rateInput = document.getElementById("rate");
  const rateVal = document.getElementById("rateVal");
  const ttsHint = document.getElementById("ttsHint");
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
      rateVal.textContent = Number(rateInput.value).toFixed(2) + "×";
    });
  }

  document.querySelectorAll(".spk").forEach(btn => {
    btn.addEventListener("click", () => {
      const card = btn.closest(".para");
      const text = card ? card.querySelector("p.en").textContent : "";
      if (!synth) {
        if (ttsHint) ttsHint.textContent = "当前浏览器不支持系统朗读（speechSynthesis）";
        return;
      }
      const wasActive = activeBtn === btn;
      synth.cancel();
      clearSpeaking();
      if (wasActive) {
        if (ttsHint) ttsHint.textContent = "已停止朗读";
        return;
      }
      const utter = new SpeechSynthesisUtterance(text);
      const langPref = accentSel ? accentSel.value : "en-GB";
      utter.lang = langPref;
      const v = pickVoice(langPref);
      if (v) utter.voice = v;
      utter.rate = rateInput ? parseFloat(rateInput.value) : 0.9;
      utter.onend = () => { clearSpeaking(); if (ttsHint) ttsHint.textContent = "朗读完成"; };
      utter.onerror = () => { clearSpeaking(); if (ttsHint) ttsHint.textContent = "朗读中断，请再试一次"; };
      activeBtn = btn;
      activeCard = card;
      btn.classList.add("active");
      btn.textContent = "⏹ 停止";
      if (card) card.classList.add("speaking");
      if (ttsHint) ttsHint.textContent = "正在朗读（" + (langPref === "en-GB" ? "英音" : "美音") + "）…";
      synth.speak(utter);
    });
  });

  if (synth && "onvoiceschanged" in synth) {
    synth.onvoiceschanged = () => {};
  }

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
          ? "（常见近义替代：" + item.acceptable_alts.join(" / ") + "）" : "";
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
        '<p class="fsw-intro">从本期重点词表中精选 5 个构词能力最强的词根家族，按「构词树 → 词源 → 多义语境 → 辨析」四步打通记忆网。棕色前缀、红色词根、紫色后缀一眼拆解，金色卡片为本期核心词。</p>'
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
            f'<a class="pg next" href="{_esc(next_issue["filename"])}">'
            f'下一期 · 第 {next_issue["issue_num"]} 期《{_esc(next_issue["zh_title"])}》 →</a>'
        )
    return '<span class="pg next disabled">这是目前最新一期</span>'


def render_issue_html(
    issue_data: dict[str, Any],
    prev_issue: dict[str, Any] | None = None,
    next_issue: dict[str, Any] | None = None,
) -> str:
    """Render an offline single-file v2 issue HTML compatible with tools/build_site.py."""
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
    pre_qs = "".join(f"<li>{_esc(q)}</li>" for q in guide["pre_questions"])

    # 02 Reading
    para_cards = []
    for p_i, para in enumerate(issue_data["paragraphs"], 1):
        chunks = para.get("chunks") or []
        notes_html = "".join(
            f'<span class="note"><b>{_esc(ch["phrase"])}</b> {_esc(ch["meaning"])}（{_esc(ch["note"])}）</span>'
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
            f'<div class="zh-trans" id="zh-p{p_i}" hidden>{_esc(para["zh"])}</div>'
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
    for idx, s in enumerate(issue_data["long_sentences"], 1):
        notes_li = "".join(f"<li>{_esc(n)}</li>" for n in s["structure_notes"])
        ls_cards.append(
            '<div class="hard">'
            f'<p class="orig"><span class="hl">{_esc(s["en"])}</span></p>'
            f'<p class="backbone"><span class="ls-label">主干：</span>{_esc(s["backbone"])}</p>'
            f'<ul class="ls-notes">{notes_li}</ul>'
            f'<p class="tr"><span class="ls-label">译文：</span>{_esc(s["zh"])}</p>'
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

    # 08 Further
    ext = issue_data["extend"]
    primary_line = ""
    primary_btn = ""
    if issue_data.get("primary_source_url"):
        label = issue_data.get("primary_source_label") or "一手来源（论文 / 公告）"
        primary_line = f'原论文/官方稿：<b>{_esc(label)}</b><br>'
        primary_btn = (
            f'<a class="btn btn-soft" href="{_esc(issue_data["primary_source_url"])}" '
            f'target="_blank" rel="noopener">🔬 {_esc(label)}</a>'
        )
    tips_li = "".join(f"<li>{_esc(t)}</li>" for t in ext["shadowing_tips"])
    tags_html = "".join(f'<span class="tag"># {_esc(t)}</span>' for t in ext["culture_tags"])

    if prev_issue and prev_issue.get("filename"):
        prev_nav = (
            f'<a class="pg prev" href="{_esc(prev_issue["filename"])}">'
            f'← 上一期 · 第 {prev_issue["issue_num"]} 期《{_esc(prev_issue["zh_title"])}》</a>'
        )
    else:
        prev_nav = '<span class="pg prev disabled">← 已是最早一期</span>'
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
        <a href="#lead">01 导读</a>
        <a href="#reading">02 精读</a>
        <a href="#vocab">03 词汇</a>
        <a href="#fsw">04 四步法</a>
        <a href="#hard">05 长难句</a>
        <a href="#gist">06 总结</a>
        <a href="#practice">07 练习</a>
        <a href="#further">08 拓展</a>
      </nav>
    </div>
  </header>

  <section class="hero">
    <div class="hero-inner">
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
          {primary_line}本期精读：节选 {len(issue_data["paragraphs"])} 段（{selected_words} 词{ratio_str}）· 建议 15 分钟
        </div>
        <div class="hero-actions">
          <a class="btn-orig" href="{_esc(issue_data["source_url"])}" target="_blank" rel="noopener">阅读英文原文（{_esc(issue_data["source_name"])}） ↗</a>
          <a class="btn btn-ghost" href="#reading">开始精读</a>
        </div>
      </div>
      <div class="hero-art">{hero_svg}</div>
    </div>
  </section>

  <main class="wrap">
    <section class="block" id="lead">
      <div class="sec-head">
        <span class="sec-num">01</span>
        <h2 class="sec-title">中文导读</h2>
        <span class="sec-sub">读前建立背景与抓手</span>
      </div>
      <div class="guide-grid">
        <div class="guide-card"><h3>背景</h3><p>{_esc(guide["background"])}</p></div>
        <div class="guide-card"><h3>讲了什么</h3><p>{_esc(guide["what_it_says"])}</p></div>
        <div class="guide-card"><h3>为什么值得读</h3><p>{_esc(guide["why_read"])}</p></div>
      </div>
      <div class="pre-q">
        <h3>读前思考题</h3>
        <ol>{pre_qs}</ol>
      </div>
    </section>

    <section class="block" id="reading">
      <div class="sec-head">
        <span class="sec-num">02</span>
        <h2 class="sec-title">原文精读</h2>
        <span class="sec-sub">逐字节选 {len(issue_data["paragraphs"])} 段 · 含译文与语块精注</span>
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
        <span class="hintx" id="ttsHint">点段落按钮开始朗读，再点一次停止</span>
      </div>
      {"".join(para_cards)}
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
    </section>

    {fsw_html}

    <section class="block" id="hard">
      <div class="sec-head">
        <span class="sec-num">05</span>
        <h2 class="sec-title">长难句拆解</h2>
        <span class="sec-sub">集中精析 4 条逐字原句</span>
      </div>
      {"".join(ls_cards)}
    </section>

    <section class="block" id="gist">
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

    <section class="block" id="further">
      <div class="sec-head">
        <span class="sec-num">08</span>
        <h2 class="sec-title">拓展与跟读</h2>
        <span class="sec-sub">版权署名与训练建议</span>
      </div>
      <div class="ext-links">
        <a class="btn btn-primary" href="{_esc(issue_data["source_url"])}" target="_blank" rel="noopener">↗ 原文链接：{_esc(issue_data["source_name"])}</a>
        {primary_btn}
      </div>
      <ul class="tip-list">{tips_li}</ul>
      <div class="tag-row">{tags_html}</div>
    </section>
  </main>

  <nav class="pager" aria-label="期数导航">
    {prev_nav}
    <!-- NAV_NEXT:START -->{next_nav}<!-- NAV_NEXT:END -->
  </nav>

  <footer class="site-foot">
    <p>每日外刊精读 · 离线单文件版本 ｜ 仅节选核心段落做学习精读，版权归原作者与出版方所有。</p>
  </footer>
  <button type="button" class="to-top" id="toTopBtn" aria-label="回到顶部">↑</button>
  <script>{js_code}</script>
</body>
</html>
"""


def render_fallback_notice_html(date_str: str, reason: str, attempted_sources: list[str]) -> str:
    items = "".join(f"<li>{_esc(s)}</li>" for s in attempted_sources[:24]) or "<li>无可用抓取记录</li>"
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{_esc(date_str)} 今日未出稿说明 | 每日外刊精读</title>
  <style>
    body {{ margin:0; background:#f6f2e9; color:#1e2d31; font-family:"Microsoft YaHei",sans-serif; line-height:1.7; }}
    .box {{ max-width:760px; margin:48px auto; padding:28px; background:#fffdf9; border:1px solid #dcd4c4; border-top:5px solid #e0804c; border-radius:14px; }}
    h1 {{ font-family:Georgia,"Songti SC",serif; color:#123038; margin-top:0; }}
    a {{ color:#3f7d8c; font-weight:700; }}
    ul {{ font-size:0.9rem; color:#42555a; }}
  </style>
</head>
<body>
  <div class="box">
    <h1>{_esc(date_str)} 今日未出稿说明</h1>
    <p>今日未能抓到符合<strong>取证标准（文章页 + HTTP 200 + 正文 ≥ 600 词 + robots.txt 合规）</strong>的外刊原文。为保证站内每期可核对，系统<strong>绝不编造文章，也不消耗期号</strong>。</p>
    <p><strong>原因：</strong>{_esc(reason)}</p>
    <h3>本次尝试与拒绝记录</h3>
    <ul>{items}</ul>
    <p><strong>阅读建议：</strong>今日可先在往期归档里挑 1 篇复读跟读，重点回忆四步法词根树与 5 个填空搭配。</p>
    <p><a href="../index.html">← 返回每日外刊精读主页</a></p>
  </div>
</body>
</html>
"""


def patch_prev_issue_next_link(prev_html_path: Path, next_filename: str, next_issue_num: int, next_zh_title: str) -> bool:
    """Update the previous issue's next-issue nav block via marker comments (v2 or Issue #46 style)."""
    if not prev_html_path.exists():
        return False
    text = prev_html_path.read_text(encoding="utf-8")
    replacement = render_next_nav_html(
        {"filename": next_filename, "issue_num": next_issue_num, "zh_title": next_zh_title}
    )
    pattern = re.compile(r"<!-- NAV_NEXT:START -->.*?<!-- NAV_NEXT:END -->", re.DOTALL)
    if pattern.search(text):
        new_text = pattern.sub("<!-- NAV_NEXT:START -->" + replacement + "<!-- NAV_NEXT:END -->", text, count=1)
        prev_html_path.write_text(new_text, encoding="utf-8")
        return True
    # Support historical Issue #46 placeholder span inside <nav class="pager">
    old_span = '<span class="pg disabled">这是目前最新一期</span>'
    if old_span in text:
        prev_html_path.write_text(text.replace(old_span, replacement, 1), encoding="utf-8")
        return True
    return False
