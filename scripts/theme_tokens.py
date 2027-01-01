"""Extract offline-safe Personal Design Studio tokens (editorial-notebook)."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
THEME_CSS_PATH = ROOT / "design-system" / "editorial-notebook.css"

OFFLINE_FONT_OVERRIDES = """
:root, [data-theme="editorial-notebook"] {
  --ds-font-heading: Georgia, "Songti SC", "STSong", "Noto Serif CJK SC", serif;
  --ds-font-sans: "Microsoft YaHei", "PingFang SC", "Hiragino Sans GB", "Noto Sans CJK SC", sans-serif;
  --ds-font-serif: Georgia, "Songti SC", "STSong", "Noto Serif CJK SC", serif;
  --ds-font-kai: "Kaiti SC", "STKaiti", "KaiTi", "Songti SC", Georgia, serif;
  --ds-font-mono: ui-monospace, SFMono-Regular, Menlo, Consolas, "Courier New", monospace;
}
""".strip()


def _extract_block(css_text: str, start_marker: str) -> str:
    idx = css_text.find(start_marker)
    if idx == -1:
        return ""
    brace_open = css_text.find("{", idx)
    if brace_open == -1:
        return ""
    depth = 0
    for i in range(brace_open, len(css_text)):
        ch = css_text[i]
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return css_text[idx : i + 1]
    return ""


def get_editorial_tokens_css(root_dir: Path = ROOT) -> str:
    """Return synced editorial-notebook CSS variables (light, dark, system-dark) + offline fonts."""
    css_path = root_dir / "design-system" / "editorial-notebook.css"
    if not css_path.exists():
        raise FileNotFoundError(f"Missing synced theme file: {css_path}")
    raw = css_path.read_text(encoding="utf-8")

    # Strip any @import or external URLs just in case (data: URIs are allowed & offline-safe)
    raw = re.sub(r"@import\s+[^;]+;", "", raw, flags=re.I)
    raw = re.sub(r"url\(\s*['\"]?https?://[^)]+\)", "none", raw, flags=re.I)

    blocks = [
        _extract_block(raw, ':root, [data-theme="editorial-notebook"]'),
        _extract_block(raw, '[data-theme="editorial-notebook"][data-mode="dark"], .dark'),
        _extract_block(raw, "@media (prefers-color-scheme: dark)"),
    ]
    joined = "\n".join(b for b in blocks if b)

    # Extra semantic tokens derived cleanly for reading UI (light/dark aware)
    reading_extras = """
:root, [data-theme="editorial-notebook"] {
  --dep-pre: #844e23;
  --dep-pre-bg: rgba(132, 78, 35, 0.09);
  --dep-pre-bd: rgba(132, 78, 35, 0.28);
  --dep-rt: #a83326;
  --dep-rt-bg: rgba(168, 51, 38, 0.09);
  --dep-rt-bd: rgba(168, 51, 38, 0.28);
  --dep-suf: #68427a;
  --dep-suf-bg: rgba(104, 66, 122, 0.09);
  --dep-suf-bd: rgba(104, 66, 122, 0.28);
  --dep-core-bg: rgba(212, 154, 42, 0.14);
  --dep-core-bd: #c68a1b;
  --dep-core-badge: #a87010;
  --dep-hl-bg: rgba(181, 72, 47, 0.10);
  --dep-chunk: #2B4C7E;
}
[data-theme="editorial-notebook"][data-mode="dark"], .dark {
  --dep-pre: #e6b385;
  --dep-pre-bg: rgba(230, 179, 133, 0.14);
  --dep-pre-bd: rgba(230, 179, 133, 0.35);
  --dep-rt: #f29a8f;
  --dep-rt-bg: rgba(242, 154, 143, 0.14);
  --dep-rt-bd: rgba(242, 154, 143, 0.35);
  --dep-suf: #d4b0e6;
  --dep-suf-bg: rgba(212, 176, 230, 0.14);
  --dep-suf-bd: rgba(212, 176, 230, 0.35);
  --dep-core-bg: rgba(244, 190, 82, 0.16);
  --dep-core-bd: #e5b34c;
  --dep-core-badge: #c98e1e;
  --dep-hl-bg: rgba(224, 122, 95, 0.18);
  --dep-chunk: #F0A58C;
}
@media (prefers-color-scheme: dark) {
  :root:not([data-mode="light"]) {
    --dep-pre: #e6b385;
    --dep-pre-bg: rgba(230, 179, 133, 0.14);
    --dep-pre-bd: rgba(230, 179, 133, 0.35);
    --dep-rt: #f29a8f;
    --dep-rt-bg: rgba(242, 154, 143, 0.14);
    --dep-rt-bd: rgba(242, 154, 143, 0.35);
    --dep-suf: #d4b0e6;
    --dep-suf-bg: rgba(212, 176, 230, 0.14);
    --dep-suf-bd: rgba(212, 176, 230, 0.35);
    --dep-core-bg: rgba(244, 190, 82, 0.16);
    --dep-core-bd: #e5b34c;
    --dep-core-badge: #c98e1e;
    --dep-hl-bg: rgba(224, 122, 95, 0.18);
    --dep-chunk: #F0A58C;
  }
}
""".strip()

    return "\n\n".join([joined, OFFLINE_FONT_OVERRIDES, reading_extras])
