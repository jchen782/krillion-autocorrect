# used ai to generate snippet based on my crappy incoherent code in archive_test
# also because i lwk only have real-world experience with R (not a cs major at all lmao)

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
) -> dict:
    clean_input = normalize_str(guess)
    total_len = len(clean_input)
    if total_len == 0:
        return {"matched_answer": None, "confidence": "rejected", "distance": None, "second_best_distance": None, "num_valid": 0}

    prompt_set = prompt_answers if isinstance(prompt_answers, set) else set(prompt_answers)

    # 1. Exact match against today's prompt
    if clean_input in prompt_set:
        return {"matched_answer": clean_input, "confidence": "exact", "distance": 0.0, "second_best_distance": None, "num_valid": 0}

    # 2. Veto if the guess is an exact match for a different known concept
    if clean_input in global_distractors:
        return {"matched_answer": clean_input, "confidence": "reject (dif meaning)", "distance": 0.0, "second_best_distance": None, "num_valid": 0}

    # 3. Generous length pruning + exact 0.4 * OSA lower-bound filter
    prune_dist = math.ceil(max(1.0, intercept + slope * (total_len + 2)))
    candidates = [ans for ans in prompt_answers if abs(len(ans) - total_len) <= prune_dist]
    if not candidates:
        return {"matched_answer": None, "confidence": "rejected", "distance": None, "second_best_distance": None, "num_valid": 0}

    shortlist = []
    for ans in candidates:
        pair_len = min(total_len, len(ans))
        max_dist = intercept + slope * pair_len
        max_osa = 1 if pair_len <= 5 else math.floor(max_dist / 0.4)
        osa_dist = OSA.distance(clean_input, ans)
        if osa_dist <= max_osa:
            shortlist.append((osa_dist, ans, pair_len, max_dist))

    if not shortlist:
        return {"matched_answer": None, "confidence": "rejected", "distance": None, "second_best_distance": None, "num_valid": 0}

    if len(shortlist) > max_candidates:
        shortlist = sorted(shortlist, key=lambda x: x[0])[:max_candidates]

    # 4. Keyboard-weighted DP + multi-word check + tie-breaking by prompt_answers order
    fine_distances = []
    valid = []
    for osa_dist, ans, pair_len, max_dist in shortlist:
        kb_dist = kb_edit_distance(clean_input, ans, key_cost)
        fine_distances.append(kb_dist)
        max_osa_final = 1 if pair_len <= 5 else float("inf")
        if kb_dist <= max_dist and osa_dist <= max_osa_final:
            if passes_word_check(clean_input, ans, key_cost, intercept, slope):
                valid.append((kb_dist, ans))

    sorted_dists = sorted(fine_distances)
    second_best_dist = sorted_dists[1] if len(sorted_dists) >= 2 else None

    if valid:
        best_dist, best_match = min(valid, key=lambda x: x[0])
        return {
            "matched_answer": best_match,
            "confidence": "corrected",
            "distance": best_dist,
            "second_best_distance": second_best_dist,
            "num_valid": len(valid),
        }

    return {
        "matched_answer": None,
        "confidence": "rejected",
        "distance": sorted_dists[0] if sorted_dists else None,
        "second_best_distance": second_best_dist,
        "num_valid": 0,
    }


if __name__ == "__main__":
    key_cost = build_key_costs("qwerty")
    # Order prompt_answers from most common (lowest points) to rarest to break ties
    prompt_answers = ["sea donkey", "threebanded sheephead", "spade toothed whale", "yellow tea"]
    archive_non_niche = ["sea monkey", "guitar", "sitar"]
    global_distractors = build_global_distractors(archive_non_niche, prompt_answers)

    print(autocorrect("sea monkey", prompt_answers, global_distractors, key_cost))
    print(autocorrect("sade tppthed whale", prompt_answers, global_distractors, key_cost))
    print(autocorrect("yellow red", prompt_answers, global_distractors, key_cost))
    print(autocorrect("full", prompt_answers, global_distractors, key_cost))