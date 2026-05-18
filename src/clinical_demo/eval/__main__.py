"""Evaluation harness entrypoint.

Usage:
    uv run python -m clinical_demo.eval                         # v1 ground truth
    uv run python -m clinical_demo.eval --version v2            # v2 ground truth (level 1 + level 2)
    uv run python -m clinical_demo.eval --questions q07,q14     # subset
"""

import argparse
import os
from datetime import datetime

from dotenv import load_dotenv

load_dotenv(override=True)

from clinical_demo.eval.loader import load_question_set
from clinical_demo.eval.report import generate_report, generate_report_v2
from clinical_demo.eval.runner import run_eval
from clinical_demo.settings import _find_project_root


def main():
    """Parse arguments, run the evaluation, and generate the report."""
    parser = argparse.ArgumentParser(description="Run evaluation harness")
    parser.add_argument(
        "--questions",
        "-q",
        help="Comma-separated question ID prefixes to run (e.g. q07,q14). Default: all.",
    )
    parser.add_argument(
        "--version",
        "-v",
        choices=["v1", "v2"],
        default="v2",
        help="Ground truth version to use. v2 includes per-dimension scoring. Default: v2.",
    )
    args = parser.parse_args()

    project_root = _find_project_root()
    eval_dir = project_root / "eval"
    deployment_name = os.environ.get("DEPLOYMENT_NAME", "clinical-guideline-demo")

    print(f"Loading question set ({args.version})...")
    qs = load_question_set(eval_dir, version=args.version)
    questions = qs.questions

    if args.questions:
        prefixes = [p.strip() for p in args.questions.split(",")]
        questions = [q for q in questions if any(q.id.startswith(p) for p in prefixes)]
        print(f"Filtered to {len(questions)} questions: {[q.id for q in questions]}")
    else:
        print(f"Running all {len(questions)} questions")

    # Create timestamped results directory
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    results_dir = eval_dir / "results" / ts
    results_dir.mkdir(parents=True, exist_ok=True)

    print(f"Results directory: {results_dir}")
    print(f"Deployment: {deployment_name}")
    print()

    # Run
    results = run_eval(questions, results_dir, deployment_name)

    # Report
    if args.version == "v2":
        report_path = results_dir / "report_v2.md"
        report = generate_report_v2(questions, results, report_path)
    else:
        report_path = results_dir / "report.md"
        report = generate_report(questions, results, report_path)

    print(f"\nReport written to: {report_path}")
    print()
    print(report)


if __name__ == "__main__":
    main()
