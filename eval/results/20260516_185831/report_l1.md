# Evaluation Report -- 2026-05-16 19:01

## Aggregate
- Retrieval recall: 5/6 expected key points found
- Citation faithfulness: 18/27 summary sentences supported
- Concordance accuracy: 1/2 correct
- Total runtime: 150s (2 questions)

## Per-question results

| id | difficulty | expected | predicted | retrieval | faithfulness | concordance | time |
|---|---|---|---|---|---|---|---|
| q07_sglt2_in_heart_failure | easy | high | partial | 2/3 | 9/16 | False | 78.0s |
| q08_sglt2_in_hf_ef_threshold_and_drug | hard | partial | partial | 3/3 | 9/11 | True | 72.0s |

## Failure analysis

### q07_sglt2_in_heart_failure
- **IQWIG**: For patients with heart failure with LVEF <40%, give metformin + dapagliflozin (primary) or metformin + empagliflozin (secondary), regardless of HbA1c value and in addition to standard heart-failure therapy.
  - Expected: `Diese Patientinnen und Patienten sollten primär, d.h. unabhängig vom HbA1c-Wert und zusätzlich zur Standardtherapie, eine Kombinationstherapie aus Met`
  - Closest:  `**In persons with T2D and established HF (regardless of ejection fraction, background glucose-lowering or HF therapies, or A1C), use SGLT2is with prov`

## Concordance confusion matrix

| expected \ predicted | high | partial | contradiction | other |
|---|---|---|---|---|
| high | 0 | 1 | 0 | 0 |
| partial | 0 | 1 | 0 | 0 |
| contradiction | 0 | 0 | 0 | 0 |

## Breakdowns

### By difficulty
- **easy** (1 questions): retrieval 2/3, concordance 0/1
- **hard** (1 questions): retrieval 3/3, concordance 1/1

### By expected concordance
- **high** (1 questions): retrieval 2/3, concordance correct 0/1
- **partial** (1 questions): retrieval 3/3, concordance correct 1/1