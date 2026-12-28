"""OpenAI-compatible structured JSON generator with schema self-repair."""

from __future__ import annotations

import json
import os
import re
from typing import Any

from scripts.schema import validate_issue_data

SYSTEM_PROMPT = """你是「每日外刊精读」资深英语主编，专门为六级 / 考研水平（约 6000 词汇量）的中国学习者编撰高质量外刊精读课。

你只能基于提供的真实英文候选文章进行选题与精读加工，严格遵守以下规则：
1. 严禁编造原文不存在的事实、数据、链接或论文结论。
2. 严禁整篇搬运原文；只精选 4–5 个连贯的核心英文段落（总计约 320–500 英文词）做合理引用精读。
3. 难易度适中，优先生活类 > 科技类 > 兴趣类，避开近期已用过的话题。
4. 只输出严格合法的 JSON 对象，不要附加任何解释文字。

JSON 字段与教学规范（必须 100% 满足）：
{
  "issue_num": 整数（使用指定期号）,
  "date": "YYYY-MM-DD"（使用指定日期）,
  "category": "生活" | "科技" | "兴趣",
  "difficulty": "六级 / 考研",
  "en_title": "英文标题（忠实于所选原文）",
  "zh_title": "有吸引力的中文主标题",
  "short_zh_title": "4-10字中文短标题（用于文件名，无标点）",
  "summary_one_liner": "一句话简介（25-45字）",
  "source_name": "所选文章来源名称",
  "source_type": "机构稿" | "媒体稿"（必须与要求一致）,
  "source_url": "所选文章原文链接（原样复制）",
  "source_date": "原文发布日期 YYYY-MM-DD",
  "primary_source_url": "如正文提及一手论文/公告链接则填写，否则空字符串",
  "primary_source_label": "如填写了一手来源链接则写简洁名称，否则空字符串",
  "topics": ["2-5个用于后续去重的主题关键词"],
  "guide": {
    "background": "中文导读：文章背景（80-140字）",
    "what_it_says": "中文导读：核心讲了什么（100-160字）",
    "why_read": "中文导读：为什么值得读（70-120字）",
    "pre_questions": ["读前思考题1", "读前思考题2"]
  },
  "paragraphs": [
    {
      "en": "精选的核心英文段落（4-5段，每段忠实于原文合理引用，不加长难句注释框）",
      "gloss": [
        {"word": "生词", "pos": "n./v./adj.", "meaning": "精确中文释义"}
      ]  // 每段严格 2-3 个最影响理解的生词注释
    }
  ],
  "vocab": [
    // 严格 14-16 个六级/考研重点词
    {"word": "单词", "phonetic": "/音标/", "pos": "词性", "meaning": "中文释义", "example": "来自原文的简短英文例句"}
  ],
  "fsw": {
    "words": [
      // 从 vocab 中挑选严格 5 个词根最丰富、最能延伸词族的词
      {
        "word": "单词",
        "phonetic": "/音标/",
        "pos": "词性",
        "brief_meaning": "简洁中文义",
        "morphemes": [
          // prefix kind="pre", root kind="rt", suffix kind="suf"
          {"part": "re-", "kind": "pre", "meaning": "再次/回"}
        ],
        "tree": {
          "root": "词根（如 -solid-）",
          "root_meaning": "词根核心义",
          "branches": [
            // 严格 3 个分枝！3 个分枝合计恰好 1 张 card 的 is_core=true（即本期核心词），其余 false
            {
              "label": "分枝语义或词性标签",
              "cards": [
                {"word": "同根词", "pos": "词性", "meaning": "中文义", "breakdown": "拆解提示", "is_core": false}
              ]
            }
          ]
        },
        "etymology": {
          "anchor_words": ["1-2个初高中熟词搭桥"],
          "origin_story": "拉丁/希腊/法语源流与语义演变",
          "fun_fact": "一个有趣的文化或科学彩蛋"
        },
        "meanings": {
          "en_def": "简洁准确的英英释义",
          "senses": [
            // 3-4 个义项，从基本义延伸到抽象/学术义
            {
              "context": "语境标签",
              "meaning": "中文释义",
              "examples": [
                {"en": "英文例句", "zh": "中文译文"}
              ]
            }
          ]
        },
        "discrimination": {
          "synonyms": [
            // 2-3 个同义词
            {"word": "同义词", "diff": "语气/搭配/语域差异"}
          ],
          "antonyms": [
            // 2-3 个反义词
            {"word": "反义词", "meaning": "中文义"}
          ],
          "confusables": [
            // 1-2 个形近/易混词
            {"word": "易混词", "tip": "区分记忆技巧"}
          ]
        }
      }
    ],
    "quiz": [
      // 严格 5 题，恰好覆盖上述 5 个 FSW 词（用 ______ 表示空格）
      {"sentence": "包含 ______ 的英文句子", "answer": "准确词形", "hint": "首字母或词性提示", "explanation": "中文解析"}
    ]
  },
  "long_sentences": [
    // 严格 4 个来自选段的经典长难句
    {
      "en": "原句",
      "backbone": "句子主干",
      "structure_notes": ["语法拆解点1", "语法拆解点2"],
      "zh": "信达雅中文译文"
    }
  ],
  "summary": ["4-5 条精炼中文要点总结"],
  "practice": {
    "blanks": [
      // 严格 5 题，答案必须来自 vocab 且不得与 fsw.words 里的 5 个词重复！
      {
        "sentence": "包含 ______ 的英文句子",
        "answer": "本期目标词",
        "acceptable_alts": ["2-4个语法成立的常见近义替代词"],
        "hint": "词义或词性提示"
      }
    ],
    "qa": [
      // 严格 3 道理解问答
      {"question": "中文理解问题", "answer": "中文参考答案"}
    ],
    "writing": {
      "pattern_formula": "提炼自原文的可迁移句型公式",
      "pattern_note": "适用写作场景（考研/六级作文）",
      "prompt": "中文仿写题目要求",
      "sample_en": "高质量英文参考示例",
      "sample_zh": "参考示例中文翻译"
    }
  },
  "extend": {
    "shadowing_tips": ["2-4条针对本篇的跟读与语音建议"],
    "culture_tags": ["2-6个文化或学科背景标签"]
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
        f"请为第 {issue_num} 期（日期 {date_str}，稿源类型必须为「{source_type_zh}」）从下列真实候选外刊中精选 1 篇最适合六级/考研学习者的文章，并输出完整精读 JSON。",
    ]
    if recent_topics:
        parts.append(f"近期已覆盖话题（请优先避开）：{', '.join(recent_topics)}")
    parts.append("\n=== 候选文章列表 ===")
    for idx, c in enumerate(candidates, 1):
        parts.append(
            f"\n--- 候选 {idx} ---\n"
            f"标题: {c['title']}\n"
            f"来源: {c['source_name']} ({c['source_type_zh']})\n"
            f"发布日期: {c['published_date']}\n"
            f"分类参考: {c['category_hint']}\n"
            f"原文链接: {c['url']}\n"
            f"正文摘录:\n{c['excerpt_text']}\n"
        )
    parts.append("\n请直接输出严格合法的 JSON 对象，确保 fsw.words=5、每个 tree.branches=3、恰有 1 个 is_core=true、practice.blanks 的 5 个答案不与 fsw.words 重复。")
    return "\n".join(parts)


def generate_issue_json(
    candidates: list[dict[str, Any]],
    issue_num: int,
    date_str: str,
    source_type_zh: str,
    recent_topics: list[str],
    max_repairs: int = 2,
) -> dict[str, Any]:
    """Call OpenAI-compatible LLM and validate/repair output against schema."""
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
            "temperature": 0.4,
            "max_tokens": 8192,
        }
        # Prefer JSON mode when supported; gracefully fall back if endpoint rejects it
        try:
            resp = client.chat.completions.create(
                response_format={"type": "json_object"},
                **kwargs,
            )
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
                    "content": f"上一次输出不是合法 JSON（{exc}）。请只返回一个严格合法的 JSON 对象，不要 markdown 解释。",
                }
            )
            continue

        # Normalize forced metadata just in case
        data["issue_num"] = issue_num
        data["date"] = date_str
        data["source_type"] = source_type_zh

        errors = validate_issue_data(data)
        if not errors:
            return data

        last_errors = errors
        if attempt >= max_repairs:
            break
        err_bullet = "\n".join(f"- {e}" for e in errors[:20])
        messages.append({"role": "assistant", "content": json.dumps(data, ensure_ascii=False)})
        messages.append(
            {
                "role": "user",
                "content": (
                    f"你的 JSON 未通过校验，请精准修复以下全部问题后返回完整 JSON：\n{err_bullet}"
                ),
            }
        )

    raise ValueError("LLM output failed schema validation:\n" + "\n".join(last_errors))
