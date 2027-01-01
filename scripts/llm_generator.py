"""OpenAI-compatible structured JSON generator v2 (Prompt v2 + verbatim binding + self-repair)."""

from __future__ import annotations

import json
import os
import re
from typing import Any

from scripts.schema import count_words, validate_issue_data

SYSTEM_PROMPT = """你是「每日外刊精读」资深主编，专为六级 / 考研水平（约 6000 词汇量）中国学习者制作“可核对、逐字保真”的高质量外刊精读课（质量对标《你一坚持，AI 就改口》标杆期）。

【铁律（违反任意一条会被校验脚本直接拒绝）】
1. **绝不编造与改写**：
   - 你只需选定 `candidate_index`（从 1 开始）和 `selected_paragraphs`（4–5 个不重复的段落序号，从 1 开始），Python 脚本会自动把对应原文段落原封不动注入 `paragraphs[i].en`。
   - 选中 4–5 段的总词数控制在 **260–450 词**，且 **占该文章 `body_words` 比例必须 ≤ 45%**（不要贪多）。
2. **100% 逐字命中（硬闸门）**：
   - `vocab`（要求 **16 个**词）的每一条 `example`，必须**从你选中的段落里逐字复制**一个短句或完整子句，禁止改写、删改中间词或自己造句！
   - 每段 `chunks`（每段**严格 3 条**，5 段共 15 条）的 `phrase`，必须**从该段落自己的英文原文里逐字复制**！
   - `long_sentences`（**严格 4 条**）的 `en`，必须**从你选中的段落里逐字复制**完整句子！
3. **事实与数字溯源**：中文导读（`guide`）里的每一个数字、百分比、日期、研究样本量，必须能指回候选原文，严禁编造或夸张；禁止出现任何 Demo / Sample / 示例字样。
4. **深度教学质量**：
   - 每段配完整自然的中文译文 `zh`（供用户点击“中文翻译”展开核对）。
   - 每条语块 `note` 要写出关键生词释义 + 句法/搭配点拨（如省略式状语、分词后置定语、固定介词搭配）。
   - 4 条长难句 `structure_notes` 按逻辑顺序写 3–5 条精辟拆解，最后一条必须包含**朗读重音与停顿提示**。
   - 5 个四步法核心词必须词根丰富、延伸自然（拉丁/希腊/法语源流 + 真实有趣的彩蛋），且 3 个同根词分枝合计恰有 1 张 `is_core: true`。
   - `practice.blanks` 5 题答案必须避开 `fsw.words` 的 5 个词，且每题提供 4–6 个语法与语境都成立的 `acceptable_alts`。

只输出一个严格合法的 JSON 对象，不要附加任何解释或 markdown 文字。

JSON 结构模板：
{
  "candidate_index": 1,
  "selected_paragraphs": [1, 2, 4, 6, 8],
  "issue_num": 整数,
  "date": "YYYY-MM-DD",
  "category": "生活" | "科技" | "兴趣",
  "difficulty_stars": "★★★☆☆" | "★★★★☆" | "★★☆☆☆",
  "difficulty": "六级 / 考研",
  "en_title": "忠实于所选原文的英文标题",
  "zh_title": "简洁有力的中文主标题（如：你一坚持，AI 就改口）",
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
    "background": "中文导读·背景（100-180字，贴近生活引出问题）",
    "what_it_says": "中文导读·讲了什么（150-240字，含原文真实数据/方法/结果）",
    "why_read": "中文导读·为什么值得读（80-140字，点明思考价值与英文写法亮点）",
    "pre_questions": ["读前思考题1", "读前思考题2"]
  },
  "paragraphs": [
    // 与 selected_paragraphs 一一对应、长度相等（4 或 5 项）
    {
      "paragraph_no": 1,
      "zh": "该段完整流畅的中文翻译",
      "chunks": [
        // 每段严格 3 条！phrase 必须是该段原话的逐字子串
        {"phrase": "逐字复制的英文语块/搭配", "meaning": "精确中文译义", "note": "生词义 + 语法/搭配点拨"}
      ]
    }
  ],
  "vocab": [
    // 严格 16 个词！example 必须是选中段落里的逐字子串
    {"word": "单词", "phonetic": "/音标/", "pos": "v./n./adj.", "meaning": "中文释义（含常见语境义）", "example": "逐字复制的原文短句/搭配"}
  ],
  "fsw": {
    "words": [
      // 从 vocab 挑 5 个词根最丰富的词
      {
        "word": "单词",
        "phonetic": "/音标/",
        "pos": "词性",
        "brief_meaning": "简洁中文义",
        "morphemes": [{"part": "re-", "kind": "pre", "meaning": "回/反向"}],
        "tree": {
          "root": "拉丁/希腊词根（如 sist- / st-）",
          "root_meaning": "核心含义与意象",
          "branches": [
            // 严格 3 个分枝！3 分枝合计恰有 1 张 card 的 is_core=true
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
          "origin_story": "拉丁/希腊/法语源流与演变",
          "fun_fact": "真实的文化或科学彩蛋"
        },
        "meanings": {
          "en_def": "英英释义",
          "senses": [
            // 3-4 个义项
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
      // 严格 5 题，用 ______ 表示空格，恰好覆盖上述 5 个 FSW 词
      {"sentence": "包含 ______ 的英文句子", "answer": "准确词形", "hint": "首字母+词义提示", "explanation": "词根解析"}
    ]
  },
  "long_sentences": [
    // 严格 4 条！en 必须是从选中段落逐字复制的完整原句
    {
      "en": "逐字复制的原文完整长难句",
      "backbone": "主干提取",
      "structure_notes": ["① 句法点1", "② 句法点2", "③ 修饰/指代点3", "④ 朗读重音与停顿建议"],
      "zh": "信达雅中文译文"
    }
  ],
  "summary": ["4-5 条精炼中文核心总结"],
  "practice": {
    "blanks": [
      // 严格 5 题，答案避开 fsw.words，每题 4-6 个 acceptable_alts
      {"sentence": "包含 ______ 的英文句子", "answer": "目标词", "acceptable_alts": ["词1", "词2", "词3", "词4"], "hint": "中文提示"}
    ],
    "qa": [{"question": "中文理解问答", "answer": "中文参考答案"}],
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


def _build_user_prompt(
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
        "\n务必记住：1) 只输出严格合法 JSON；2) `vocab` 给满 16 词，每条 `example` 从选中段落逐字复制；"
        "3) 每段 3 条 `chunks` 的 `phrase` 从该段逐字复制；4) 4 条 `long_sentences.en` 从选中段落逐字复制；"
        "5) 选中段落总词数 ÷ body_words ≤ 45%。"
    )
    return "\n".join(parts)


def _bind_selected_paragraphs(
    data: dict[str, Any], candidates: list[dict[str, Any]]
) -> tuple[dict[str, Any] | None, list[str]]:
    """Deterministically inject exact verbatim source paragraphs into data."""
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

    # Force authoritative metadata from fetched evidence (anti-hallucination!)
    data["source_name"] = chosen["source_name"]
    data["source_url"] = chosen["url"]
    data["source_date"] = chosen["published_date"]
    if not data.get("primary_source_url") and chosen.get("primary_source_url"):
        data["primary_source_url"] = chosen["primary_source_url"]
        data["primary_source_label"] = chosen.get("primary_source_label") or "论文 / 官方来源"

    paras_out = data.get("paragraphs")
    if not isinstance(paras_out, list) or len(paras_out) != len(sel):
        return chosen, [f"paragraphs length ({len(paras_out) if isinstance(paras_out, list) else 'invalid'}) must match selected_paragraphs length ({len(sel)})."]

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


def generate_issue_json(
    candidates: list[dict[str, Any]],
    issue_num: int,
    date_str: str,
    source_type_zh: str,
    recent_topics: list[str],
    max_repairs: int = 3,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Call OpenAI-compatible LLM, bind exact source paragraphs, and self-repair until 100% valid.

    Returns: (validated_issue_data, chosen_candidate_evidence)
    """
    from openai import OpenAI

    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    base_url = os.getenv("OPENAI_BASE_URL", "https://api.deepseek.com/v1").strip()
    model = os.getenv("OPENAI_MODEL", "deepseek-chat").strip()
    if not api_key:
        raise RuntimeError("Missing OPENAI_API_KEY environment variable.")

    client = OpenAI(api_key=api_key, base_url=base_url)

    messages: list[dict[str, str]] = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {
            "role": "user",
            "content": _build_user_prompt(candidates, issue_num, date_str, source_type_zh, recent_topics),
        },
    ]

    last_errors: list[str] = []
    for attempt in range(max_repairs + 1):
        kwargs: dict[str, Any] = {
            "model": model,
            "messages": messages,
            "temperature": 0.25 if attempt == 0 else 0.15,
            "max_tokens": 8192,
        }
        try:
            resp = client.chat.completions.create(response_format={"type": "json_object"}, **kwargs)
        except Exception:
            resp = client.chat.completions.create(**kwargs)

        raw = (resp.choices[0].message.content or "").strip()
        try:
            data = _extract_json_object(raw)
        except json.JSONDecodeError as exc:
            last_errors = [f"JSON parse error: {exc}"]
            if attempt >= max_repairs:
                break
            messages.append({"role": "assistant", "content": raw[:4000]})
            messages.append(
                {
                    "role": "user",
                    "content": f"上一次输出不是合法 JSON（{exc}）。请只输出一个严格合法的 JSON 对象，不要任何解释文字。",
                }
            )
            continue

        data["issue_num"] = issue_num
        data["date"] = date_str
        data["source_type"] = source_type_zh

        chosen, bind_errs = _bind_selected_paragraphs(data, candidates)
        if bind_errs:
            val_errs = bind_errs
        else:
            val_errs = validate_issue_data(
                data,
                source_body_words=chosen["body_words"] if chosen else None,
                allow_demo=False,
            )

        if not val_errs and chosen is not None:
            return data, chosen

        last_errors = val_errs
        if attempt >= max_repairs:
            break
        err_bullet = "\n".join(f"- {e}" for e in val_errs[:25])
        messages.append({"role": "assistant", "content": json.dumps(data, ensure_ascii=False)[:14000]})
        messages.append(
            {
                "role": "user",
                "content": (
                    "你的 JSON 未通过硬门槛校验（特别是逐字命中或引用占比），请精准修复以下全部问题后重新返回完整 JSON：\n"
                    f"{err_bullet}\n"
                    "提醒：vocab.example、chunks.phrase、long_sentences.en 必须逐字复制自对应选中段落，一个词都不能改！"
                ),
            }
        )

    raise ValueError("LLM output failed v2 validation/verbatim gates:\n" + "\n".join(last_errors))
