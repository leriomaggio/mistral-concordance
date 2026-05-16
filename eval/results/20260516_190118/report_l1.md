# Evaluation Report -- 2026-05-16 19:21

## Aggregate
- Retrieval recall: 66/73 expected key points found
- Citation faithfulness: 98/168 summary sentences supported
- Concordance accuracy: 9/16 correct
- Total runtime: 1162s (17 questions)

## Per-question results

| id | difficulty | expected | predicted | retrieval | faithfulness | concordance | time |
|---|---|---|---|---|---|---|---|
| q01_initial_pharmacotherapy_no_comorbidity | medium | contradiction | partial | 5/5 | 6/11 | False | 56.7s |
| q02_initial_pharmacotherapy_metformin_intolerance_no_comorbidity | medium | contradiction | contradiction | 4/4 | 5/9 | True | 56.2s |
| q03_sglt2_positioning_no_comorbidity | hard | contradiction | contradiction | 5/5 | 8/11 | True | 78.0s |
| q04_sulfonylurea_as_preferred_second_agent | medium | contradiction | contradiction | 3/3 | 6/10 | True | 74.9s |
| q05_hba1c_target_general_adult | medium | partial | high | 7/7 | 5/6 | False | 43.9s |
| q06_hba1c_target_post_macrovascular | hard | partial | partial | 4/4 | 5/9 | True | 65.7s |
| q07_sglt2_in_heart_failure | easy | high | partial | 3/3 | 12/14 | False | 93.8s |
| q08_sglt2_in_hf_ef_threshold_and_drug | hard | partial | partial | 3/3 | 7/9 | True | 62.5s |
| q09_t2dm_ascvd_pharmacotherapy | medium | partial | partial | 4/4 | 7/13 | True | 71.9s |
| q10_specific_glp1_in_ascvd | hard | contradiction | partial | 3/4 | 5/7 | False | 81.2s |
| q11_hba1c_relaxation_elderly_frail | medium | partial | partial | 3/6 | 4/12 | True | 69.1s |
| q12_dpp4_inhibitor_positioning | medium | contradiction | partial | 4/4 | 8/14 | False | 84.5s |
| q13_dpp4_inhibitor_in_specific_populations | hard | contradiction | contradiction | 5/5 | 2/8 | True | 87.9s |
| q14_structured_patient_education_at_diagnosis | easy | high | high | 3/3 | 8/13 | True | 62.6s |
| q15_hba1c_measurement_frequency | easy | high | partial | 1/4 | 4/7 | False | 37.8s |
| q16_lifestyle_modification_first_line_at_diagnosis | easy | high | partial | 5/5 | 4/8 | False | 91.0s |
| q17_has_etp_role_in_t2dm_management | medium | not_applicable | n/a | 4/4 | 2/7 | skip | 43.9s |

## Failure analysis

### q10_specific_glp1_in_ascvd
- **IQWIG**: Liraglutide is the only GLP-1 RA named for ASCVD in the DMP-A-RL.
  - Expected: `Kombinationstherapie aus Metformin plus Liraglutid oder Empagliflozin`
  - Closest:  `- **"Priority should be given to medications with specific cardiorenal benefits for certain subgroups of individuals, regardless of the A1C level.
  a`

### q11_hba1c_relaxation_elderly_frail
- **HAS**: Elderly 'vigoureuses' (in good health, independent) target ≤7%.
  - Expected: `Dites « vigoureuses », dont l'espérance de vie est jugée satisfaisante`
  - Closest:  `| **Profil du patient** (personnes âgées)                     | **HbA1c cible**                     |
|-----------------------------------------------`
- **HAS**: Elderly 'fragiles' (intermediate state, at risk of decline) target ≤8%.
  - Expected: `Dites « fragiles », à l'état de santé intermédiaire et à risque de basculer dans`
  - Closest:  `| **Profil du patient** (personnes âgées)                     | **HbA1c cible**                     |
|-----------------------------------------------`
- **HAS**: Elderly 'malades' (dependent, poor health) target ≤9% and/or pre-prandial capillary glucose 1–2 g/L.
  - Expected: `Dites « malades », dépendantes, en mauvais état de santé en raison d'une`
  - Closest:  `| **Profil du patient** (personnes âgées)                     | **HbA1c cible**                     |
|-----------------------------------------------`

### q15_hba1c_measurement_frequency
- **HAS**: Treatment reassessment is needed every 3 to 6 months, sooner in the case of hyperglycaemia-related clinical signs or adverse events; once targets are reached, consultation every 3 to 6 months by the primary-care team is generally sufficient.
  - Expected: `La réévaluation du traitement est nécessaire après un intervalle de 3 à 6 mois – plus rapidement en cas de signes cliniques liés à l'hyperglycémie ou `
  - Closest:  `**From *has_has-gps-dt2-2025.pdf* (June 2025):**
*"L’autosurveillance glycémique (ASG) ne remplace pas la mesure de l’HbA1c, mais peut la compléter : `
- **HAS**: After targets are reached, a consultation every 3 to 6 months by the primary-care team is generally sufficient.
  - Expected: `Après l'atteinte des objectifs, une consultation tous les 3 à 6 mois est généralement suffisante par son équipe de soins primaires (grade AE).`
  - Closest:  `**From *has_has-gps-dt2-2025.pdf* (June 2025):**
*"L’autosurveillance glycémique (ASG) ne remplace pas la mesure de l’HbA1c, mais peut la compléter : `
- **IQWIG**: Within the DMP, treatment-target reassessment occurs at the latest after 3–6 months if the individual HbA1c target is not reached, with further re-evaluation after a further 6 months of combination therapy.
  - Expected: `Wird das individuelle Therapieziel nach 3-6 Monaten nicht erreicht, so erfolgt eine Kombinationstherapie`
  - Closest:  ``

## Concordance confusion matrix

| expected \ predicted | high | partial | contradiction | other |
|---|---|---|---|---|
| high | 1 | 3 | 0 | 0 |
| partial | 1 | 4 | 0 | 0 |
| contradiction | 0 | 3 | 4 | 0 |

## Breakdowns

### By difficulty
- **easy** (4 questions): retrieval 12/15, concordance 1/4
- **medium** (8 questions): retrieval 34/37, concordance 4/7
- **hard** (5 questions): retrieval 20/21, concordance 4/5

### By expected concordance
- **high** (4 questions): retrieval 12/15, concordance correct 1/4
- **partial** (5 questions): retrieval 21/24, concordance correct 4/5
- **contradiction** (7 questions): retrieval 29/30, concordance correct 4/7