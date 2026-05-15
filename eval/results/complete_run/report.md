# Evaluation Report -- 2026-05-14 16:15

## Aggregate
- Retrieval recall: 62/73 expected key points found
- Citation faithfulness: 96/173 summary sentences supported
- Concordance accuracy: 8/16 correct
- Total runtime: 964s (17 questions)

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
| q14_structured_patient_education_at_diagnosis | easy | high | high | 3/3 | 6/11 | True | 43.9s |
| q15_hba1c_measurement_frequency | easy | high | partial | 1/4 | 5/6 | False | 43.8s |
| q16_lifestyle_modification_first_line_at_diagnosis | easy | high | high | 4/5 | 5/12 | True | 78.0s |
| q17_has_etp_role_in_t2dm_management | medium | not_applicable | n/a | 0/4 | 1/8 | skip | 44.2s |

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

### q15_hba1c_measurement_frequency
- **HAS**: Treatment reassessment is needed every 3 to 6 months, sooner in the case of hyperglycaemia-related clinical signs or adverse events; once targets are reached, consultation every 3 to 6 months by the primary-care team is generally sufficient.
  - Expected: `La réévaluation du traitement est nécessaire après un intervalle de 3 à 6 mois – plus rapidement en cas de signes cliniques liés à l'hyperglycémie ou `
  - Closest:  `**From *has_has-rbp-dt2-2024.pdf* (May 2024):**
*(No explicit frequency recommendation found in the retrieved snippets. Context focuses on HbA1c targe`
- **HAS**: After targets are reached, a consultation every 3 to 6 months by the primary-care team is generally sufficient.
  - Expected: `Après l'atteinte des objectifs, une consultation tous les 3 à 6 mois est généralement suffisante par son équipe de soins primaires (grade AE).`
  - Closest:  `**Excerpts from HAS guidelines on HbA1c measurement frequency in adults with type 2 diabetes:**`
- **IQWIG**: Within the DMP, treatment-target reassessment occurs at the latest after 3–6 months if the individual HbA1c target is not reached, with further re-evaluation after a further 6 months of combination therapy.
  - Expected: `Wird das individuelle Therapieziel nach 3-6 Monaten nicht erreicht, so erfolgt eine Kombinationstherapie`
  - Closest:  ``

### q16_lifestyle_modification_first_line_at_diagnosis
- **IQWIG**: All patients should be motivated towards regular physical activity, with a target of regular sports training of at least 150 minutes per week.
  - Expected: `Alle Patientinnen und Patienten sollen zu regelmäßiger körperlicher Aktivität motiviert werden.`
  - Closest:  `> *„Vor Initiierung der nicht-medikamentösen Basistherapie sollen bei Menschen mit Typ-2-Diabetes die beeinflussenden Lebensstilfaktoren, insbesondere`

### q17_has_etp_role_in_t2dm_management
- **HAS**: ETP delivered by trained health professionals and patient associations is recommended from the diagnosis of T2DM and throughout management.
  - Expected: `l'éducation thérapeutique du patient (ETP) mise en œuvre par les professionnels de santé et associations sont recommandés dès le diagnostic de DT2 et `
  - Closest:  `1. **Recommendations (Grade C/AE):**
   | **Grade** | **Recommendation** |
   |----------|-------------------|
   | **AE**   | *Il est recommandé que `
- **HAS**: Lasting changes in lifestyle habits rely on a pedagogical approach: therapeutic patient education delivered by professionals trained in ETP, via personalised education sessions; lifestyle-improvement and adaptive/psychosocial competencies are developed simultaneously.
  - Expected: `Les modifications progressives et durables des habitudes de vie s'appuient sur une démarche pédagogique, éducation thérapeutique du patient (ETP), mis`
  - Closest:  `2. **Pedagogical Approach:**
   *"Les modifications progressives et durables des habitudes de vie s’appuient sur une démarche pédagogique (ETP), mise `
- **HAS**: ETP allows patients to acquire and regularly mobilise self-care and adaptive competencies, reinforce and maintain them over time; complementary to the therapeutic strategy, it encourages the patient to take an active role in the care team.
  - Expected: `Une ETP permet aux patients d'acquérir et de mobiliser fréquemment des compétences d'autosoins et d'adaptation, de les renforcer et de les maintenir d`
  - Closest:  `2. **Pedagogical Approach:**
   *"Les modifications progressives et durables des habitudes de vie s’appuient sur une démarche pédagogique (ETP), mise `
- **HAS**: ETP is identified by the HAS Parcours de soins as one of the principal themes for the multi-professional coordinated care pathway, alongside adapted physical activity, nutritional management, CV-risk assessment, T2DM therapeutic strategy, CKD, foot risk and metabolic liver disease.
  - Expected: `l'activité physique adaptée, la prise en charge nutritionnelle, l'évaluation du risque cardiovasculaire, la stratégie thérapeutique du DT2, l'éducatio`
  - Closest:  `1. **Objectives of ETP (Section 4.4.1):**
   *"L’éducation thérapeutique est complémentaire de la stratégie thérapeutique. Elle s’inscrit dans le parc`

## Concordance confusion matrix

| expected \ predicted | high | partial | contradiction | other |
|---|---|---|---|---|
| high | 3 | 1 | 0 | 0 |
| partial | 1 | 4 | 0 | 0 |
| contradiction | 0 | 5 | 1 | 1 |

## Breakdowns

### By difficulty
- **easy** (4 questions): retrieval 11/15, concordance 3/4
- **medium** (8 questions): retrieval 30/37, concordance 3/7
- **hard** (5 questions): retrieval 21/21, concordance 2/5

### By expected concordance
- **high** (4 questions): retrieval 11/15, concordance correct 3/4
- **partial** (5 questions): retrieval 21/24, concordance correct 4/5
- **contradiction** (7 questions): retrieval 30/30, concordance correct 1/7