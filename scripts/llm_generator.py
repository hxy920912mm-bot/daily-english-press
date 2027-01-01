"""OpenAI-compatible 2-stage structured JSON generator v2 (prevents 8192-token truncation)."""

from __future__ import annotations

import json
import os
import re
from typing import Any

from scripts.schema import compute_verbatim_stats, count_words, validate_issue_data

STAGE_A_SYSTEM_PROMPT = """你是「每日外刊精读」资深主编，专为六级 / 考研水平（约 6000 词汇量）中国学习者编撰“可核对、逐字保真”的外刊精读课（第 1/2 步：选题、导读、精读、词表、长难句与习题）。

【铁律（违反任意一条会被校验脚本拒绝）】
1. 你只需选定 `candidate_index`（1-based）和 `selected_paragraphs`（4–5 个不重复的 1-based 段落序号），Python 脚本会把原文段落原封不动注入 `paragraphs[i].en`。
   - 选中 4–5 段总词数控制在 **260–450 词**，且 **占该文章 `body_words` 比例必须 ≤ 45%**。
2. **100% 逐字命中（硬闸门）**：
   - `vocab`（严格 **16 词**）的每条 `example`，必须**从选中段落逐字复制**短句/子句，禁止改写或造句！
   - 每段 `chunks`（严格 **3 条/段**）的 `phrase`，必须**从该段落自己的英文原文逐字复制**！
   - `long_sentences`（严格 **4 条**）的 `en`，必须**从选中段落逐字复制**完整句子！
3. `guide` 中出现的每个数字、百分比、日期、样本量，必须来自候选原文，严禁编造或出现 Demo/Sample/示例。
4. `fsw_words_list` 列出从 `vocab` 中选出的 **5 个**词根最丰富的单词（用于第 2 步生成词汇四步法）；`practice.blanks` 的 5 个答案必须来自 `vocab` 且**不得与 `fsw_words_list` 重复**。

本步只输出合法 JSON 对象（不要输出词汇四步法详情，保持精炼完整）：
{
  "candidate_index": 1,
  "selected_paragraphs": [1, 2, 4, 6, 8],
  "issue_num": 整数,
  "date": "YYYY-MM-DD",
  "category": "生活" | "科技" | "兴趣",
  "difficulty_stars": "★★★☆☆" | "★★★★☆" | "★★☆☆☆",
  "difficulty": "六级 / 考研",
  "en_title": "忠实于所选原文的英文标题",
  "zh_title": "简洁有力的中文主标题",
  "short_zh_title": "4-10字中文短标题（文件名用，无标点）",
  "summary_one_liner": "25-45字一句话导语",
  "source_name": "来源名称（原样复制候选 source_name）",
  "source_type": "机构稿" | "媒体稿",
  "source_url": "原文文章链接（原样复制候选 url）",
  "source_date": "原文发布日期 YYYY-MM-DD",
  "primary_source_url": "候选提供的一手论文/DOI 链接或空字符串",
  "primary_source_label": "一手来源名称或空字符串",
  "topics": ["3-5个主题关键词"],
  "guide": {
    "background": "中文导读·背景（90-160字）",
    "what_it_says": "中文导读·讲了什么（140-220字，含原文真实数据/方法/结果）",
    "why_read": "中文导读·为什么值得读（70-120字）",
    "pre_questions": ["读前思考题1", "读前思考题2"]
  },
  "paragraphs": [
    {
      "paragraph_no": 1,
      "zh": "该段完整流畅的中文翻译",
      "chunks": [
        {"phrase": "该段原话逐字子串", "meaning": "精确中文译义", "note": "生词义 + 语法/搭配点拨"}
      ]
    }
  ],
  "vocab": [
    {"word": "单词", "phonetic": "/音标/", "pos": "v./n./adj.", "meaning": "中文释义", "example": "选中段落的逐字短句/搭配"}
  ],
  "fsw_words_list": ["词1", "词2", "词3", "词4", "词5"],
  "long_sentences": [
    {
      "en": "选中段落的逐字完整长难句",
      "backbone": "主干提取",
      "structure_notes": ["① 句法点1", "② 句法点2", "③ 修饰/指代点3", "④ 朗读重音与停顿建议"],
      "zh": "信达雅中文译文"
    }
  ],
  "summary": ["4-5 条精炼中文核心总结"],
  "practice": {
    "blanks": [
      {"sentence": "包含 ______ 的英文句子", "answer": "目标词", "acceptable_alts": ["词1", "词2", "词3", "词4"], "hint": "中文提示"}
    ],
    "qa": [
      {"question": "中文理解问答1", "answer": "中文参考答案1"},
      {"question": "中文理解问答2", "answer": "中文参考答案2"},
      {"question": "中文理解问答3", "answer": "中文参考答案3"}
    ], // 严格 3 题
    "writing": {
      "pattern_formula": "提炼自原文的高分写作句型",
      "pattern_note": "适用场景",
      "prompt": "仿写题目",
      "sample_en": "参考英文示例",
      "sample_zh": "中文译文"
    }
  },
  "extend": {
    "shadowing_tips": ["3条具体可执行的跟读与语音建议"],
    "culture_tags": ["3-5个文化/学科背景标签"]
  }
}
"""

STAGE_B_SYSTEM_PROMPT = """你是「每日外刊精读」资深词汇学编辑，专门编撰「04 词汇四步法」（第 2/2 步：只生成指定 5 个词的构词树、词源、多义、辨析与 5 道随堂自测）。

【硬性要求】
- `words` 数组长度必须严格为 **5**，按传入的 5 个词顺序输出。
- 每个词的 `tree.branches` 必须严格为 **3 个分枝**，每个分枝 `cards` 1–2 张（简洁精准，避免啰嗦）；3 个分枝合计**恰好 1 张** card 的 `is_core` 为 `true`（即本期核心词本身），其余为 `false`。
- `morphemes` 中 `kind` 只能是 `"pre"` / `"rt"` / `"suf"`。
- `meanings.senses` 严格 **3 个义项**（或 3–4 个），每个义项 1 句高质量双语例句。
- `discrimination` 包含 2–3 个 `synonyms`、2–3 个 `antonyms`、1–2 个 `confusables`。
- `quiz` 严格 **5 题**（用 `______` 表示空格），恰好覆盖这 5 个核心词。
- 只输出严格合法的 JSON 对象，不要附加任何解释或 markdown 文字。

JSON 格式：
{
  "words": [
    {
      "word": "单词",
      "phonetic": "/音标/",
      "pos": "词性",
      "brief_meaning": "简洁中文义",
      "morphemes": [{"part": "re-", "kind": "pre", "meaning": "回/反向"}],
      "tree": {
        "root": "词根（如 -sist-）",
        "root_meaning": "核心含义",
        "branches": [
          {
            "label": "分枝语义标签",
            "cards": [
              {"word": "同根词", "pos": "词性", "meaning": "中文义", "breakdown": "拆解", "is_core": false}
            ]
          }
        ]
      },
      "etymology": {
        "anchor_words": ["1-2个初高中熟词"],
        "origin_story": "拉丁/希腊/法语源流与演变（60-120字）",
        "fun_fact": "真实的文化或科学彩蛋（40-90字）"
      },
      "meanings": {
        "en_def": "简洁英英释义",
        "senses": [
          {"context": "语境", "meaning": "中文义", "examples": [{"en": "英文例句", "zh": "中文译文"}]}
        ]
      },
      "discrimination": {
        "synonyms": [{"word": "同义词", "diff": "语气/搭配差异"}],
        "antonyms": [{"word": "反义词", "meaning": "中文义"}],
        "confusables": [{"word": "形近易混词", "tip": "区分技巧"}]
      }
    }
  ],
  "quiz": [
    {"sentence": "包含 ______ 的英文句子", "answer": "准确词形", "hint": "首字母+词义提示", "explanation": "词根解析"}
  ]
}
"""


def _extract_json_object(raw_text: str) -> dict[str, Any]:
    text = raw_text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
        text = re.sub(r"\s*```$", "", text)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end > start:
            return json.loads(text[start : end + 1])
        raise


def _call_json_chat(
    client: Any,
    model: str,
    messages: list[dict[str, str]],
    temperature: float,
    max_tokens: int,
    stage_label: str,
) -> tuple[str, str]:
    """Call OpenAI-compatible chat endpoint and return (content, finish_reason)."""
    kwargs: dict[str, Any] = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    try:
        resp = client.chat.completions.create(response_format={"type": "json_object"}, **kwargs)
    except Exception:
        resp = client.chat.completions.create(**kwargs)

    choice = resp.choices[0]
    raw = (choice.message.content or "").strip()
    finish_reason = str(getattr(choice, "finish_reason", "") or "")
    if finish_reason == "length":
        print(f"[WARN] {stage_label} hit output token limit (finish_reason=length, chars={len(raw)})")
    else:
        print(f"[INFO] {stage_label} finished ({finish_reason or 'ok'}, chars={len(raw)})")
    return raw, finish_reason


def _build_stage_a_user_prompt(
    candidates: list[dict[str, Any]],
    issue_num: int,
    date_str: str,
    source_type_zh: str,
    recent_topics: list[str],
) -> str:
    parts = [
        f"今天是 {date_str}。本期是第 {issue_num} 期，稿源类型必须为「{source_type_zh}」。",
        "请从以下已通过 HTTP 200 & 正文≥600 词取证的真实候选中精选 1 篇（优先：话题贴近生活/科技/有趣、有具体数字/研究发现、适合六级/考研）。",
    ]
    if recent_topics:
        parts.append(f"近期已覆盖话题（避开重复）：{', '.join(recent_topics[:18])}")

    for idx, c in enumerate(candidates, 1):
        parts.append(
            f"\n=== 候选 {idx} ===\n"
            f"标题: {c['title']}\n"
            f"来源: {c['source_name']}（{c['source_type_zh']}） | 发布: {c['published_date']}\n"
            f"链接: {c['url']}\n"
            f"一手来源: {c.get('primary_source_url', '')} ({c.get('primary_source_label', '')})\n"
            f"全文总词数 body_words: {c['body_words']}（最多引用 {int(c['body_words'] * 0.45)} 词，请选 4-5 段总计 260-450 词）\n"
            "带编号段落列表："
        )
        for p_no, p_txt in enumerate(c["paragraphs"][:22], 1):
            parts.append(f"[{p_no}] ({count_words(p_txt)}w) {p_txt}")

    parts.append(
        "\n务必记住：1) 只输出 Stage A JSON（不含 fsw 详情，仅给 fsw_words_list 5词）；"
        "2) vocab 给满 16 词，每条 example 从选中段落逐字复制；"
        "3) 每段 3 条 chunks 的 phrase 从该段逐字复制；"
        "4) 4 条 long_sentences.en 从选中段落逐字复制；"
        "5) 选中段落总词数 ÷ body_words ≤ 45%；"
        "6) practice.blanks 5 题答案不得与 fsw_words_list 重复。"
    )
    return "\n".join(parts)


def _bind_selected_paragraphs(
    data: dict[str, Any], candidates: list[dict[str, Any]]
) -> tuple[dict[str, Any] | None, list[str]]:
    """Deterministically inject exact verbatim source paragraphs into Stage A data."""
    errs: list[str] = []
    c_idx = data.get("candidate_index")
    if not isinstance(c_idx, int) or not (1 <= c_idx <= len(candidates)):
        return None, [f"candidate_index must be an integer between 1 and {len(candidates)} (got {c_idx!r})."]

    chosen = candidates[c_idx - 1]
    src_paras = chosen["paragraphs"]

    sel = data.get("selected_paragraphs")
    if not isinstance(sel, list) or not (4 <= len(sel) <= 5):
        return chosen, ["selected_paragraphs must be a list of 4-5 unique 1-based paragraph numbers."]
    if len(set(sel)) != len(sel) or not all(isinstance(x, int) and 1 <= x <= len(src_paras) for x in sel):
        return chosen, [f"selected_paragraphs must contain unique integers in 1..{len(src_paras)} (got {sel})."]

    data["source_name"] = chosen["source_name"]
    data["source_url"] = chosen["url"]
    data["source_date"] = chosen["published_date"]
    if not data.get("primary_source_url") and chosen.get("primary_source_url"):
        data["primary_source_url"] = chosen["primary_source_url"]
        data["primary_source_label"] = chosen.get("primary_source_label") or "论文 / 官方来源"

    paras_out = data.get("paragraphs")
    if not isinstance(paras_out, list) or len(paras_out) != len(sel):
        return chosen, [
            f"paragraphs length ({len(paras_out) if isinstance(paras_out, list) else 'invalid'}) "
            f"must match selected_paragraphs length ({len(sel)})."
        ]

    selected_words = 0
    for i, p_no in enumerate(sel):
        if not isinstance(paras_out[i], dict):
            errs.append(f"paragraphs[{i}] must be an object.")
            continue
        exact_text = src_paras[p_no - 1]
        paras_out[i]["paragraph_no"] = p_no
        paras_out[i]["en"] = exact_text
        selected_words += count_words(exact_text)

    data["selected_words"] = selected_words
    data["body_words"] = chosen["body_words"]
    data["quote_ratio"] = round(selected_words / chosen["body_words"], 4)
    return chosen, errs


def _validate_stage_a(data: dict[str, Any], body_words: int) -> list[str]:
    """Validate Stage A fields + 100% verbatim gates before invoking Stage B."""
    errs: list[str] = []
    fsw_list = data.get("fsw_words_list")
    if not isinstance(fsw_list, list) or len(fsw_list) != 5 or not all(isinstance(x, str) and x.strip() for x in fsw_list):
        errs.append("fsw_words_list must contain exactly 5 distinct non-empty word strings.")
        fsw_set: set[str] = set()
    elif len({x.strip().lower() for x in fsw_list}) != 5:
        errs.append("fsw_words_list must contain 5 distinct words.")
        fsw_set = {x.strip().lower() for x in fsw_list}
    else:
        fsw_set = {x.strip().lower() for x in fsw_list}

    selected_words = int(data.get("selected_words") or 0)
    if body_words < 600:
        errs.append(f"source body_words={body_words} < 600")
    if body_words > 0 and selected_words / body_words > 0.45:
        errs.append(f"quote_ratio={selected_words / body_words:.1%} ({selected_words}/{body_words}) exceeds 45.0%.")
    if selected_words < 240:
        errs.append(f"selected_words={selected_words} < 240; pick 4-5 richer paragraphs (target 350-450 words).")

    vocab = data.get("vocab")
    if not isinstance(vocab, list) or not (14 <= len(vocab) <= 16):
        errs.append("vocab must contain 14-16 items (target 16).")
    else:
        for i, v in enumerate(vocab):
            if not isinstance(v, dict) or not all(isinstance(v.get(k), str) and v[k].strip() for k in ("word", "phonetic", "pos", "meaning", "example")):
                errs.append(f"vocab[{i}] missing required string fields.")

    paras = data.get("paragraphs") or []
    for i, p in enumerate(paras):
        if not isinstance(p, dict):
            errs.append(f"paragraphs[{i}] must be an object.")
            continue
        if not isinstance(p.get("zh"), str) or not p["zh"].strip():
            errs.append(f"paragraphs[{i}].zh must be non-empty.")
        chunks = p.get("chunks")
        if not isinstance(chunks, list) or len(chunks) != 3:
            errs.append(f"paragraphs[{i}].chunks must contain exactly 3 items.")
        else:
            for j, ch in enumerate(chunks):
                if not isinstance(ch, dict) or not all(isinstance(ch.get(k), str) and ch[k].strip() for k in ("phrase", "meaning", "note")):
                    errs.append(f"paragraphs[{i}].chunks[{j}] missing phrase/meaning/note.")

    hard = data.get("long_sentences")
    if not isinstance(hard, list) or len(hard) != 4:
        errs.append("long_sentences must contain exactly 4 items.")

    blanks = (data.get("practice") or {}).get("blanks") if isinstance(data.get("practice"), dict) else None
    if not isinstance(blanks, list) or len(blanks) != 5:
        errs.append("practice.blanks must contain exactly 5 items.")
    else:
        for i, b in enumerate(blanks):
            ans = (b.get("answer") or "").strip().lower() if isinstance(b, dict) else ""
            if ans and ans in fsw_set:
                errs.append(f"practice.blanks[{i}].answer '{b['answer']}' overlaps with fsw_words_list.")
            alts = b.get("acceptable_alts") if isinstance(b, dict) else None
            if not isinstance(alts, list) or len(alts) < 3:
                errs.append(f"practice.blanks[{i}].acceptable_alts must contain at least 3 synonyms.")

    # Check ALL remaining Stage A fields (guide, summary, qa, writing, extend, etc.)
    # using a lightweight placeholder fsw so nothing slips past Stage A into final merge.
    placeholder_fsw = {
        "words": [
            {
                "word": w, "phonetic": "/x/", "pos": "v.", "brief_meaning": "x",
                "morphemes": [{"part": "x", "kind": "rt", "meaning": "x"}],
                "tree": {"root": "x", "root_meaning": "x", "branches": [
                    {"label": "b1", "cards": [{"word": w, "pos": "v.", "meaning": "x", "breakdown": "x", "is_core": True}]},
                    {"label": "b2", "cards": [{"word": "x", "pos": "v.", "meaning": "x", "breakdown": "x", "is_core": False}]},
                    {"label": "b3", "cards": [{"word": "y", "pos": "v.", "meaning": "x", "breakdown": "x", "is_core": False}]},
                ]},
                "etymology": {"anchor_words": ["x"], "origin_story": "x", "fun_fact": "x"},
                "meanings": {"en_def": "x", "senses": [
                    {"context": "c", "meaning": "m", "examples": [{"en": "e", "zh": "z"}]},
                    {"context": "c", "meaning": "m", "examples": [{"en": "e", "zh": "z"}]},
                    {"context": "c", "meaning": "m", "examples": [{"en": "e", "zh": "z"}]},
                ]},
                "discrimination": {
                    "synonyms": [{"word": "s1", "diff": "d"}, {"word": "s2", "diff": "d"}],
                    "antonyms": [{"word": "a1", "meaning": "m"}, {"word": "a2", "meaning": "m"}],
                    "confusables": [{"word": "c1", "tip": "t"}],
                },
            }
            for w in (fsw_list if len(fsw_set) == 5 else ["_p1", "_p2", "_p3", "_p4", "_p5"])
        ],
        "quiz": [{"sentence": "______", "answer": "x", "hint": "h", "explanation": "e"} for _ in range(5)],
    }
    if len(fsw_set) == 5:
        probe = {k: v for k, v in data.items() if k != "fsw_words_list"}
        probe["fsw"] = placeholder_fsw
        for e in validate_issue_data(probe, source_body_words=body_words, allow_demo=False):
            if e not in errs:
                errs.append(e)

    # Hard verbatim check during Stage A so we repair immediately before Stage B
    stats = compute_verbatim_stats(data)
    if stats["vocab_hit"] != stats["vocab_total"]:
        for miss in stats["vocab_misses"][:8]:
            errs.append(f"VERBATIM FAIL (vocab example not exact substring of selected paragraphs): {miss}")
    if stats["chunk_hit"] != stats["chunk_total"]:
        for miss in stats["chunk_misses"][:8]:
            errs.append(f"VERBATIM FAIL (chunk phrase not exact substring of its paragraph): {miss}")
    if stats["hard_hit"] != stats["hard_total"]:
        for miss in stats["hard_misses"][:4]:
            errs.append(f"VERBATIM FAIL (long sentence not exact substring of selected paragraphs): {miss}")

    return errs


def _validate_stage_b(fsw: dict[str, Any]) -> list[str]:
    """Validate only the fsw block (5 words × 3 branches × 1 core + 5 quiz)."""
    errs: list[str] = []
    if not isinstance(fsw, dict):
        return ["Stage B root must be an object with 'words' and 'quiz'."]
    words = fsw.get("words")
    if not isinstance(words, list) or len(words) != 5:
        errs.append(f"fsw.words must contain exactly 5 items (got {len(words) if isinstance(words, list) else 'invalid'}).")
    else:
        for i, w in enumerate(words):
            p = f"fsw.words[{i}]"
            if not isinstance(w, dict):
                errs.append(f"{p} must be an object.")
                continue
            for k in ("word", "phonetic", "pos", "brief_meaning"):
                if not isinstance(w.get(k), str) or not w[k].strip():
                    errs.append(f"{p}.{k} must be non-empty.")
            morphs = w.get("morphemes")
            if not isinstance(morphs, list) or not morphs:
                errs.append(f"{p}.morphemes must be a non-empty list.")
            else:
                for j, m in enumerate(morphs):
                    if not isinstance(m, dict) or m.get("kind") not in ("pre", "rt", "suf") or not m.get("part") or not m.get("meaning"):
                        errs.append(f"{p}.morphemes[{j}] invalid.")
            tree = w.get("tree")
            if not isinstance(tree, dict) or not tree.get("root") or not tree.get("root_meaning"):
                errs.append(f"{p}.tree missing root/root_meaning.")
            else:
                branches = tree.get("branches")
                if not isinstance(branches, list) or len(branches) != 3:
                    errs.append(f"{p}.tree.branches must have exactly 3 branches.")
                else:
                    core_cnt = 0
                    for b_i, b in enumerate(branches):
                        cards = b.get("cards") if isinstance(b, dict) else None
                        if not isinstance(b, dict) or not b.get("label") or not isinstance(cards, list) or not cards:
                            errs.append(f"{p}.tree.branches[{b_i}] invalid.")
                            continue
                        for c_i, c in enumerate(cards):
                            if not isinstance(c, dict) or not all(isinstance(c.get(k), str) and c[k].strip() for k in ("word", "pos", "meaning", "breakdown")) or not isinstance(c.get("is_core"), bool):
                                errs.append(f"{p}.tree.branches[{b_i}].cards[{c_i}] invalid.")
                            elif c.get("is_core"):
                                core_cnt += 1
                    if core_cnt != 1:
                        errs.append(f"{p}.tree must have exactly 1 is_core=true card (got {core_cnt}).")
            ety = w.get("etymology")
            if not isinstance(ety, dict) or not isinstance(ety.get("anchor_words"), list) or not ety["anchor_words"] or not ety.get("origin_story") or not ety.get("fun_fact"):
                errs.append(f"{p}.etymology invalid.")
            mn = w.get("meanings")
            if not isinstance(mn, dict) or not mn.get("en_def") or not isinstance(mn.get("senses"), list) or not (3 <= len(mn["senses"]) <= 4):
                errs.append(f"{p}.meanings must have en_def and 3-4 senses.")
            disc = w.get("discrimination")
            if not isinstance(disc, dict):
                errs.append(f"{p}.discrimination missing.")
            else:
                if not isinstance(disc.get("synonyms"), list) or not (2 <= len(disc["synonyms"]) <= 3):
                    errs.append(f"{p}.discrimination.synonyms must have 2-3 items.")
                if not isinstance(disc.get("antonyms"), list) or not (2 <= len(disc["antonyms"]) <= 3):
                    errs.append(f"{p}.discrimination.antonyms must have 2-3 items.")
                if not isinstance(disc.get("confusables"), list) or not (1 <= len(disc["confusables"]) <= 3):
                    errs.append(f"{p}.discrimination.confusables must have 1-3 items.")
    quiz = fsw.get("quiz")
    if not isinstance(quiz, list) or len(quiz) != 5:
        errs.append("fsw.quiz must contain exactly 5 items.")
    else:
        for i, q in enumerate(quiz):
            if not isinstance(q, dict) or not all(isinstance(q.get(k), str) and q[k].strip() for k in ("sentence", "answer", "hint", "explanation")):
                errs.append(f"fsw.quiz[{i}] missing sentence/answer/hint/explanation.")
    return errs


def _generate_stage_a(
    client: Any,
    model: str,
    candidates: list[dict[str, Any]],
    issue_num: int,
    date_str: str,
    source_type_zh: str,
    recent_topics: list[str],
    max_repairs: int = 3,
) -> tuple[dict[str, Any], dict[str, Any]]:
    messages: list[dict[str, str]] = [
        {"role": "system", "content": STAGE_A_SYSTEM_PROMPT},
        {
            "role": "user",
            "content": _build_stage_a_user_prompt(candidates, issue_num, date_str, source_type_zh, recent_topics),
        },
    ]
    last_errors: list[str] = []
    for attempt in range(max_repairs + 1):
        raw, finish = _call_json_chat(
            client, model, messages, temperature=0.25 if attempt == 0 else 0.12, max_tokens=7000, stage_label=f"StageA#{attempt+1}"
        )
        try:
            data = _extract_json_object(raw)
        except json.JSONDecodeError as exc:
            last_errors = [f"Stage A JSON parse error ({finish}): {exc}"]
            if attempt >= max_repairs:
                break
            messages.append({"role": "assistant", "content": raw[:2000]})
            messages.append({
                "role": "user",
                "content": f"上一次 JSON 未闭合或语法错误（{exc}，finish_reason={finish}）。请更简洁紧凑地只输出完整合法的 Stage A JSON。",
            })
            continue

        data["issue_num"] = issue_num
        data["date"] = date_str
        data["source_type"] = source_type_zh

        chosen, bind_errs = _bind_selected_paragraphs(data, candidates)
        val_errs = bind_errs if bind_errs else _validate_stage_a(data, chosen["body_words"])
        if not val_errs and chosen is not None:
            return data, chosen

        last_errors = val_errs
        if attempt >= max_repairs:
            break
        err_bullet = "\n".join(f"- {e}" for e in val_errs[:25])
        messages.append({"role": "assistant", "content": json.dumps(data, ensure_ascii=False)[:12000]})
        messages.append({
            "role": "user",
            "content": (
                "Stage A JSON 未通过硬门槛校验，请精准修复以下全部问题后返回完整 JSON：\n"
                f"{err_bullet}\n"
                "提醒：vocab.example、chunks.phrase、long_sentences.en 必须逐字复制自对应选中段落，一个词都不能改！"
            ),
        })

    raise ValueError("Stage A failed validation/verbatim gates:\n" + "\n".join(last_errors))


def _generate_stage_b(
    client: Any,
    model: str,
    stage_a: dict[str, Any],
    max_repairs: int = 3,
) -> dict[str, Any]:
    vocab_map = {v["word"].strip().lower(): v for v in stage_a.get("vocab", []) if isinstance(v, dict) and v.get("word")}
    target_words = []
    for w in stage_a["fsw_words_list"]:
        v = vocab_map.get(w.strip().lower(), {})
        target_words.append(
            f"- {w} | {v.get('phonetic', '')} | {v.get('pos', '')} | {v.get('meaning', '')} | 例句: {v.get('example', '')}"
        )
    user_prompt = (
        f"本期文章：{stage_a['zh_title']}（{stage_a['en_title']}）\n"
        "请为以下 5 个核心词生成完整的「词汇四步法」JSON（words=5，每词 tree.branches=3 且恰有 1 张 is_core=true，quiz=5 覆盖这 5 词）：\n"
        + "\n".join(target_words)
        + "\n请保持每条文案精炼扎实，直接输出严格合法的 JSON 对象。"
    )
    messages: list[dict[str, str]] = [
        {"role": "system", "content": STAGE_B_SYSTEM_PROMPT},
        {"role": "user", "content": user_prompt},
    ]
    last_errors: list[str] = []
    for attempt in range(max_repairs + 1):
        raw, finish = _call_json_chat(
            client, model, messages, temperature=0.3 if attempt == 0 else 0.15, max_tokens=7000, stage_label=f"StageB#{attempt+1}"
        )
        try:
            fsw = _extract_json_object(raw)
        except json.JSONDecodeError as exc:
            last_errors = [f"Stage B JSON parse error ({finish}): {exc}"]
            if attempt >= max_repairs:
                break
            messages.append({"role": "assistant", "content": raw[:2000]})
            messages.append({
                "role": "user",
                "content": f"上一次 Stage B JSON 解析失败（{exc}，finish_reason={finish}）。请缩短冗余描述，确保输出完整闭合的合法 JSON。",
            })
            continue

        val_errs = _validate_stage_b(fsw)
        if not val_errs:
            return fsw

        last_errors = val_errs
        if attempt >= max_repairs:
            break
        err_bullet = "\n".join(f"- {e}" for e in val_errs[:20])
        messages.append({"role": "assistant", "content": json.dumps(fsw, ensure_ascii=False)[:12000]})
        messages.append({
            "role": "user",
            "content": f"Stage B JSON 未通过校验，请修复以下全部问题后返回完整 JSON：\n{err_bullet}",
        })

    raise ValueError("Stage B (FSW) failed validation:\n" + "\n".join(last_errors))


def generate_issue_json(
    candidates: list[dict[str, Any]],
    issue_num: int,
    date_str: str,
    source_type_zh: str,
    recent_topics: list[str],
    max_repairs: int = 3,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Run 2-stage OpenAI-compatible generation and return (validated_issue_data, chosen_evidence)."""
    from openai import OpenAI

    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    base_url = os.getenv("OPENAI_BASE_URL", "https://api.deepseek.com/v1").strip()
    model = os.getenv("OPENAI_MODEL", "deepseek-chat").strip()
    if not api_key:
        raise RuntimeError("Missing OPENAI_API_KEY environment variable.")

    client = OpenAI(api_key=api_key, base_url=base_url)

    stage_a, chosen = _generate_stage_a(
        client, model, candidates, issue_num, date_str, source_type_zh, recent_topics, max_repairs=max_repairs
    )
    fsw = _generate_stage_b(client, model, stage_a, max_repairs=max_repairs)

    merged = {k: v for k, v in stage_a.items() if k != "fsw_words_list"}
    merged["fsw"] = fsw

    final_errs = validate_issue_data(merged, source_body_words=chosen["body_words"], allow_demo=False)
    if final_errs:
        raise ValueError("Merged Stage A+B failed final validation:\n" + "\n".join(final_errs))
    return merged, chosen
