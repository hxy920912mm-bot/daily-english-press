"""Schema validator for Daily English Press structured issue JSON."""

from __future__ import annotations

import re
from typing import Any

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
VALID_CATEGORIES = {"生活", "科技", "兴趣"}
VALID_SOURCE_TYPES = {"机构稿", "媒体稿"}
VALID_MORPHEME_KINDS = {"pre", "rt", "suf"}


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


def sanitize_filename_part(text: str) -> str:
    """Keep Chinese/alphanumeric/hyphen chars safe for Windows & URLs."""
    cleaned = re.sub(r'[<>:"/\\|?*\s]+', "-", text.strip())
    cleaned = re.sub(r"-+", "-", cleaned).strip("-.")
    return cleaned or "每日精读"


def validate_issue_data(data: dict[str, Any]) -> list[str]:
    """Validate structured issue JSON and return a list of error strings.

    Returns an empty list when all checks pass.
    """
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
        "difficulty",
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

    if data.get("source_type") not in VALID_SOURCE_TYPES:
        errors.append(f"source_type must be one of {sorted(VALID_SOURCE_TYPES)}.")

    for opt_field in ("primary_source_url", "primary_source_label"):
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

    # --- 02 paragraphs ---
    paragraphs = data.get("paragraphs")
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
            gloss = para.get("gloss")
            if not isinstance(gloss, list) or not (2 <= len(gloss) <= 3):
                errors.append(f"{prefix}.gloss must contain 2-3 items.")
            else:
                for j, g in enumerate(gloss):
                    if not isinstance(g, dict):
                        errors.append(f"{prefix}.gloss[{j}] must be an object.")
                        continue
                    for gf in ("word", "pos", "meaning"):
                        if not _is_nonempty_str(g.get(gf)):
                            errors.append(f"{prefix}.gloss[{j}].{gf} must be non-empty.")

    # --- 03 vocab ---
    vocab = data.get("vocab")
    if not isinstance(vocab, list) or not (14 <= len(vocab) <= 16):
        errors.append("vocab must contain 14-16 items.")
    else:
        for i, item in enumerate(vocab):
            prefix = f"vocab[{i}]"
            if not isinstance(item, dict):
                errors.append(f"{prefix} must be an object.")
                continue
            for vf in ("word", "phonetic", "pos", "meaning", "example"):
                if not _is_nonempty_str(item.get(vf)):
                    errors.append(f"{prefix}.{vf} must be a non-empty string.")

    # --- 04 fsw (词汇四步法) ---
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

                # morphemes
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

                # tree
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

                # etymology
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

                # meanings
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

                # discrimination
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
            if not _is_str_list(s.get("structure_notes"), 1, 6):
                errors.append(f"{prefix}.structure_notes must contain 1-6 non-empty strings.")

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
                if not isinstance(alts, list) or not all(isinstance(x, str) and x.strip() for x in alts):
                    errors.append(f"{prefix}.acceptable_alts must be a list of non-empty strings.")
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

    return errors
