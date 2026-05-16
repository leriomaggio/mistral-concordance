# Evaluation Report v2 (Level 1 + Level 2) -- 2026-05-16 19:01

## Top-line metrics

- **Level 1 concordance accuracy**: 1/2
- **Level 2 overall accuracy**: 7/10 (70.0%)
- **Retrieval recall**: 5/6
- **Questions skipped** (level 2): 0
- **Questions errored**: 0

## Per-dimension accuracy

| Dimension | Matches | Total | Accuracy |
|---|---|---|---|
| drug_class | 2 | 2 | 100.0% |
| named_molecules | 2 | 2 | 100.0% |
| patient_stratification | 1 | 2 | 50.0% |
| recommendation_strength | 1 | 2 | 50.0% |
| contraindications | 1 | 2 | 50.0% |

## Per-question results

| id | L1 expected | L1 predicted | L1 match | L2 accuracy | flag |
|---|---|---|---|---|---|
| q07_sglt2_in_heart_failure | high | partial | False | 5/5 | yes |
| q08_sglt2_in_hf_ef_threshold_and_drug | partial | partial | True | 2/5 | yes |

## Consistency-flag questions

These questions have a divergence between the v1 holistic label and the rule-derived label from per-dimension aggregation.

- **q07_sglt2_in_heart_failure**: v1 label = high, rule-derived = partial
- **q08_sglt2_in_hf_ef_threshold_and_drug**: v1 label = partial, rule-derived = contradiction
