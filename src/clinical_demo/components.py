"""Reusable Streamlit rendering components for the clinical guideline navigator.

Contains the per-dimension breakdown display and the eval comparison block.
Both are used in Demo mode and Eval mode respectively.
"""

import streamlit as st

from clinical_demo.models import DIMENSIONS

# Badge styling for dimension assessments
ASSESSMENT_BADGES = {
    "agree": (":green[AGREE]", ":white_check_mark:"),
    "partial_agree": (":orange[PARTIAL]", ":large_orange_diamond:"),
    "disagree": (":red[DISAGREE]", ":x:"),
    "not_applicable": ("N/A", ":heavy_minus_sign:"),
}

CONCORDANCE_COLORS = {
    "high": "green",
    "partial": "orange",
    "low": "red",
    "contradiction": "red",
}


def render_concordance_banner(concordance: dict) -> None:
    """Render the top-level concordance score banner.

    Args:
        concordance: The concordance dict from the workflow result.
    """
    score = concordance.get("score", "unknown")
    color = CONCORDANCE_COLORS.get(score, "gray")
    st.markdown(f"### Concordance: :{color}[{score.upper()}]")
    st.caption(
        "Produced by deterministic aggregation of the per-dimension assessments below."
    )


def render_dimension_breakdown(concordance: dict, expanded: bool = True) -> None:
    """Render the per-dimension concordance breakdown.

    Shows each of the 5 dimensions with its assessment badge and reasoning.

    Args:
        concordance: The concordance dict from the workflow result, containing
            a "dimensions" field with per-dimension assessment and reasoning.
        expanded: Whether the expander is open by default.
    """
    dimensions = concordance.get("dimensions", {})
    if not dimensions:
        return

    with st.expander("Concordance breakdown", expanded=expanded):
        for dim_name in DIMENSIONS:
            dim = dimensions.get(dim_name, {})
            assessment = (
                dim.get("assessment", "not_applicable")
                if isinstance(dim, dict)
                else "not_applicable"
            )
            reasoning = dim.get("reasoning", "") if isinstance(dim, dict) else ""

            badge_text, badge_icon = ASSESSMENT_BADGES.get(
                assessment, ("?", ":question:")
            )
            col_name, col_badge, col_reason = st.columns([2, 1, 5])
            with col_name:
                st.markdown(f"**{dim_name}**")
            with col_badge:
                st.markdown(f"{badge_icon} {badge_text}")
            with col_reason:
                if reasoning:
                    st.caption(reasoning)


def compute_eval_comparison(
    system_dimensions: dict,
    expected_dimensions: dict,
    system_score: str,
    expected_concordance: str,
) -> dict:
    """Compute level-1 and level-2 match/miss for a single question.

    Pure Python; no Streamlit dependency. Suitable for unit testing.

    Args:
        system_dimensions: The system's per-dimension output (from workflow result).
        expected_dimensions: The expected per-dimension assessments (from ground truth).
        system_score: The system's final concordance label.
        expected_concordance: The expected concordance label from ground truth.

    Returns:
        Dict with:
            per_dimension: list of {name, system, expected, match} dicts
            l1_match: bool (final label match)
            l2_matches: int
            l2_total: int
    """
    per_dimension = []
    l2_matches = 0
    l2_total = 0

    for dim_name in DIMENSIONS:
        expected_dim = expected_dimensions.get(dim_name)
        if expected_dim is None:
            continue

        expected_val = (
            expected_dim.assessment
            if hasattr(expected_dim, "assessment")
            else expected_dim.get("assessment", "")
        )
        system_dim = system_dimensions.get(dim_name, {})
        system_val = (
            system_dim.get("assessment", "missing")
            if isinstance(system_dim, dict)
            else "missing"
        )

        matched = system_val == expected_val
        per_dimension.append(
            {
                "name": dim_name,
                "system": system_val,
                "expected": expected_val,
                "match": matched,
            }
        )
        l2_total += 1
        if matched:
            l2_matches += 1

    l1_match = system_score == expected_concordance

    return {
        "per_dimension": per_dimension,
        "l1_match": l1_match,
        "l1_system": system_score,
        "l1_expected": expected_concordance,
        "l2_matches": l2_matches,
        "l2_total": l2_total,
    }


def render_eval_comparison(comparison: dict) -> None:
    """Render the eval comparison block in the Streamlit UI.

    Shows per-dimension match/miss table, level-1 label match, and level-2 accuracy.

    Args:
        comparison: The output of compute_eval_comparison.
    """
    with st.expander("Evaluation comparison", expanded=True):
        # Per-dimension table
        for dim in comparison["per_dimension"]:
            icon = ":white_check_mark:" if dim["match"] else ":x:"
            status = "MATCH" if dim["match"] else "MISS"
            col_name, col_sys, col_exp, col_status = st.columns([2, 2, 2, 1])
            with col_name:
                st.markdown(f"**{dim['name']}**")
            with col_sys:
                st.text(f"system: {dim['system']}")
            with col_exp:
                st.text(f"expected: {dim['expected']}")
            with col_status:
                st.markdown(f"{icon} {status}")

        st.divider()

        # Level 1
        l1_icon = ":white_check_mark:" if comparison["l1_match"] else ":x:"
        st.markdown(
            f"**Level 1** (final label): "
            f"{comparison['l1_system']} = {comparison['l1_expected']} {l1_icon}"
        )

        # Level 2
        l2_pct = (
            f"{comparison['l2_matches'] / comparison['l2_total']:.0%}"
            if comparison["l2_total"] > 0
            else "n/a"
        )
        st.markdown(
            f"**Level 2** (dimensions matched): "
            f"{comparison['l2_matches']} / {comparison['l2_total']} ({l2_pct})"
        )
