"""Generate markdown evaluation report."""

from collections import defaultdict
from datetime import datetime
from pathlib import Path

from clinical_demo.eval.loader import EvalQuestion
from clinical_demo.eval.metrics import (
    compute_concordance_accuracy,
    compute_citation_faithfulness,
    compute_retrieval_recall,
)


def generate_report(
    questions: list[EvalQuestion],
    results: list[dict],
    report_path: Path,
) -> str:
    """Compute all metrics and write a markdown evaluation report.

    Args:
        questions: The eval questions that were run.
        results: Per-question result dicts from the runner (same order as questions).
        report_path: Path to write the markdown report to.

    Returns:
        The full report text as a string.
    """
    rows = []
    total_retrieval_found = 0
    total_retrieval_total = 0
    total_faith_supported = 0
    total_faith_total = 0
    concordance_correct = 0
    concordance_total = 0
    confusion: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))

    # Per-difficulty and per-concordance accumulators
    by_difficulty: dict[str, list] = defaultdict(list)
    by_concordance: dict[str, list] = defaultdict(list)

    for question, result in zip(questions, results):
        if result.get("error") or not result.get("workflow_result"):
            rows.append({
                "id": question.id,
                "difficulty": question.difficulty,
                "expected": question.expected_concordance,
                "predicted": "ERROR",
                "retrieval": "n/a",
                "faithfulness": "n/a",
                "concordance_ok": "n/a",
                "elapsed": result.get("elapsed_seconds", 0),
                "misses": [],
            })
            continue

        # Retrieval recall
        recall = compute_retrieval_recall(question, result)
        total_retrieval_found += recall["overall_found"]
        total_retrieval_total += recall["overall_total"]

        # Citation faithfulness
        faith = compute_citation_faithfulness(question, result)
        total_faith_supported += faith["overall_supported"]
        total_faith_total += faith["overall_total"]

        # Concordance accuracy
        conc = compute_concordance_accuracy(question, result)
        if conc is not None:
            concordance_total += 1
            if conc["correct"]:
                concordance_correct += 1
            confusion[conc["expected"]][conc["predicted"]] += 1

        predicted_label = conc["predicted"] if conc else "n/a"
        conc_ok = conc["correct"] if conc else "n/a"

        retrieval_str = f"{recall['overall_found']}/{recall['overall_total']}"
        faith_str = f"{faith['overall_supported']}/{faith['overall_total']}"

        # Collect misses for failure analysis
        misses = []
        for jur, jur_data in recall["per_jurisdiction"].items():
            for miss in jur_data.get("misses", []):
                misses.append({**miss, "jurisdiction": jur})

        row = {
            "id": question.id,
            "difficulty": question.difficulty,
            "expected": question.expected_concordance,
            "predicted": predicted_label,
            "retrieval": retrieval_str,
            "faithfulness": faith_str,
            "concordance_ok": conc_ok,
            "elapsed": result.get("elapsed_seconds", 0),
            "misses": misses,
        }
        rows.append(row)
        by_difficulty[question.difficulty].append(row)
        if question.expected_concordance != "not_applicable":
            by_concordance[question.expected_concordance].append(row)

    # Build report
    lines = []
    ts = datetime.now().strftime("%Y-%m-%d %H:%M")
    lines.append(f"# Evaluation Report -- {ts}")
    lines.append("")

    # Aggregate
    lines.append("## Aggregate")
    lines.append(f"- Retrieval recall: {total_retrieval_found}/{total_retrieval_total} expected key points found")
    lines.append(f"- Citation faithfulness: {total_faith_supported}/{total_faith_total} summary sentences supported")
    lines.append(f"- Concordance accuracy: {concordance_correct}/{concordance_total} correct")
    total_time = sum(r.get("elapsed", 0) for r in rows)
    lines.append(f"- Total runtime: {total_time:.0f}s ({len(rows)} questions)")
    lines.append("")

    # Per-question table
    lines.append("## Per-question results")
    lines.append("")
    lines.append("| id | difficulty | expected | predicted | retrieval | faithfulness | concordance | time |")
    lines.append("|---|---|---|---|---|---|---|---|")
    for row in rows:
        conc_cell = str(row["concordance_ok"]) if row["concordance_ok"] != "n/a" else "skip"
        lines.append(
            f"| {row['id']} | {row['difficulty']} | {row['expected']} | {row['predicted']} "
            f"| {row['retrieval']} | {row['faithfulness']} | {conc_cell} | {row['elapsed']}s |"
        )
    lines.append("")

    # Failure analysis
    all_misses = [m for row in rows for m in row.get("misses", [])]
    if all_misses:
        lines.append("## Failure analysis")
        lines.append("")
        for row in rows:
            if not row["misses"]:
                continue
            lines.append(f"### {row['id']}")
            for miss in row["misses"]:
                lines.append(f"- **{miss['jurisdiction']}**: {miss['claim']}")
                lines.append(f"  - Expected: `{miss['expected_quote']}`")
                lines.append(f"  - Closest:  `{miss['closest_chunk']}`")
            lines.append("")

    # Confusion matrix
    if confusion:
        labels = ["high", "partial", "contradiction"]
        lines.append("## Concordance confusion matrix")
        lines.append("")
        lines.append("| expected \\ predicted | " + " | ".join(labels) + " | other |")
        lines.append("|---|" + "---|" * (len(labels) + 1))
        for exp in labels:
            cells = [str(confusion[exp].get(p, 0)) for p in labels]
            other = sum(v for k, v in confusion[exp].items() if k not in labels)
            lines.append(f"| {exp} | " + " | ".join(cells) + f" | {other} |")
        lines.append("")

    # Breakdowns
    lines.append("## Breakdowns")
    lines.append("")
    lines.append("### By difficulty")
    for diff in ["easy", "medium", "hard"]:
        diff_rows = by_difficulty.get(diff, [])
        if not diff_rows:
            continue
        r_found = sum(int(r["retrieval"].split("/")[0]) for r in diff_rows if r["retrieval"] != "n/a")
        r_total = sum(int(r["retrieval"].split("/")[1]) for r in diff_rows if r["retrieval"] != "n/a")
        conc_ok = sum(1 for r in diff_rows if r["concordance_ok"] is True)
        conc_tot = sum(1 for r in diff_rows if r["concordance_ok"] is not True and r["concordance_ok"] != "n/a") + conc_ok
        lines.append(f"- **{diff}** ({len(diff_rows)} questions): retrieval {r_found}/{r_total}, concordance {conc_ok}/{conc_tot}")

    lines.append("")
    lines.append("### By expected concordance")
    for conc_label in ["high", "partial", "contradiction"]:
        conc_rows = by_concordance.get(conc_label, [])
        if not conc_rows:
            continue
        r_found = sum(int(r["retrieval"].split("/")[0]) for r in conc_rows if r["retrieval"] != "n/a")
        r_total = sum(int(r["retrieval"].split("/")[1]) for r in conc_rows if r["retrieval"] != "n/a")
        conc_ok = sum(1 for r in conc_rows if r["concordance_ok"] is True)
        lines.append(f"- **{conc_label}** ({len(conc_rows)} questions): retrieval {r_found}/{r_total}, concordance correct {conc_ok}/{len(conc_rows)}")

    report_text = "\n".join(lines)
    report_path.write_text(report_text)
    return report_text
