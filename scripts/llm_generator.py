"""OpenAI-compatible 4-stage full-depth JSON generator v3 (matches Issue #46 benchmark depth)."""

from __future__ import annotations

import json
import os
import re
from typing import Any

from scripts.schema import compute_verbatim_stats, count_words, validate_fsw_word, validate_issue_data

STAGE_1_PROMPT = """你是「每日外刊精读」资深专栏主编，专为六级 / 考研水平（约 6000 词汇量）读者编撰标杆级外刊精读课（第 1/4 步：选题 + 专栏级中文导读 + 逐字精读 + 16 词词表）。

【写作标杆（对标第 46 期《你一坚持，AI 就改口》）】
- `guide` 不是 3 句话摘要！请写成**有画面、有故事感、有逻辑递进的专栏导读（总计 1,000–1,500 字）**：
  - `background`（250–380 字，分 2–3 个自然段，用 `\n\n` 分隔）：从读者日常经验或普遍误区切入，再自然引出这项报道/研究。
  - `what_it_says`（450–680 字，分 3–4 个自然段，用 `\n\n` 分隔）：按 **研究方法/前提 → 发现一 → 发现二 → 发现三/反转** 层次展开，关键数字、结论用 `**加粗**` 标出，且每个数字必须真实出自原文！
  - `why_read`（220–320 字，分 2 段）：点明对生活/认知的启发，并指出这篇外刊在英文写法上最值得六级/考研读者偷师的 2 个表达特征。
- `paragraphs` 必须与 `selected_paragraphs`（4–5 个不重复 1-based 序号）一一对应：
  - 总词数 **280–450 词**，且 **÷ body_words 必须 ≤ 45%**（不要超标）。
  - `zh`：流畅、像优质译者的中文翻译。
  - `chunks`：每段 **严格 3 条**，`phrase` 必须**逐字复制自该段原文**，`note` 必须既解释生词本义，又点明句法/搭配/写作意图（不要写“高频搭配”四字敷衍！）。
- `vocab`：**严格 16 词**。`meaning` 写出核心义与常见语境引申义；`example` 必须**从选中段落逐字复制**，一字不改！
- `fsw_words_list`：从 `vocab` 中选 **5 个**词根最丰富、最值得拆树延伸的单词。

只输出合法 JSON 对象：
{
  "candidate_index": 1,
  "selected_paragraphs": [1, 2, 4, 6, 8],
  "issue_num": 整数,
  "date": "YYYY-MM-DD",
  "category": "生活" | "科技" | "兴趣",
  "difficulty_stars": "★★★☆☆" | "★★★★☆" | "★★☆☆☆",
  "difficulty": "六级 / 考研",
  "en_title": "原文英文标题",
  "zh_title": "有张力的中文主标题",
  "short_zh_title": "4-10字中文短标题（文件名用，无标点）",
  "summary_one_liner": "30-50字一句话钩子导语",
  "source_name": "来源名称（原样复制候选 source_name）",
  "source_type": "机构稿" | "媒体稿",
  "source_url": "原文文章链接（原样复制候选 url）",
  "source_date": "YYYY-MM-DD",
  "primary_source_url": "候选一手论文/DOI 链接或空字符串",
  "primary_source_label": "一手来源名称或空字符串",
  "topics": ["3-5个主题关键词"],
  "guide": {
    "background": "250-380字专栏背景（支持 \\n\\n 分段和 **加粗**）",
    "what_it_says": "450-680字分层次核心解读（**方法/结果一/二/三**）",
    "why_read": "220-320字阅读价值与英文写法亮点",
    "pre_questions": ["有思考深度的读前问题1", "有思考深度的读前问题2"]
  },
  "paragraphs": [
    {
      "paragraph_no": 1,
      "zh": "完整自然的中文译文",
      "chunks": [
        {"phrase": "该段原话逐字子串", "meaning": "精确中文译义", "note": "逐词义 + 句法/搭配/语气精解"}
      ]
    }
  ],
  "vocab": [
    {"word": "单词", "phonetic": "/音标/", "pos": "v./n./adj.", "meaning": "精准多语境中文释义", "example": "选中段落逐字短句/搭配"}
  ],
  "fsw_words_list": ["词1", "词2", "词3", "词4", "词5"]
}
"""

STAGE_2_PROMPT = """你是「每日外刊精读」名师精讲编辑，负责编撰第 2/4 步：**名师长难句拆解 + 核心总结 + 高密度学以致用 + 深度拓展与跟读**。

【写作标杆（严禁干瘪模板腔，要像一位真名师把句子揉碎了讲人话！）】
1. `long_sentences`（严格 **4 条**）：
   - `en` 必须**从给定选中段落里逐字复制完整原句**，一个词都不能改！
   - `structure_notes` 写 **4–5 条**（每条 60–130 字，总计让整个 05 节达到 **2,400–3,600 字**）：
     - 必须讲清“**作者为什么这么写**”（如先扬后抑/对比锚点/限定范围）、“**代词指代前文哪一项**”、“**哪一处是六级/考研最容易误译的陷阱**”，最后一条必须写出**具体的朗读重音、语速快慢与气口停顿位置**！
2. `summary`（**5 条**）：每条开头用粗体结构标签（如 `**核心发现：**` `**研究方法：**` `**反直觉点：**` `**现实局限：**` `**可带走启发：**`），每条 60–110 字。
3. `practice`：
   - `blanks`（严格 **5 题**）：答案来自给定 `vocab` 但**严禁与 `fsw_words_list` 重复**！每题给 **5–7 个**语法与语境都成立的 `acceptable_alts`。
   - `qa`（严格 **3 题**）：每道参考答案 80–150 字，结合原文细节与数据作答，不要一两句敷衍。
   - `writing`：提炼原文最值得迁移的句型公式，除了 `sample_en`/`sample_zh`，还必须写 `craft_notes`（100–160 字拆解如何替换槽位、适合哪类六级/考研作文段落）。
4. `extend`（让整个 08 节达到 **1,100–1,800 字**）：
   - `source_context`：介绍来源刊物/研究机构的定位与报道特点（基于已知常识，不编造文章作者经历）。
   - `primary_study_note`：基于原文提及的研究/论文信息写一段导读提示（严禁编造原文未出现的 DOI 或作者细节；若原文未提论文则写“如何进一步核验报道数据”）。
   - `shadowing_tips`：**4 条**具体到段落编号（如 PARA 01 / PARA 03）、弱读/连读/数字读法与重音停顿的跟读训练指导。
   - `cultural_notes`：**2–3 张** `{title, body}` 知识/学科/文化背景延伸短文（每篇 150–260 字，帮助读者读懂外刊语境）。
   - `culture_tags`：4–6 个标签。

只输出合法 JSON 对象：
{
  "long_sentences": [
    {
      "en": "逐字复制的完整原句",
      "backbone": "精确主干提取",
      "structure_notes": [
        "① 结构切分与修辞意图……",
        "② 易错语法/指代辨析……",
        "③ 修饰成分与语义重心……",
        "④ 朗读节奏：哪里轻起、哪里重读、哪里停顿……"
      ],
      "zh": "信达雅中文译文"
    }
  ],
  "summary": ["**标签：**……"],
  "practice": {
    "blanks": [
      {"sentence": "包含 ______ 的自然英文句子", "answer": "目标词", "acceptable_alts": ["词1", "词2", "词3", "词4", "词5"], "hint": "词性与语境提示"}
    ],
    "qa": [
      {"question": "有深度的理解问答1", "answer": "80-150字有据参考答案1"},
      {"question": "有深度的理解问答2", "answer": "80-150字有据参考答案2"},
      {"question": "有深度的理解问答3", "answer": "80-150字有据参考答案3"}
    ],
    "writing": {
      "pattern_formula": "高分可迁移句型公式",
      "pattern_note": "适用作文题型",
      "prompt": "具体仿写要求",
      "sample_en": "地道英文参考示例",
      "sample_zh": "中文译文",
      "craft_notes": "100-160字仿写拆解与槽位替换技巧"
    }
  },
  "extend": {
    "source_context": "来源机构/媒体简介与阅读注意",
    "primary_study_note": "一手研究核验与延伸说明（严禁编造原文外数据）",
    "shadowing_tips": ["精准到段落的跟读建议1", "建议2", "建议3", "建议4"],
    "cultural_notes": [
      {"title": "延伸背景标题1", "body": "150-260字扎实科普或文化语境解读"},
      {"title": "延伸背景标题2", "body": "150-260字扎实科普或文化语境解读"}
    ],
    "culture_tags": ["标签1", "标签2", "标签3", "标签4"]
  }
}
"""

STAGE_3_PROMPT = """你是「每日外刊精读」顶尖词汇学编辑，专门打造**标杆级「04 词汇四步法」**（对标第 46 期 14,500 字词根百科深度）。

【硬性深度要求（本次只负责少数几个词，务必挖深写透！）】
- `morphemes`：`kind` 只能是 `"pre"` / `"rt"` / `"suf"`；再补一条 `morph_summary`（讲清“字面画面义 → 抽象引申路径”）。
- `tree`：严格 **3 个语义分枝**，每个分枝放 **2 张**（或 2–3 张）真正高频、对六级/考研有用的同根词卡（每词共 **6–8 张关联词卡**），3 个分枝合计**恰好 1 张** card 的 `is_core` 为 `true`（即本期核心词本身），其余为 `false`。
- `etymology`：`anchor_words` 给 1–2 个初高中熟词搭桥；`origin_story` 写 **100–170 字**拉丁/希腊/法语演变故事（像讲小故事一样清晰）；`fun_fact` 写 **70–120 字**真实有趣的文化、历史或科学彩蛋。
- `meanings`：简洁准确的 `en_def` + **3–4 个**递进语境（基本义 → 常见搭配 → 抽象/学术义），每个语境配 **1–2 句**地道实用的双语例句。
- `discrimination`：2–3 个 `synonyms`（讲清语气、搭配对象、真题语域差异）、2–3 个 `antonyms`、1–2 个 `confusables`（给出好记的形近/拼写区分口诀）。
- 若本次要求包含 `quiz`，则同时输出 **5 道**覆盖全部 5 个本期核心词的语境自测（`______` 表示空格），每道 `explanation` 写出词根拆解与语境线索。

只输出严格合法的 JSON 对象。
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
        print(f"[WARN] {stage_label} hit output limit (finish_reason=length, chars={len(raw)})")
    else:
        print(f"[INFO] {stage_label} finished ({finish_reason or 'ok'}, chars={len(raw)})")
    return raw, finish_reason


def _bind_selected_paragraphs(
    data: dict[str, Any], candidates: list[dict[str, Any]]
) -> tuple[dict[str, Any] | None, list[str]]:
    errs: list[str] = []
    c_idx = data.get("candidate_index")
    if not isinstance(c_idx, int) or not (1 <= c_idx <= len(candidates)):
        return None, [f"candidate_index must be 1..{len(candidates)} (got {c_idx!r})."]

    chosen = candidates[c_idx - 1]
    src_paras = chosen["paragraphs"]
    sel = data.get("selected_paragraphs")
    if not isinstance(sel, list) or not (4 <= len(sel) <= 5):
        return chosen, ["selected_paragraphs must contain 4-5 unique 1-based paragraph numbers."]
    if len(set(sel)) != len(sel) or not all(isinstance(x, int) and 1 <= x <= len(src_paras) for x in sel):
        return chosen, [f"selected_paragraphs must be unique ints in 1..{len(src_paras)} (got {sel})."]

    data["source_name"] = chosen["source_name"]
    data["source_url"] = chosen["url"]
    data["source_date"] = chosen["published_date"]
    if not data.get("primary_source_url") and chosen.get("primary_source_url"):
        data["primary_source_url"] = chosen["primary_source_url"]
        data["primary_source_label"] = chosen.get("primary_source_label") or "论文 / 官方来源"

    paras_out = data.get("paragraphs")
    if not isinstance(paras_out, list) or len(paras_out) != len(sel):
        return chosen, [f"paragraphs length must match selected_paragraphs length ({len(sel)})."]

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


def _validate_stage_1(data: dict[str, Any], body_words: int) -> list[str]:
    errs: list[str] = []
    fsw_list = data.get("fsw_words_list")
    if not isinstance(fsw_list, list) or len(fsw_list) != 5 or not all(isinstance(x, str) and x.strip() for x in fsw_list):
        errs.append("fsw_words_list must contain 5 non-empty word strings.")
    elif len({x.strip().lower() for x in fsw_list}) != 5:
        errs.append("fsw_words_list must contain 5 distinct words.")

    guide = data.get("guide")
    if not isinstance(guide, dict):
        errs.append("guide must be an object.")
    else:
        g_chars = 0
        for k in ("background", "what_it_says", "why_read"):
            val = guide.get(k)
            if not isinstance(val, str) or not val.strip():
                errs.append(f"guide.{k} must be non-empty.")
            else:
                g_chars += len(val.strip())
        if g_chars < 650:
            errs.append(f"guide total length {g_chars} < 650 chars; expand into rich column-grade prose (target 1000-1500 chars).")
        pq = guide.get("pre_questions")
        if not isinstance(pq, list) or len(pq) != 2 or not all(isinstance(x, str) and x.strip() for x in pq):
            errs.append("guide.pre_questions must have exactly 2 strings.")

    selected_words = int(data.get("selected_words") or 0)
    if body_words < 600:
        errs.append(f"source body_words={body_words} < 600.")
    if body_words > 0 and selected_words / body_words > 0.45:
        errs.append(f"quote_ratio={selected_words / body_words:.1%} ({selected_words}/{body_words}) exceeds 45.0%.")
    if selected_words < 240:
        errs.append(f"selected_words={selected_words} < 240; pick richer paragraphs (target 280-450 words).")

    vocab = data.get("vocab")
    if not isinstance(vocab, list) or len(vocab) != 16:
        errs.append(f"vocab must contain exactly 16 items (got {len(vocab) if isinstance(vocab, list) else 'invalid'}).")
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
        chs = p.get("chunks")
        if not isinstance(chs, list) or len(chs) != 3:
            errs.append(f"paragraphs[{i}].chunks must contain exactly 3 items.")
        else:
            for j, ch in enumerate(chs):
                if not isinstance(ch, dict) or not all(isinstance(ch.get(k), str) and ch[k].strip() for k in ("phrase", "meaning", "note")):
                    errs.append(f"paragraphs[{i}].chunks[{j}] missing phrase/meaning/note.")

    stats = compute_verbatim_stats({**data, "long_sentences": []})
    if stats["vocab_hit"] != stats["vocab_total"]:
        for miss in stats["vocab_misses"][:8]:
            errs.append(f"VERBATIM FAIL (vocab example not exact substring): {miss}")
    if stats["chunk_hit"] != stats["chunk_total"]:
        for miss in stats["chunk_misses"][:8]:
            errs.append(f"VERBATIM FAIL (chunk phrase not exact substring of paragraph): {miss}")
    return errs


def _generate_stage_1(
    client: Any, model: str, candidates: list[dict[str, Any]],
    issue_num: int, date_str: str, source_type_zh: str, recent_topics: list[str],
    max_repairs: int = 3,
) -> tuple[dict[str, Any], dict[str, Any]]:
    parts = [
        f"今天是 {date_str}。本期是第 {issue_num} 期，稿源类型必须为「{source_type_zh}」。",
        "请从以下已通过 HTTP 200 & 正文≥600 词取证的真实候选中精选 1 篇（优先：贴近生活/科技、有趣、有具体数字/研究发现）。",
    ]
    if recent_topics:
        parts.append(f"近期已覆盖话题（避免重复）：{', '.join(recent_topics[:18])}")
    for idx, c in enumerate(candidates, 1):
        parts.append(
            f"\n=== 候选 {idx} ===\n标题: {c['title']}\n来源: {c['source_name']}（{c['source_type_zh']}） | 发布: {c['published_date']}\n"
            f"链接: {c['url']}\n一手来源: {c.get('primary_source_url', '')} ({c.get('primary_source_label', '')})\n"
            f"全文总词数 body_words: {c['body_words']}（最多引用 {int(c['body_words'] * 0.45)} 词，选 4-5 段总计 280-450 词）\n带编号段落："
        )
        for p_no, p_txt in enumerate(c["paragraphs"][:24], 1):
            parts.append(f"[{p_no}] ({count_words(p_txt)}w) {p_txt}")

    messages = [
        {"role": "system", "content": STAGE_1_PROMPT},
        {"role": "user", "content": "\n".join(parts)},
    ]
    last_errors: list[str] = []
    for attempt in range(max_repairs + 1):
        raw, finish = _call_json_chat(
            client, model, messages, temperature=0.3 if attempt == 0 else 0.12, max_tokens=7200, stage_label=f"Stage1#{attempt+1}"
        )
        try:
            data = _extract_json_object(raw)
        except json.JSONDecodeError as exc:
            last_errors = [f"Stage 1 JSON parse error ({finish}): {exc}"]
            if attempt >= max_repairs:
                break
            messages.append({"role": "assistant", "content": raw[:2000]})
            messages.append({"role": "user", "content": f"JSON 解析失败（{exc}）。请输出完整闭合的合法 JSON。"})
            continue

        data["issue_num"] = issue_num
        data["date"] = date_str
        data["source_type"] = source_type_zh
        chosen, bind_errs = _bind_selected_paragraphs(data, candidates)
        val_errs = bind_errs if bind_errs else _validate_stage_1(data, chosen["body_words"])
        if not val_errs and chosen is not None:
            return data, chosen

        last_errors = val_errs
        if attempt >= max_repairs:
            break
        err_text = "\n".join(f"- {e}" for e in val_errs[:20])
        messages.append({"role": "assistant", "content": json.dumps(data, ensure_ascii=False)[:12000]})
        messages.append({"role": "user", "content": f"Stage 1 未通过校验，请修复以下全部问题并返回完整 JSON：\n{err_text}"})

    raise ValueError("Stage 1 failed:\n" + "\n".join(last_errors))


def _validate_stage_2(s2: dict[str, Any], stage_1: dict[str, Any]) -> list[str]:
    errs: list[str] = []
    if not isinstance(s2, dict):
        return ["Stage 2 root must be a JSON object."]
    fsw_set = {w.strip().lower() for w in stage_1.get("fsw_words_list", [])}
    hard = s2.get("long_sentences")
    if not isinstance(hard, list) or len(hard) != 4:
        errs.append("long_sentences must contain exactly 4 items.")
    else:
        for i, hs in enumerate(hard):
            if not isinstance(hs, dict) or not all(isinstance(hs.get(k), str) and hs[k].strip() for k in ("en", "backbone", "zh")):
                errs.append(f"long_sentences[{i}] missing en/backbone/zh.")
            sn = hs.get("structure_notes") if isinstance(hs, dict) else None
            if not isinstance(sn, list) or not (3 <= len(sn) <= 6) or not all(isinstance(x, str) and x.strip() for x in sn):
                errs.append(f"long_sentences[{i}].structure_notes must contain 3-6 rich points.")
    summ = s2.get("summary")
    if not isinstance(summ, list) or not (4 <= len(summ) <= 5) or not all(isinstance(x, str) and x.strip() for x in summ):
        errs.append("summary must contain 4-5 points.")
    prac = s2.get("practice")
    if not isinstance(prac, dict):
        errs.append("practice must be an object.")
    else:
        blanks = prac.get("blanks")
        if not isinstance(blanks, list) or len(blanks) != 5:
            errs.append("practice.blanks must contain exactly 5 items.")
        else:
            for i, b in enumerate(blanks):
                ans = (b.get("answer") or "").strip().lower() if isinstance(b, dict) else ""
                if ans and ans in fsw_set:
                    errs.append(f"practice.blanks[{i}].answer '{b['answer']}' overlaps with fsw_words_list.")
                alts = b.get("acceptable_alts") if isinstance(b, dict) else None
                if not isinstance(alts, list) or len(alts) < 3:
                    errs.append(f"practice.blanks[{i}].acceptable_alts must have >= 3 synonyms.")
        qa = prac.get("qa")
        if not isinstance(qa, list) or len(qa) != 3:
            errs.append("practice.qa must contain exactly 3 items.")
        wr = prac.get("writing")
        if not isinstance(wr, dict) or not all(isinstance(wr.get(k), str) and wr[k].strip() for k in ("pattern_formula", "pattern_note", "prompt", "sample_en", "sample_zh")):
            errs.append("practice.writing missing required fields.")
    ext = s2.get("extend")
    if not isinstance(ext, dict):
        errs.append("extend must be an object.")
    else:
        tips = ext.get("shadowing_tips")
        tags = ext.get("culture_tags")
        if not isinstance(tips, list) or not (3 <= len(tips) <= 6):
            errs.append("extend.shadowing_tips must contain 3-6 tips.")
        if not isinstance(tags, list) or not (2 <= len(tags) <= 8):
            errs.append("extend.culture_tags must contain 2-8 tags.")
        cn = ext.get("cultural_notes")
        if cn is not None and (not isinstance(cn, list) or any(not isinstance(x, dict) or not x.get("title") or not x.get("body") for x in cn)):
            errs.append("extend.cultural_notes must be list of {title, body}.")

    # Hard verbatim check on long sentences
    stats = compute_verbatim_stats({"paragraphs": stage_1["paragraphs"], "vocab": [], "long_sentences": hard or []})
    if stats["hard_hit"] != stats["hard_total"]:
        for miss in stats["hard_misses"][:4]:
            errs.append(f"VERBATIM FAIL (long sentence not exact substring of selected paragraphs): {miss}")
    return errs


def _generate_stage_2(
    client: Any, model: str, stage_1: dict[str, Any], max_repairs: int = 3
) -> dict[str, Any]:
    para_lines = "\n\n".join(
        f"[PARA {i:02d}] {p['en']}" for i, p in enumerate(stage_1["paragraphs"], 1)
    )
    vocab_lines = "\n".join(
        f"- {v['word']} ({v['pos']}): {v['meaning']}" for v in stage_1["vocab"]
    )
    user_prompt = (
        f"本期标题：{stage_1['zh_title']}（{stage_1['en_title']}）\n"
        f"来源：{stage_1['source_name']}（{stage_1['source_type']}）｜发布：{stage_1['source_date']}\n"
        f"一手来源：{stage_1.get('primary_source_label', '')} {stage_1.get('primary_source_url', '')}\n\n"
        f"=== 选中原文段落（long_sentences.en 必须逐字复制于此）===\n{para_lines}\n\n"
        f"=== 本期 16 词 ===\n{vocab_lines}\n\n"
        f"=== 禁用作填空答案的 5 个四步法词 ===\n{', '.join(stage_1['fsw_words_list'])}\n\n"
        "请按标杆深度输出 Stage 2 JSON（名师长难句 4 条、带标签总结 5 条、5 填空 + 3 深度问答 + 1 仿写含 craft_notes、深度拓展含 cultural_notes）。"
    )
    messages = [
        {"role": "system", "content": STAGE_2_PROMPT},
        {"role": "user", "content": user_prompt},
    ]
    last_errors: list[str] = []
    for attempt in range(max_repairs + 1):
        raw, finish = _call_json_chat(
            client, model, messages, temperature=0.35 if attempt == 0 else 0.15, max_tokens=7200, stage_label=f"Stage2#{attempt+1}"
        )
        try:
            s2 = _extract_json_object(raw)
        except json.JSONDecodeError as exc:
            last_errors = [f"Stage 2 JSON parse error ({finish}): {exc}"]
            if attempt >= max_repairs:
                break
            messages.append({"role": "assistant", "content": raw[:2000]})
            messages.append({"role": "user", "content": f"JSON 解析失败（{exc}）。请输出完整闭合的合法 JSON。"})
            continue

        val_errs = _validate_stage_2(s2, stage_1)
        if not val_errs:
            return s2
        last_errors = val_errs
        if attempt >= max_repairs:
            break
        err_text = "\n".join(f"- {e}" for e in val_errs[:20])
        messages.append({"role": "assistant", "content": json.dumps(s2, ensure_ascii=False)[:12000]})
        messages.append({"role": "user", "content": f"Stage 2 未通过校验，请修复以下全部问题并返回完整 JSON：\n{err_text}"})

    raise ValueError("Stage 2 failed:\n" + "\n".join(last_errors))


def _generate_fsw_batch(
    client: Any,
    model: str,
    stage_1: dict[str, Any],
    batch_words: list[str],
    include_quiz: bool,
    all_five_words: list[str],
    label: str,
    max_repairs: int = 3,
) -> dict[str, Any]:
    vocab_map = {v["word"].strip().lower(): v for v in stage_1["vocab"]}
    lines = []
    for w in batch_words:
        v = vocab_map.get(w.strip().lower(), {})
        lines.append(f"- {w} | {v.get('phonetic', '')} | {v.get('pos', '')} | {v.get('meaning', '')} | 例句: {v.get('example', '')}")

    quiz_clause = (
        f"\n同时输出 \"quiz\" 数组（严格 5 题，用 ______ 表示空格，恰好覆盖全部 5 个核心词：{', '.join(all_five_words)}，每题含 sentence / answer / hint / explanation）。"
        if include_quiz
        else "\n本次只需输出 {\"words\": [...]}，不要输出 quiz。"
    )
    user_prompt = (
        f"本期文章：{stage_1['zh_title']}（{stage_1['en_title']}）\n"
        f"请为以下 {len(batch_words)} 个核心词生成标杆级「词汇四步法」JSON（每词 3 分枝×2–3 词卡，恰 1 张 is_core=true；3–4 语境×1–2 双语例句；含 morph_summary 与详实词源彩蛋）：\n"
        + "\n".join(lines)
        + quiz_clause
        + "\n字段格式：{\"words\": [{word, phonetic, pos, brief_meaning, morph_summary, morphemes:[{part,kind,meaning}], tree:{root,root_meaning,branches:[{label,cards:[{word,pos,meaning,breakdown,is_core}]}]}, etymology:{anchor_words,origin_story,fun_fact}, meanings:{en_def,senses:[{context,meaning,examples:[{en,zh}]}]}, discrimination:{synonyms:[{word,diff}],antonyms:[{word,meaning}],confusables:[{word,tip}]}}]"
        + (", \"quiz\": [...]" if include_quiz else "")
        + "}"
    )
    messages = [
        {"role": "system", "content": STAGE_3_PROMPT},
        {"role": "user", "content": user_prompt},
    ]
    last_errors: list[str] = []
    for attempt in range(max_repairs + 1):
        raw, finish = _call_json_chat(
            client, model, messages, temperature=0.32 if attempt == 0 else 0.15, max_tokens=7200, stage_label=f"{label}#{attempt+1}"
        )
        try:
            obj = _extract_json_object(raw)
        except json.JSONDecodeError as exc:
            last_errors = [f"{label} JSON parse error ({finish}): {exc}"]
            if attempt >= max_repairs:
                break
            messages.append({"role": "assistant", "content": raw[:2000]})
            messages.append({"role": "user", "content": f"JSON 解析失败（{exc}）。请输出完整闭合的合法 JSON。"})
            continue

        errs: list[str] = []
        words = obj.get("words") if isinstance(obj, dict) else None
        if not isinstance(words, list) or len(words) != len(batch_words):
            errs.append(f"words length must be exactly {len(batch_words)} (got {len(words) if isinstance(words, list) else 'invalid'}).")
        else:
            for idx, w in enumerate(words):
                errs.extend(validate_fsw_word(w, f"words[{idx}]"))

        if include_quiz:
            qz = obj.get("quiz") if isinstance(obj, dict) else None
            if not isinstance(qz, list) or len(qz) != 5:
                errs.append("quiz must contain exactly 5 items.")
            else:
                for i, q in enumerate(qz):
                    if not isinstance(q, dict) or not all(isinstance(q.get(k), str) and q[k].strip() for k in ("sentence", "answer", "hint", "explanation")):
                        errs.append(f"quiz[{i}] missing sentence/answer/hint/explanation.")

        if not errs:
            return obj

        last_errors = errs
        if attempt >= max_repairs:
            break
        err_text = "\n".join(f"- {e}" for e in errs[:20])
        messages.append({"role": "assistant", "content": json.dumps(obj, ensure_ascii=False)[:12000]})
        messages.append({"role": "user", "content": f"{label} 未通过校验，请修复以下全部问题并返回完整 JSON：\n{err_text}"})

    raise ValueError(f"{label} failed:\n" + "\n".join(last_errors))


def generate_issue_json(
    candidates: list[dict[str, Any]],
    issue_num: int,
    date_str: str,
    source_type_zh: str,
    recent_topics: list[str],
    max_repairs: int = 3,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Run 4-stage full-depth OpenAI-compatible generation and validate end-to-end."""
    from openai import OpenAI

    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    base_url = os.getenv("OPENAI_BASE_URL", "https://api.deepseek.com/v1").strip()
    model = os.getenv("OPENAI_MODEL", "deepseek-chat").strip()
    if not api_key:
        raise RuntimeError("Missing OPENAI_API_KEY environment variable.")

    client = OpenAI(api_key=api_key, base_url=base_url)

    stage_1, chosen = _generate_stage_1(
        client, model, candidates, issue_num, date_str, source_type_zh, recent_topics, max_repairs=max_repairs
    )
    stage_2 = _generate_stage_2(client, model, stage_1, max_repairs=max_repairs)

    all_five = stage_1["fsw_words_list"]
    batch_a = _generate_fsw_batch(client, model, stage_1, all_five[:3], False, all_five, "Stage3a", max_repairs=max_repairs)
    batch_b = _generate_fsw_batch(client, model, stage_1, all_five[3:], True, all_five, "Stage3b", max_repairs=max_repairs)

    merged = {k: v for k, v in stage_1.items() if k != "fsw_words_list"}
    merged["long_sentences"] = stage_2["long_sentences"]
    merged["summary"] = stage_2["summary"]
    merged["practice"] = stage_2["practice"]
    merged["extend"] = stage_2["extend"]
    merged["fsw"] = {
        "words": list(batch_a["words"]) + list(batch_b["words"]),
        "quiz": list(batch_b["quiz"]),
    }

    final_errs = validate_issue_data(
        merged, source_body_words=chosen["body_words"], allow_demo=False, enforce_depth=True
    )
    if final_errs:
        raise ValueError("Merged 4-stage issue failed final validation:\n" + "\n".join(final_errs))
    return merged, chosen
