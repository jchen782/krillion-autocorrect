# Custom Autocorrect Prototype for Krillion.io

This repository contains a typo-matching and collision-rejection prototype built for [Krillion.io](https://krillion.io) using the answer archive with 749 prompts. It is designed to solve the **closed-set alias collision** problem described in the [Krillion FAQ](https://krillion.io/faq) — where a wrong guess like `sea monkey` can match a nearby valid alias like `sea donkey` (*Threebanded Sheephead*) — without snapping unrelated real words onto wrong answers (e.g., `golf` → `gold`).

Live report (recommended over raw PDFs): **[jchen782.github.io/krillion-autocorrect](https://jchen782.github.io/krillion-autocorrect/)** (source: [index.qmd](index.qmd)) · Python reference module: **[ai_snippet.py](ai_snippet.py)**

---

## How the Matcher Works

Every normalized player guess goes through four steps in order:

1. **Exact Match (`"exact"`):** If the guess matches a valid normalized answer or alias for today's prompt, accept it immediately.
2. **Real-Word Veto (`"reject (dif meaning)"`):** If the guess is **not** valid today, check a global lexicon of common English words (`wordfreq` top 20,000) and non-obscure Krillion archive answers. If found, reject it instead of autocorrecting (blocks `golf` → `gold`, at the tradeoff of also blocking real-word typos like `good` → `gold`).
3. **Keyboard-Weighted Edit Distance (`"rejected"` if over budget):** Score shortlisted candidates using QWERTY key-distance costs against a length-scaled budget `0.957 + 0.059 * L` (plus a per-word budget on multi-word guesses). This rejects `sea monkey` → `sea donkey` (`1.65` weighted cost vs `1.55` full-phrase cutoff — a narrow `0.10` margin — and `1.31` per-word cutoff on `monkey` → `donkey`).
4. **Ambiguity Guard (`"rejected (ambiguous)"` vs `"corrected"`):** Group passing aliases by their canonical `answer_id`. If 2 or more distinct answers are within budget and the runner-up is within `0.7` cost units of the winner (`ambiguity_margin = 0.7`), reject rather than guess.

---

## Language-Neutral Specification

### Parameters & Edge Behavior
| Setting | Value | Notes |
| :--- | :--- | :--- |
| Key distance scale | `0.4` | Multiplies `clavier-lib` Euclidean key distance (`~0.4–0.57` for adjacent keys) |
| Insert / delete cost (`indel`) | `1.0` | Standard character insertion/deletion |
| Transposition cost (`transpose`) | `0.5` | Adjacent character swap (OSA) |
| Max substitution cost (`sub_cap`) | `2.0` | Caps distant-key or unknown-char substitutions |
| Length threshold (`max_dist(L)`) | `0.957 + 0.059 * L` | `L = min(len(guess), len(candidate))`. For `L >= 18`, `max_dist(L) > sub_cap`, so any 1-char substitution passes unless vetoed or ambiguous |
| Coarse OSA filter | `OSA <= 1` (`L <= 5`), `floor(max_dist / 0.4)` (`L > 5`) | Exact lower bound since minimum non-zero edit cost is `0.4` |
| Shortlist cap | `100` | At most 100 candidates (ordered by OSA) are scored with keyboard DP |
| Ambiguity margin | `0.7` | Rejects if `num_valid >= 2` and `second_best_distance - distance < 0.7` |

### Input / Output Contract
- **Inputs:** `guess` (raw string), `prompt_answers` (normalized answers/aliases ordered by points ascending for deterministic tie-breaking), `global_distractors` (normalized real-word veto set), `answer_ids` (optional map from alias → canonical ID).
- **Outputs:** `confidence` (`"exact"`, `"reject (dif meaning)"`, `"corrected"`, `"rejected (ambiguous)"`, `"rejected"`), `matched_answer`, `matched_answer_id`, `vetoed_input`, `distance`, `second_best_distance`, `num_valid`.

---

## Headline Results & Tradeoffs

- **Typo Precision & Recall (`ambiguity_margin = 0.7`):**
  - **MSR Keystroke Pairs (deduplicated, `44,343` triples):** **`97.2%`** correction precision (`24,316` right / `711` wrong) and **`65.9%`** non-word typo recall (remaining non-word typos are rejected or flagged ambiguous).
  - **GitHub Typo Corpus (`37,500` pairs):** **`98.9%`** correction precision (`19,172` right / `221` wrong) and **`75.4%`** non-word typo recall.
- **Veto behavior:** Guesses matching `global_distractors` are never autocorrected (`0%` false corrections across ~26k real-word corpus hits), though real-word typos (`good` → `gold`) are intentionally blocked unless they match an answer for today's prompt.
- **Out-of-Vocabulary (OOV) near-misses (`5.96%` upper bound):** A *flagged acceptance* is an OOV `"deep cut"`/`"krillion"` near-miss (`OSA <= 2` from today's prompt and absent from `global_distractors`) that the matcher accepts (`confidence == "corrected"`). Across `996,196` such near-misses in 200 sampled prompts, `59,395` (`5.96%`) are accepted. Because `krillion_responses.csv` only lists canonical answers without official aliases, this is an upper bound on true collisions — it includes valid spacing, plural, and spelling/entity variants (e.g., `heavy weight` → `heavyweight`, `aethiopia` → `ethiopia`).
- **Naive baseline comparison:** See Section 7.9 of the live report for the like-for-like comparison against unweighted `OSA <= 1` / `OSA <= 2` on non-word typos and `veto off` vs. `OSA <= 1` on Archive Collisions.

---

## Integration Facts (`ai_snippet.py`)

- **Python/R parity:** On `2,000` MSR rows across `66` prompts (`ambiguity_margin = 0.1`), `ai_snippet.py` matched the R pipeline on **`1,997 / 2,000` (`99.85%`)** of decisions.
- **Latency on largest prompt (`2026-10-01 7`, `32,255` unique normalized answers):** **`0.25 ms` median**, `2.02 ms` p95, `3.84 ms` max across 100 mixed guesses in pure Python.
- **Memory footprint:** `60,800` global distractor terms take **`4.99 MB`** in Python (`sys.getsizeof` on the `set` plus all string objects).

---

## Repository Guide

| File | Purpose |
| :--- | :--- |
| [ai_snippet.py](ai_snippet.py) | Standalone Python implementation (`autocorrect()`), supporting `answer_ids` to map aliases to canonical scored IDs. |
| [index.qmd](index.qmd) | Main Quarto report (`Rcpp` DP + Python data prep) with naive `OSA <= 1 / <= 2` baselines, MSR/GitHub/multi-word benchmarks, and a five-group sensitivity analysis of the ambiguity margin. |
| [oov_testing.qmd](oov_testing.qmd) | Diagnostic breakdown of out-of-lexicon near-misses (spacing/plural variants, prompt denominators, input length, and `kb_dist` overlap). |
| [keyboards/](keyboards/) | Precomputed QWERTY and Dvorak key-distance matrices (`qwerty_matrix.rds`, generated by `keyboard.qmd`). |

---

## Quick Start (`ai_snippet.py`)

Requires `clavier-lib`, `rapidfuzz`, and `wordfreq`:

```python
from ai_snippet import build_key_costs, build_global_distractors, autocorrect

key_cost = build_key_costs("qwerty")
prompt_answers = ["threebanded sheephead", "sea donkey"]  # sort by points ascending
answer_ids = {
    "threebanded sheephead": "ans_1",
    "sea donkey": "ans_1",
}
archive_answers = ["sea monkey"]  # example non-obscure answer from another prompt
distractors = build_global_distractors(archive_answers, prompt_answers)

res = autocorrect("sea monkey", prompt_answers, distractors, key_cost, answer_ids=answer_ids)
# res["confidence"] -> "reject (dif meaning)"
# res["matched_answer_id"] -> None
```

---

## Next Step / Ask

The public archive lacks Krillion's official alias lists and real player guess logs. If you're open to testing this in **shadow mode** against a day or week of real guesses, sharing an export of **official `(alias -> answer_id)` mappings** or a **sample guess log** would let us measure live alias collisions and player recovery directly.
