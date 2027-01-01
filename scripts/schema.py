"""Strict schema & verbatim-evidence validator for Daily English Press v2."""

from __future__ import annotations

import re
from typing import Any
from urllib.parse import urlparse

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
VALID_CATEGORIES = {"生活", "科技", "兴趣"}
VALID_SOURCE_TYPES = {"机构稿", "媒体稿"}
VALID_MORPHEME_KINDS = {"pre", "rt", "suf"}
DEMO_MARKERS_RE = re.compile(r"(demo\s+sample|\(demo\)|示例文章|样例数据)", re.IGNORECASE)
NON_ARTICLE_PATHS = re.compile(
    r"^/?($|(news|science|tech|health|life|index\.html?|home|rss|feed)/?$)",
    re.IGNORECASE,
)


def _is_nonempty_str(val: Any) -> bool:
    return isinstance(val, str) and bool(val.strip())


def _is_str_list(val: Any, min_len: int, max_len: int | None = None) -> bool:
    if not isinstance(val, list):
        return False
    if len(val) < min_len:
        return False
    if max_len is not None and len(val) > max_len:
        return False
    return all(_is_nonempty_str(item) for item in val)


def count_words(text: str) -> int:
    return len(re.findall(r"[A-Za-z0-9]+(?:['’-][A-Za-z0-9]+)*", text))


def normalize_for_verbatim(text: str) -> str:
    """Normalize smart quotes, dashes, and whitespace while keeping exact words."""
    t = text.replace("\u00a0", " ")
    t = t.replace("\u2018", "'").replace("\u2019", "'").replace("\u2032", "'")
    t = t.replace("\u201c", '"').replace("\u201d", '"')
    t = t.replace("\u2013", "-").replace("\u2014", "-").replace("\u2212", "-")
    t = re.sub(r"\s+", " ", t).strip()
    return t


def is_verbatim_substring(needle: str, haystack: str) -> bool:
    """Return True iff needle appears verbatim (word-for-word) inside haystack."""
    n = normalize_for_verbatim(needle).strip(" \"'.,;:")
    h = normalize_for_verbatim(haystack)
    if not n or len(n) < 3:
        return False
    return n in h


def sanitize_filename_part(text: str) -> str:
    """Keep Chinese/alphanumeric/hyphen chars safe for Windows & URLs."""
    cleaned = re.sub(r'[<>:"/\\|?*\s]+', "-", text.strip())
    cleaned = re.sub(r"-+", "-", cleaned).strip("-.")
    return cleaned or "每日精读"


def _is_article_url(url: str) -> bool:
    if not isinstance(url, str) or not re.match(r"^https?://", url, re.I):
        return False
    p = urlparse(url)
    if not p.netloc:
        return False
    if NON_ARTICLE_PATHS.match(p.path or "/"):
        return False
    return True


def compute_verbatim_stats(data: dict[str, Any]) -> dict[str, Any]:
    """Return exact numerator/denominator verbatim hit stats for verification reporting."""
    paras = data.get("paragraphs") or []
    combined = "\n".join(p.get("en", "") for p in paras if isinstance(p, dict))

    vocab = data.get("vocab") or []
    vocab_total = len(vocab)
    vocab_hit = 0
    vocab_misses: list[str] = []
    for v in vocab:
        ex = v.get("example", "") if isinstance(v, dict) else ""
        if is_verbatim_substring(ex, combined):
            vocab_hit += 1
        else:
            vocab_misses.append(f"{v.get('word', '?')}: {ex}")

    chunk_total = 0
    chunk_hit = 0
    chunk_misses: list[str] = []
    for idx, p in enumerate(paras, 1):
        if not isinstance(p, dict):
            continue
        p_en = p.get("en", "")
        chunks = p.get("chunks") or p.get("gloss") or []
        for ch in chunks:
            if not isinstance(ch, dict):
                continue
            chunk_total += 1
            phrase = ch.get("phrase") or ch.get("word") or ""
            if is_verbatim_substring(phrase, p_en):
                chunk_hit += 1
            else:
                chunk_misses.append(f"P{idx}: {phrase}")

    hard_list = data.get("long_sentences") or []
    hard_total = len(hard_list)
    hard_hit = 0
    hard_misses: list[str] = []
    for idx, hs in enumerate(hard_list, 1):
        en = hs.get("en", "") if isinstance(hs, dict) else ""
        if is_verbatim_substring(en, combined):
            hard_hit += 1
        else:
            hard_misses.append(f"S{idx}: {en[:80]}")

    return {
        "vocab_hit": vocab_hit,
        "vocab_total": vocab_total,
        "vocab_misses": vocab_misses,
        "chunk_hit": chunk_hit,
        "chunk_total": chunk_total,
        "chunk_misses": chunk_misses,
        "hard_hit": hard_hit,
        "hard_total": hard_total,
        "hard_misses": hard_misses,
    }


def validate_issue_data(
    data: dict[str, Any],
    source_body_words: int | None = None,
    allow_demo: bool = False,
) -> list[str]:
    """Validate structured issue JSON v2 and return a list of error strings."""
    errors: list[str] = []
    if not isinstance(data, dict):
        return ["Root JSON must be an object."]

    # --- Top-level metadata ---
    issue_num = data.get("issue_num")
    if not isinstance(issue_num, int) or isinstance(issue_num, bool) or issue_num < 1:
        errors.append("issue_num must be an integer >= 1.")

    date_str = data.get("date")
    if not _is_nonempty_str(date_str) or not DATE_RE.match(date_str):
        errors.append("date must be formatted as YYYY-MM-DD.")

    if data.get("category") not in VALID_CATEGORIES:
        errors.append(f"category must be one of {sorted(VALID_CATEGORIES)}.")

    for field in (
        "en_title",
        "zh_title",
        "short_zh_title",
        "summary_one_liner",
        "source_name",
        "source_url",
        "source_date",
    ):
        if not _is_nonempty_str(data.get(field)):
            errors.append(f"{field} must be a non-empty string.")

    if not allow_demo:
        if DEMO_MARKERS_RE.search(str(data.get("source_name", ""))) or DEMO_MARKERS_RE.search(
            str(data.get("zh_title", ""))
        ):
            errors.append("source_name/zh_title must NOT contain Demo/Sample/示例 markers.")
        if not _is_article_url(str(data.get("source_url", ""))):
            errors.append("source_url must be a specific article URL, not a domain homepage.")

    if data.get("source_type") not in VALID_SOURCE_TYPES:
        errors.append(f"source_type must be one of {sorted(VALID_SOURCE_TYPES)}.")

    for opt_field in ("primary_source_url", "primary_source_label", "difficulty_stars", "difficulty"):
        val = data.get(opt_field)
        if val is not None and not isinstance(val, str):
            errors.append(f"{opt_field} must be a string if provided.")

    if not _is_str_list(data.get("topics"), 2, 6):
        errors.append("topics must be a list of 2-6 non-empty strings.")

    # --- 01 guide ---
    guide = data.get("guide")
    if not isinstance(guide, dict):
        errors.append("guide must be an object.")
    else:
        for field in ("background", "what_it_says", "why_read"):
            if not _is_nonempty_str(guide.get(field)):
                errors.append(f"guide.{field} must be a non-empty string.")
        if not _is_str_list(guide.get("pre_questions"), 2, 2):
            errors.append("guide.pre_questions must be a list of exactly 2 strings.")

    # --- 02 paragraphs (4-5 verbatim paragraphs + zh translation + 3 verbatim chunks each) ---
    paragraphs = data.get("paragraphs")
    selected_words = 0
    if not isinstance(paragraphs, list) or not (4 <= len(paragraphs) <= 5):
        errors.append("paragraphs must contain 4-5 items.")
    else:
        for i, para in enumerate(paragraphs):
            prefix = f"paragraphs[{i}]"
            if not isinstance(para, dict):
                errors.append(f"{prefix} must be an object.")
                continue
            if not _is_nonempty_str(para.get("en")):
                errors.append(f"{prefix}.en must be a non-empty string.")
            else:
                selected_words += count_words(para["en"])
            if not _is_nonempty_str(para.get("zh")):
                errors.append(f"{prefix}.zh (full paragraph Chinese translation) must be non-empty.")

            chunks = para.get("chunks")
            if not isinstance(chunks, list) or len(chunks) != 3:
                errors.append(f"{prefix}.chunks must contain exactly 3 verbatim phrase notes.")
            else:
                for j, ch in enumerate(chunks):
                    if not isinstance(ch, dict):
                        errors.append(f"{prefix}.chunks[{j}] must be an object.")
                        continue
                    for cf in ("phrase", "meaning", "note"):
                        if not _is_nonempty_str(ch.get(cf)):
                            errors.append(f"{prefix}.chunks[{j}].{cf} must be non-empty.")

    # --- Quote ratio hard gate (<= 45%) ---
    if source_body_words is not None and source_body_words > 0:
        ratio = selected_words / source_body_words
        if source_body_words < 600:
            errors.append(f"source body_words={source_body_words} is below minimum 600 words.")
        if ratio > 0.45:
            errors.append(
                f"quote_ratio={ratio:.1%} ({selected_words}/{source_body_words}) exceeds hard limit 45.0%."
            )
        if selected_words < 240:
            errors.append(
                f"selected_words={selected_words} is too short; select 4-5 richer paragraphs (target 350-450 words)."
            )

    # --- 03 vocab (target 16, accept 14-16) ---
    vocab = data.get("vocab")
    if not isinstance(vocab, list) or not (14 <= len(vocab) <= 16):
        errors.append("vocab must contain 14-16 items (target 16).")
    else:
        for i, item in enumerate(vocab):
            prefix = f"vocab[{i}]"
            if not isinstance(item, dict):
                errors.append(f"{prefix} must be an object.")
                continue
            for vf in ("word", "phonetic", "pos", "meaning", "example"):
                if not _is_nonempty_str(item.get(vf)):
                    errors.append(f"{prefix}.{vf} must be a non-empty string.")

    # --- 04 fsw (词汇四步法: 5 words × 3 branches) ---
    fsw = data.get("fsw")
    fsw_word_set: set[str] = set()
    if not isinstance(fsw, dict):
        errors.append("fsw must be an object.")
    else:
        words = fsw.get("words")
        if not isinstance(words, list) or len(words) != 5:
            errors.append("fsw.words must contain exactly 5 items.")
        else:
            for i, w in enumerate(words):
                prefix = f"fsw.words[{i}]"
                if not isinstance(w, dict):
                    errors.append(f"{prefix} must be an object.")
                    continue
                for wf in ("word", "phonetic", "pos", "brief_meaning"):
                    if not _is_nonempty_str(w.get(wf)):
                        errors.append(f"{prefix}.{wf} must be a non-empty string.")
                if _is_nonempty_str(w.get("word")):
                    fsw_word_set.add(w["word"].strip().lower())

                morphemes = w.get("morphemes")
                if not isinstance(morphemes, list) or len(morphemes) < 1:
                    errors.append(f"{prefix}.morphemes must be a non-empty list.")
                else:
                    for j, m in enumerate(morphemes):
                        if not isinstance(m, dict):
                            errors.append(f"{prefix}.morphemes[{j}] must be an object.")
                            continue
                        if not _is_nonempty_str(m.get("part")):
                            errors.append(f"{prefix}.morphemes[{j}].part must be non-empty.")
                        if m.get("kind") not in VALID_MORPHEME_KINDS:
                            errors.append(
                                f"{prefix}.morphemes[{j}].kind must be one of {sorted(VALID_MORPHEME_KINDS)}."
                            )
                        if not _is_nonempty_str(m.get("meaning")):
                            errors.append(f"{prefix}.morphemes[{j}].meaning must be non-empty.")

                tree = w.get("tree")
                if not isinstance(tree, dict):
                    errors.append(f"{prefix}.tree must be an object.")
                else:
                    if not _is_nonempty_str(tree.get("root")):
                        errors.append(f"{prefix}.tree.root must be a non-empty string.")
                    if not _is_nonempty_str(tree.get("root_meaning")):
                        errors.append(f"{prefix}.tree.root_meaning must be a non-empty string.")
                    branches = tree.get("branches")
                    if not isinstance(branches, list) or len(branches) != 3:
                        errors.append(f"{prefix}.tree.branches must contain exactly 3 items.")
                    else:
                        core_count = 0
                        for b_idx, branch in enumerate(branches):
                            b_prefix = f"{prefix}.tree.branches[{b_idx}]"
                            if not isinstance(branch, dict):
                                errors.append(f"{b_prefix} must be an object.")
                                continue
                            if not _is_nonempty_str(branch.get("label")):
                                errors.append(f"{b_prefix}.label must be non-empty.")
                            cards = branch.get("cards")
                            if not isinstance(cards, list) or len(cards) < 1:
                                errors.append(f"{b_prefix}.cards must contain at least 1 card.")
                                continue
                            for c_idx, card in enumerate(cards):
                                c_prefix = f"{b_prefix}.cards[{c_idx}]"
                                if not isinstance(card, dict):
                                    errors.append(f"{c_prefix} must be an object.")
                                    continue
                                for cf in ("word", "pos", "meaning", "breakdown"):
                                    if not _is_nonempty_str(card.get(cf)):
                                        errors.append(f"{c_prefix}.{cf} must be non-empty.")
                                if not isinstance(card.get("is_core"), bool):
                                    errors.append(f"{c_prefix}.is_core must be a boolean.")
                                elif card.get("is_core"):
                                    core_count += 1
                        if core_count != 1:
                            errors.append(
                                f"{prefix}.tree must have exactly 1 card with is_core=true (found {core_count})."
                            )

                ety = w.get("etymology")
                if not isinstance(ety, dict):
                    errors.append(f"{prefix}.etymology must be an object.")
                else:
                    if not _is_str_list(ety.get("anchor_words"), 1, 3):
                        errors.append(f"{prefix}.etymology.anchor_words must contain 1-3 strings.")
                    if not _is_nonempty_str(ety.get("origin_story")):
                        errors.append(f"{prefix}.etymology.origin_story must be non-empty.")
                    if not _is_nonempty_str(ety.get("fun_fact")):
                        errors.append(f"{prefix}.etymology.fun_fact must be non-empty.")

                meanings = w.get("meanings")
                if not isinstance(meanings, dict):
                    errors.append(f"{prefix}.meanings must be an object.")
                else:
                    if not _is_nonempty_str(meanings.get("en_def")):
                        errors.append(f"{prefix}.meanings.en_def must be non-empty.")
                    senses = meanings.get("senses")
                    if not isinstance(senses, list) or not (3 <= len(senses) <= 4):
                        errors.append(f"{prefix}.meanings.senses must contain 3-4 items.")
                    else:
                        for s_idx, sense in enumerate(senses):
                            s_prefix = f"{prefix}.meanings.senses[{s_idx}]"
                            if not isinstance(sense, dict):
                                errors.append(f"{s_prefix} must be an object.")
                                continue
                            for sf in ("context", "meaning"):
                                if not _is_nonempty_str(sense.get(sf)):
                                    errors.append(f"{s_prefix}.{sf} must be non-empty.")
                            examples = sense.get("examples")
                            if not isinstance(examples, list) or not (1 <= len(examples) <= 2):
                                errors.append(f"{s_prefix}.examples must contain 1-2 items.")
                            else:
                                for e_idx, ex in enumerate(examples):
                                    if not isinstance(ex, dict):
                                        errors.append(f"{s_prefix}.examples[{e_idx}] must be an object.")
                                        continue
                                    for ef in ("en", "zh"):
                                        if not _is_nonempty_str(ex.get(ef)):
                                            errors.append(f"{s_prefix}.examples[{e_idx}].{ef} must be non-empty.")

                disc = w.get("discrimination")
                if not isinstance(disc, dict):
                    errors.append(f"{prefix}.discrimination must be an object.")
                else:
                    syns = disc.get("synonyms")
                    if not isinstance(syns, list) or not (2 <= len(syns) <= 3):
                        errors.append(f"{prefix}.discrimination.synonyms must contain 2-3 items.")
                    else:
                        for s_idx, item in enumerate(syns):
                            if not isinstance(item, dict) or not _is_nonempty_str(item.get("word")) or not _is_nonempty_str(item.get("diff")):
                                errors.append(f"{prefix}.discrimination.synonyms[{s_idx}] requires word and diff.")

                    ants = disc.get("antonyms")
                    if not isinstance(ants, list) or not (2 <= len(ants) <= 3):
                        errors.append(f"{prefix}.discrimination.antonyms must contain 2-3 items.")
                    else:
                        for a_idx, item in enumerate(ants):
                            if not isinstance(item, dict) or not _is_nonempty_str(item.get("word")) or not _is_nonempty_str(item.get("meaning")):
                                errors.append(f"{prefix}.discrimination.antonyms[{a_idx}] requires word and meaning.")

                    confs = disc.get("confusables")
                    if not isinstance(confs, list) or not (1 <= len(confs) <= 3):
                        errors.append(f"{prefix}.discrimination.confusables must contain 1-3 items.")
                    else:
                        for c_idx, item in enumerate(confs):
                            if not isinstance(item, dict) or not _is_nonempty_str(item.get("word")) or not _is_nonempty_str(item.get("tip")):
                                errors.append(f"{prefix}.discrimination.confusables[{c_idx}] requires word and tip.")

        quiz = fsw.get("quiz")
        if not isinstance(quiz, list) or len(quiz) != 5:
            errors.append("fsw.quiz must contain exactly 5 items.")
        else:
            for i, q in enumerate(quiz):
                prefix = f"fsw.quiz[{i}]"
                if not isinstance(q, dict):
                    errors.append(f"{prefix} must be an object.")
                    continue
                for qf in ("sentence", "answer", "hint", "explanation"):
                    if not _is_nonempty_str(q.get(qf)):
                        errors.append(f"{prefix}.{qf} must be non-empty.")

    # --- 05 long_sentences ---
    long_sentences = data.get("long_sentences")
    if not isinstance(long_sentences, list) or len(long_sentences) != 4:
        errors.append("long_sentences must contain exactly 4 items.")
    else:
        for i, s in enumerate(long_sentences):
            prefix = f"long_sentences[{i}]"
            if not isinstance(s, dict):
                errors.append(f"{prefix} must be an object.")
                continue
            for sf in ("en", "backbone", "zh"):
                if not _is_nonempty_str(s.get(sf)):
                    errors.append(f"{prefix}.{sf} must be non-empty.")
            if not _is_str_list(s.get("structure_notes"), 2, 6):
                errors.append(f"{prefix}.structure_notes must contain 2-6 non-empty strings.")

    # --- 06 summary ---
    if not _is_str_list(data.get("summary"), 4, 5):
        errors.append("summary must contain 4-5 non-empty Chinese points.")

    # --- 07 practice ---
    practice = data.get("practice")
    if not isinstance(practice, dict):
        errors.append("practice must be an object.")
    else:
        blanks = practice.get("blanks")
        if not isinstance(blanks, list) or len(blanks) != 5:
            errors.append("practice.blanks must contain exactly 5 items.")
        else:
            for i, b in enumerate(blanks):
                prefix = f"practice.blanks[{i}]"
                if not isinstance(b, dict):
                    errors.append(f"{prefix} must be an object.")
                    continue
                for bf in ("sentence", "answer", "hint"):
                    if not _is_nonempty_str(b.get(bf)):
                        errors.append(f"{prefix}.{bf} must be non-empty.")
                alts = b.get("acceptable_alts")
                if not isinstance(alts, list) or len(alts) < 3 or not all(isinstance(x, str) and x.strip() for x in alts):
                    errors.append(f"{prefix}.acceptable_alts must contain at least 3 valid synonym strings.")
                if _is_nonempty_str(b.get("answer")) and b["answer"].strip().lower() in fsw_word_set:
                    errors.append(
                        f"{prefix}.answer '{b['answer']}' overlaps with an FSW word; pick a distinct vocab word."
                    )

        qa = practice.get("qa")
        if not isinstance(qa, list) or len(qa) != 3:
            errors.append("practice.qa must contain exactly 3 items.")
        else:
            for i, q in enumerate(qa):
                prefix = f"practice.qa[{i}]"
                if not isinstance(q, dict) or not _is_nonempty_str(q.get("question")) or not _is_nonempty_str(q.get("answer")):
                    errors.append(f"{prefix} requires non-empty question and answer.")

        writing = practice.get("writing")
        if not isinstance(writing, dict):
            errors.append("practice.writing must be an object.")
        else:
            for wf in ("pattern_formula", "pattern_note", "prompt", "sample_en", "sample_zh"):
                if not _is_nonempty_str(writing.get(wf)):
                    errors.append(f"practice.writing.{wf} must be non-empty.")

    # --- 08 extend ---
    extend = data.get("extend")
    if not isinstance(extend, dict):
        errors.append("extend must be an object.")
    else:
        if not _is_str_list(extend.get("shadowing_tips"), 2, 6):
            errors.append("extend.shadowing_tips must contain 2-6 non-empty strings.")
        if not _is_str_list(extend.get("culture_tags"), 2, 8):
            errors.append("extend.culture_tags must contain 2-8 non-empty strings.")

    # --- HARD VERBATIM GATE (100% hit rate required) ---
    if not errors:
        stats = compute_verbatim_stats(data)
        if stats["vocab_hit"] != stats["vocab_total"]:
            for miss in stats["vocab_misses"][:8]:
                errors.append(f"VERBATIM FAIL (vocab example not exact substring of selected paragraphs): {miss}")
        if stats["chunk_hit"] != stats["chunk_total"]:
            for miss in stats["chunk_misses"][:8]:
                errors.append(f"VERBATIM FAIL (chunk phrase not exact substring of its paragraph): {miss}")
        if stats["hard_hit"] != stats["hard_total"]:
            for miss in stats["hard_misses"][:4]:
                errors.append(f"VERBATIM FAIL (long sentence not exact substring of selected paragraphs): {miss}")

    return errors
