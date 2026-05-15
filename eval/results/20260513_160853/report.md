# Evaluation Report -- 2026-05-13 16:10

## Aggregate
- Retrieval recall: 8/8 expected key points found
- Citation faithfulness: 13/20 summary sentences supported
- Concordance accuracy: 1/2 correct
- Total runtime: 119s (2 questions)

## Per-question results

| id | difficulty | expected | predicted | retrieval | faithfulness | concordance | time |
|---|---|---|---|---|---|---|---|
| q01_initial_pharmacotherapy_no_comorbidity | medium | contradiction | partial | 5/5 | 3/9 | False | 53.6s |
| q07_sglt2_in_heart_failure | easy | high | high | 3/3 | 10/11 | True | 65.6s |

## Concordance confusion matrix

| expected \ predicted | high | partial | contradiction | other |
|---|---|---|---|---|
| high | 1 | 0 | 0 | 0 |
| partial | 0 | 0 | 0 | 0 |
| contradiction | 0 | 1 | 0 | 0 |

## Breakdowns

### By difficulty
- **easy** (1 questions): retrieval 3/3, concordance 1/1
- **medium** (1 questions): retrieval 5/5, concordance 0/1

### By expected concordance
- **high** (1 questions): retrieval 3/3, concordance correct 1/1
- **contradiction** (1 questions): retrieval 5/5, concordance correct 0/1