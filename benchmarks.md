+ msr_test |>
+     mutate(
+         is_correct = matched_answer == fix,
+         lexicon_hit = typo %in% all_clean_answers
+     ) |>
+     group_by(lexicon_hit) |>
+     count(confidence, is_correct) |>
+     mutate(pct = scales::percent(n / sum(n), accuracy = 0.1)) |>
+     knitr::kable()
                                                  


|lexicon_hit |confidence           |is_correct |     n|pct   |
|:-----------|:--------------------|:----------|-----:|:-----|
|FALSE       |corrected            |FALSE      |  3159|6.0%  |
|FALSE       |corrected            |TRUE       | 38947|73.6% |
|FALSE       |exact                |FALSE      |   324|0.6%  |
|FALSE       |rejected             |NA         |  9693|18.3% |
|FALSE       |rejected (ambiguous) |NA         |   763|1.4%  |
|TRUE        |exact                |FALSE      |   751|5.4%  |
|TRUE        |reject (dif meaning) |NA         | 13203|94.6% |


---

+ github_test |>
+     mutate(
+         is_correct = matched_answer == correction,
+         lexicon_hit = typo %in% all_clean_answers
+     ) |>
+     group_by(lexicon_hit) |>
+     count(confidence, is_correct) |>
+     mutate(pct = scales::percent(n / sum(n), accuracy = 0.1)) |>
+     knitr::kable()
                                                  


|lexicon_hit |confidence           |is_correct |     n|pct   |
|:-----------|:--------------------|:----------|-----:|:-----|
|FALSE       |corrected            |FALSE      |   979|3.8%  |
|FALSE       |corrected            |TRUE       | 20182|79.0% |
|FALSE       |exact                |FALSE      |   117|0.5%  |
|FALSE       |rejected             |NA         |  4105|16.1% |
|FALSE       |rejected (ambiguous) |NA         |   176|0.7%  |
|TRUE        |exact                |FALSE      |   770|6.4%  |
|TRUE        |reject (dif meaning) |NA         | 11171|93.6% |


---

+ multi_test |>
+     mutate(
+         is_correct = matched_answer == answer,
+         lexicon_hit = nlpaug_typo %in% all_clean_answers
+     ) |>
+     group_by(lexicon_hit) |>
+     count(confidence, is_correct) |>
+     mutate(pct = scales::percent(n / sum(n), accuracy = 0.1)) |>
+     knitr::kable()


|lexicon_hit |confidence |is_correct |   n|pct   |
|:-----------|:----------|:----------|---:|:-----|
|FALSE       |corrected  |FALSE      |   1|0.3%  |
|FALSE       |corrected  |TRUE       | 231|59.5% |
|FALSE       |rejected   |NA         | 156|40.2% |

---

Table: Pooled Results by Lexicon Membership

|dataset             |lexicon_hit |confidence           |is_correct |     n|pct   |
|:-------------------|:-----------|:--------------------|:----------|-----:|:-----|
|GitHub Typo Corpus  |FALSE       |corrected            |FALSE      |   979|3.8%  |
|GitHub Typo Corpus  |FALSE       |corrected            |TRUE       | 20182|79.0% |
|GitHub Typo Corpus  |FALSE       |exact                |FALSE      |   117|0.5%  |
|GitHub Typo Corpus  |FALSE       |rejected             |NA         |  4105|16.1% |
|GitHub Typo Corpus  |FALSE       |rejected (ambiguous) |NA         |   176|0.7%  |
|GitHub Typo Corpus  |TRUE        |exact                |FALSE      |   770|6.4%  |
|GitHub Typo Corpus  |TRUE        |reject (dif meaning) |NA         | 11171|93.6% |
|MSR Keystroke Pairs |FALSE       |corrected            |FALSE      |  3159|6.0%  |
|MSR Keystroke Pairs |FALSE       |corrected            |TRUE       | 38947|73.6% |
|MSR Keystroke Pairs |FALSE       |exact                |FALSE      |   324|0.6%  |
|MSR Keystroke Pairs |FALSE       |rejected             |NA         |  9693|18.3% |
|MSR Keystroke Pairs |FALSE       |rejected (ambiguous) |NA         |   763|1.4%  |
|MSR Keystroke Pairs |TRUE        |exact                |FALSE      |   751|5.4%  |
|MSR Keystroke Pairs |TRUE        |reject (dif meaning) |NA         | 13203|94.6% |
|Multi-Word (nlpaug) |FALSE       |corrected            |FALSE      |     1|0.3%  |
|Multi-Word (nlpaug) |FALSE       |corrected            |TRUE       |   231|59.5% |
|Multi-Word (nlpaug) |FALSE       |rejected             |NA         |   156|40.2% |


Table: Macro-Averaged Results Across Sampled Prompts

|dataset             |confidence           |is_correct | prompts|macro_pct |
|:-------------------|:--------------------|:----------|-------:|:---------|
|GitHub Typo Corpus  |corrected            |FALSE      |     577|0.4%      |
|GitHub Typo Corpus  |corrected            |TRUE       |     577|64.0%     |
|GitHub Typo Corpus  |exact                |FALSE      |     577|0.7%      |
|GitHub Typo Corpus  |reject (dif meaning) |NA         |     577|23.7%     |
|GitHub Typo Corpus  |rejected             |NA         |     577|11.0%     |
|GitHub Typo Corpus  |rejected (ambiguous) |NA         |     577|0.1%      |
|MSR Keystroke Pairs |corrected            |FALSE      |     555|0.9%      |
|MSR Keystroke Pairs |corrected            |TRUE       |     555|66.6%     |
|MSR Keystroke Pairs |exact                |FALSE      |     555|0.2%      |
|MSR Keystroke Pairs |reject (dif meaning) |NA         |     555|15.5%     |
|MSR Keystroke Pairs |rejected             |NA         |     555|16.4%     |
|MSR Keystroke Pairs |rejected (ambiguous) |NA         |     555|0.3%      |
|Multi-Word (nlpaug) |corrected            |FALSE      |      59|0.6%      |
|Multi-Word (nlpaug) |corrected            |TRUE       |      59|55.5%     |
|Multi-Word (nlpaug) |rejected             |NA         |      59|43.9%     |