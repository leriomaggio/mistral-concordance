# Evaluation Report -- 2026-05-13 16:25

## Aggregate
- Retrieval recall: 54/57 expected key points found
- Citation faithfulness: 79/136 summary sentences supported
- Concordance accuracy: 6/13 correct
- Total runtime: 754s (17 questions)

## Per-question results

| id | difficulty | expected | predicted | retrieval | faithfulness | concordance | time |
|---|---|---|---|---|---|---|---|
| q01_initial_pharmacotherapy_no_comorbidity | medium | contradiction | partial | 5/5 | 2/8 | False | 56.6s |
| q02_initial_pharmacotherapy_metformin_intolerance_no_comorbidity | medium | contradiction | partial | 4/4 | 5/10 | False | 53.2s |
| q03_sglt2_positioning_no_comorbidity | hard | contradiction | low | 5/5 | 8/11 | False | 53.2s |
| q04_sulfonylurea_as_preferred_second_agent | medium | contradiction | contradiction | 3/3 | 6/11 | True | 56.3s |
| q05_hba1c_target_general_adult | medium | partial | partial | 7/7 | 4/7 | True | 43.9s |
| q06_hba1c_target_post_macrovascular | hard | partial | partial | 4/4 | 5/9 | True | 56.3s |
| q07_sglt2_in_heart_failure | easy | high | high | 3/3 | 10/13 | True | 65.8s |
| q08_sglt2_in_hf_ef_threshold_and_drug | hard | partial | partial | 3/3 | 7/11 | True | 56.5s |
| q09_t2dm_ascvd_pharmacotherapy | medium | partial | high | 4/4 | 3/11 | False | 78.3s |
| q10_specific_glp1_in_ascvd | hard | contradiction | partial | 4/4 | 7/7 | False | 43.7s |
| q11_hba1c_relaxation_elderly_frail | medium | partial | partial | 3/6 | 10/14 | True | 50.0s |
| q12_dpp4_inhibitor_positioning | medium | contradiction | partial | 4/4 | 7/14 | False | 74.9s |
| q13_dpp4_inhibitor_in_specific_populations | hard | contradiction | partial | 5/5 | 5/10 | False | 65.5s |
| q14_structured_patient_education_at_diagnosis | easy | high | ERROR | n/a | n/a | skip | 0s |
| q15_hba1c_measurement_frequency | easy | high | ERROR | n/a | n/a | skip | 0s |
| q16_lifestyle_modification_first_line_at_diagnosis | easy | high | ERROR | n/a | n/a | skip | 0s |
| q17_has_etp_role_in_t2dm_management | medium | not_applicable | ERROR | n/a | n/a | skip | 0s |

## Failure analysis

### q11_hba1c_relaxation_elderly_frail
- **HAS**: Elderly 'vigoureuses' (in good health, independent) target ≤7%.
  - Expected: `Dites « vigoureuses », dont l'espérance de vie est jugée satisfaisante`
  - Closest:  `1. **For "vigorous" older adults** (satisfactory life expectancy):
   - **HbA1c target:** ≤ 7% **[has_has-rbp-dt2-2024, p. 41]**, **[has_has-gps-dt2-2`
- **HAS**: Elderly 'fragiles' (intermediate state, at risk of decline) target ≤8%.
  - Expected: `Dites « fragiles », à l'état de santé intermédiaire et à risque de basculer dans`
  - Closest:  `1. **For "vigorous" older adults** (satisfactory life expectancy):
   - **HbA1c target:** ≤ 7% **[has_has-rbp-dt2-2024, p. 41]**, **[has_has-gps-dt2-2`
- **HAS**: Elderly 'malades' (dependent, poor health) target ≤9% and/or pre-prandial capillary glucose 1–2 g/L.
  - Expected: `Dites « malades », dépendantes, en mauvais état de santé en raison d'une`
  - Closest:  `3. **For "sick" older adults** (dependent, poor health due to advanced chronic polypathology, disabilities, and social isolation):
   - **HbA1c target`

## Concordance confusion matrix

| expected \ predicted | high | partial | contradiction | other |
|---|---|---|---|---|
| high | 1 | 0 | 0 | 0 |
| partial | 1 | 4 | 0 | 0 |
| contradiction | 0 | 5 | 1 | 1 |

## Breakdowns

### By difficulty
- **easy** (1 questions): retrieval 3/3, concordance 1/1
- **medium** (7 questions): retrieval 30/33, concordance 3/7
- **hard** (5 questions): retrieval 21/21, concordance 2/5

### By expected concordance
- **high** (1 questions): retrieval 3/3, concordance correct 1/1
- **partial** (5 questions): retrieval 21/24, concordance correct 4/5
- **contradiction** (7 questions): retrieval 30/30, concordance correct 1/7