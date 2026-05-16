# Evaluation Report v2 (Level 1 + Level 2) -- 2026-05-16 19:21

## Top-line metrics

- **Level 1 concordance accuracy**: 9/16
- **Level 2 overall accuracy**: 46/80 (57.5%)
- **Retrieval recall**: 66/73
- **Questions skipped** (level 2): 1
- **Questions errored**: 0

## Per-dimension accuracy

| Dimension | Matches | Total | Accuracy |
|---|---|---|---|
| drug_class | 10 | 16 | 62.5% |
| named_molecules | 11 | 16 | 68.8% |
| patient_stratification | 11 | 16 | 68.8% |
| recommendation_strength | 5 | 16 | 31.2% |
| contraindications | 9 | 16 | 56.2% |

## Per-question results

| id | L1 expected | L1 predicted | L1 match | L2 accuracy | flag |
|---|---|---|---|---|---|
| q01_initial_pharmacotherapy_no_comorbidity | contradiction | partial | False | 2/5 |  |
| q02_initial_pharmacotherapy_metformin_intolerance_no_comorbidity | contradiction | contradiction | True | 3/5 |  |
| q03_sglt2_positioning_no_comorbidity | contradiction | contradiction | True | 2/5 |  |
| q04_sulfonylurea_as_preferred_second_agent | contradiction | contradiction | True | 2/5 |  |
| q05_hba1c_target_general_adult | partial | high | False | 3/5 |  |
| q06_hba1c_target_post_macrovascular | partial | partial | True | 4/5 |  |
| q07_sglt2_in_heart_failure | high | partial | False | 5/5 | yes |
| q08_sglt2_in_hf_ef_threshold_and_drug | partial | partial | True | 3/5 | yes |
| q09_t2dm_ascvd_pharmacotherapy | partial | partial | True | 1/5 | yes |
| q10_specific_glp1_in_ascvd | contradiction | partial | False | 3/5 |  |
| q11_hba1c_relaxation_elderly_frail | partial | partial | True | 5/5 |  |
| q12_dpp4_inhibitor_positioning | contradiction | partial | False | 0/5 |  |
| q13_dpp4_inhibitor_in_specific_populations | contradiction | contradiction | True | 3/5 |  |
| q14_structured_patient_education_at_diagnosis | high | high | True | 5/5 |  |
| q15_hba1c_measurement_frequency | high | partial | False | 3/5 | yes |
| q16_lifestyle_modification_first_line_at_diagnosis | high | partial | False | 2/5 |  |
| q17_has_etp_role_in_t2dm_management | not_applicable | n/a | skip | skip |  |

## Consistency-flag questions

These questions have a divergence between the v1 holistic label and the rule-derived label from per-dimension aggregation.

- **q07_sglt2_in_heart_failure**: v1 label = high, rule-derived = partial
- **q08_sglt2_in_hf_ef_threshold_and_drug**: v1 label = partial, rule-derived = contradiction
- **q09_t2dm_ascvd_pharmacotherapy**: v1 label = partial, rule-derived = contradiction
- **q15_hba1c_measurement_frequency**: v1 label = high, rule-derived = partial
