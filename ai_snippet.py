"""Python example of the autocorrect pipeline evaluated in index.qmd."""

import math
import re
import unicodedata

import clavier_lib as clavier
from rapidfuzz.distance import OSA
import wordfreq


def normalize_str(text: str) -> str:
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    text = text.lower()
    text = re.sub(r"['’]", "", text)          # "it's" -> "its"
    text = re.sub(r"[^a-z0-9\s]", " ", text)  # other punctuation -> space
    return " ".join(text.split())


def build_key_costs(layout: str = "qwerty", scale: float = 0.4) -> dict[tuple[str, str], float]:
    keyboard = clavier.load_dvorak() if layout == "dvorak" else clavier.load_qwerty()
    keys = list(keyboard)
    return {
        (a, b): keyboard.char_distance(a, b) * scale
        for a in keys
        for b in keys
        if a != b
    }


def build_global_distractors(
    archive_answers: list[str],
    prompt_answers: list[str] | set[str],
    top_n_english: int = 20000,
) -> set[str]:
    """Combine non-niche archive answers with top common English words, excluding prompt_answers."""
    common_words = wordfreq.top_n_list("en", top_n_english)
    normalized = {normalize_str(w) for w in (*archive_answers, *common_words)}
    normalized.discard("")
    return normalized - set(prompt_answers)


def kb_edit_distance(
    a: str,
    b: str,
    key_cost: dict[tuple[str, str], float],
    indel: float = 1.0,
    sub_cap: float = 2.0,
    transpose: float = 0.5,
) -> float:
    n, m = len(a), len(b)
    d = [[0.0] * (m + 1) for _ in range(n + 1)]
    for i in range(n + 1):
        d[i][0] = i * indel
    for j in range(m + 1):
        d[0][j] = j * indel

    for i in range(1, n + 1):
        for j in range(1, m + 1):
            if a[i - 1] == b[j - 1]:
                sub = 0.0
            else:
                sub = min(sub_cap, key_cost.get((a[i - 1], b[j - 1]), sub_cap))
            best = min(d[i - 1][j] + indel, d[i][j - 1] + indel, d[i - 1][j - 1] + sub)
            if i > 1 and j > 1 and a[i - 1] == b[j - 2] and a[i - 2] == b[j - 1]:
                best = min(best, d[i - 2][j - 2] + transpose)
            d[i][j] = best
    return d[n][m]


def passes_word_check(
    clean_input: str,
    ans: str,
    key_cost: dict[tuple[str, str], float],
    intercept: float = 0.957,
    slope: float = 0.059,
) -> bool:
    """Enforce word-level edit budgets on multi-word phrases with matching word counts."""
    in_words = clean_input.split(" ")
    ans_words = ans.split(" ")
    if len(in_words) < 2 or len(in_words) != len(ans_words):
        return True

    for w1, w2 in zip(in_words, ans_words):
        w_len = min(len(w1), len(w2))
        if OSA.distance(w1, w2) > 2:
            return False
        if kb_edit_distance(w1, w2, key_cost) > intercept + slope * w_len:
            return False
    return True


def autocorrect(
    guess: str,
    prompt_answers: list[str] | set[str],  # pre-normalized; sort by points ascending to break ties
    global_distractors: set[str],          # pre-normalized archive (excl. deep cuts) + common words
    key_cost: dict[tuple[str, str], float],
    intercept: float = 0.957,
    slope: float = 0.059,
    max_candidates: int = 100,
    ambiguity_margin: float = 0.7,
    answer_ids: dict[str, str] | None = None,
) -> dict:
    """Match normalized answers or aliases. Supply their canonical IDs for scoring."""
    clean_input = normalize_str(guess)
    total_len = len(clean_input)
    result = {
        "matched_answer": None,
        "matched_answer_id": None,
        "vetoed_input": None,
        "confidence": "rejected",
        "distance": None,
        "second_best_distance": None,
        "num_valid": 0,
    }
    if total_len == 0:
        return result

    if isinstance(prompt_answers, set):
        prompt_answers = sorted(prompt_answers)

    def answer_id(answer: str) -> str:
        return answer if answer_ids is None else answer_ids[answer]

    # 1. Exact match against today's prompt
    if clean_input in prompt_answers:
        return dict(result, matched_answer=clean_input, matched_answer_id=answer_id(clean_input),
                    confidence="exact", distance=0.0)

    # 2. Veto if the guess is an exact match for a different known concept
    if clean_input in global_distractors:
        return dict(result, vetoed_input=clean_input, confidence="reject (dif meaning)")

    # 3. Generous length pruning + exact 0.4 * OSA lower-bound filter
    prune_dist = math.ceil(max(1.0, intercept + slope * (total_len + 2)))
    candidates = [ans for ans in prompt_answers if abs(len(ans) - total_len) <= prune_dist]
    shortlist = []
    for ans in candidates:
        pair_len = min(total_len, len(ans))
        max_dist = intercept + slope * pair_len
        max_osa = 1 if pair_len <= 5 else math.floor(max_dist / 0.4)
        osa_dist = OSA.distance(clean_input, ans)
        if osa_dist <= max_osa:
            shortlist.append((osa_dist, ans, max_dist))

    if not shortlist:
        return result

    if len(shortlist) > max_candidates:
        shortlist = sorted(shortlist, key=lambda x: x[0])[:max_candidates]

    # 4. Keyboard-weighted DP + multi-word check + tie-breaking by prompt_answers order
    fine_distances = []
    valid = []
    for _, ans, max_dist in shortlist:
        kb_dist = kb_edit_distance(clean_input, ans, key_cost)
        fine_distances.append(kb_dist)
        if kb_dist <= max_dist and passes_word_check(clean_input, ans, key_cost, intercept, slope):
            valid.append((kb_dist, ans))

    if not valid:
        return dict(result, distance=min(fine_distances))

    # Several eligible aliases can lead to the same scored answer.
    eligible_by_id = {}
    for distance, answer in sorted(valid, key=lambda candidate: candidate[0]):
        eligible_by_id.setdefault(answer_id(answer), (distance, answer))
    eligible = list(eligible_by_id.values())
    best_dist, best_match = eligible[0]
    runner_up_dist = eligible[1][0] if len(eligible) > 1 else None
    result = dict(result, distance=best_dist, second_best_distance=runner_up_dist,
                  num_valid=len(eligible))
    if runner_up_dist is not None and runner_up_dist - best_dist < ambiguity_margin:
        return dict(result, confidence="rejected (ambiguous)")
    return dict(result, matched_answer=best_match, matched_answer_id=answer_id(best_match),
                confidence="corrected")


if __name__ == "__main__":
    key_cost = build_key_costs("qwerty")
    prompt_answers = ["gold"]
    distractors = build_global_distractors([], prompt_answers)
    for guess in ("golf", "good"):
        print(guess, "without veto", autocorrect(guess, prompt_answers, set(), key_cost))
        print(guess, "with veto", autocorrect(guess, prompt_answers, distractors, key_cost))
    print("sea donkey ->", autocorrect("sea donkey", ["sea donkey"], set(), key_cost,
                                        answer_ids={"sea donkey": "threebanded-sheephead"}))
    print("sea monkey ->", autocorrect("sea monkey", ["sea donkey"], set(), key_cost,
                                        answer_ids={"sea donkey": "threebanded-sheephead"}))
