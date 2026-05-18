"""Deterministic evaluation metrics. No LLM-as-judge."""

import os
import re

from mistralai.client import Mistral

from clinical_demo.eval.loader import EvalQuestion

# q15 IQWiG tolerance: accept either §1.3.3 or §1.5.2.1
Q15_IQWIG_ALT_SECTIONS = {"§1.3.3", "§1.5.2.1"}


def _normalize(text: str) -> str:
    """Normalize whitespace, hyphens, and case for fuzzy matching."""
    text = text.lower()
    text = re.sub(r"[\s\u00a0]+", " ", text)  # collapse whitespace
    text = re.sub(r"[''`]", "'", text)  # normalize quotes
    text = re.sub(r"[" "«»]", '"', text)
    text = text.strip()
    return text


def _contains_quote(chunks: list[str], quote: str) -> tuple[bool, str | None]:
    """Check if any chunk contains the quote (normalized). Returns (found, closest_chunk)."""
    norm_quote = _normalize(quote)
    best_overlap = 0
    closest = None

    for chunk in chunks:
        norm_chunk = _normalize(chunk)
        if norm_quote in norm_chunk:
            return True, chunk

        # Track best partial overlap for failure reporting
        words = norm_quote.split()
        overlap = sum(1 for w in words if w in norm_chunk)
        if overlap > best_overlap:
            best_overlap = overlap
            closest = chunk

    return False, closest


def _embedding_similarity(
    quote: str, chunks: list[str], threshold: float = 0.85
) -> tuple[bool, str | None]:
    """Fallback: check cosine similarity via Mistral embeddings API."""
    try:
        client = Mistral(api_key=os.environ["MISTRAL_API_KEY"])

        all_texts = [quote] + chunks
        resp = client.embeddings.create(model="mistral-embed", inputs=all_texts)
        vecs = [d.embedding for d in resp.data]
        quote_vec = vecs[0]

        best_sim = 0.0
        best_chunk = None
        for i, chunk_vec in enumerate(vecs[1:], 0):
            dot = sum(a * b for a, b in zip(quote_vec, chunk_vec))
            mag_a = sum(a * a for a in quote_vec) ** 0.5
            mag_b = sum(b * b for b in chunk_vec) ** 0.5
            sim = dot / (mag_a * mag_b) if mag_a and mag_b else 0
            if sim > best_sim:
                best_sim = sim
                best_chunk = chunks[i]

        return best_sim >= threshold, best_chunk
    except Exception:
        return False, None


def compute_retrieval_recall(
    question: EvalQuestion,
    result: dict,
) -> dict:
    """Compute retrieval recall per jurisdiction and overall.

    For each expected key point, checks whether any retrieved chunk contains
    the verbatim quote (normalised substring match), falling back to embedding
    similarity (cosine >= 0.85) if no substring match is found.

    Args:
        question: The eval question with expected key points.
        result: The workflow result dict containing jurisdiction_results.

    Returns:
        Dict with "per_jurisdiction" (found, total, misses per jurisdiction),
        "overall_found", and "overall_total".
    """
    jurisdiction_results = result.get("workflow_result", {}).get(
        "jurisdiction_results", []
    )

    # Build lookup: workflow jurisdiction key -> retrieved chunks
    chunks_by_jur = {}
    for jr in jurisdiction_results:
        wf_key = jr["jurisdiction"]
        chunks_by_jur[wf_key] = jr.get("retrieved_chunks", [])

    # Reverse map: eval key -> workflow key
    jur_map = {"NICE": "nice-uk", "HAS": "has-france", "IQWIG": "iqwig-germany"}

    per_jur = {}
    overall_found = 0
    overall_total = 0

    for eval_jur, key_points in question.expected_key_points.items():
        wf_key = jur_map.get(eval_jur, "")
        chunks = chunks_by_jur.get(wf_key, [])

        found = 0
        total = len(key_points)
        misses = []

        for kp in key_points:
            quote = kp.citation.quote

            # Special case: not_addressed_explicitly — accept §1.5.9 retrieval
            if kp.presence == "not_addressed_explicitly":
                section_ref = kp.citation.section
                section_found = any(
                    section_ref.lower() in _normalize(c) for c in chunks
                )
                if section_found:
                    found += 1
                    continue

            # q15 IQWiG tolerance: accept §1.3.3 or §1.5.2.1 chunks
            is_q15_iqwig = (
                question.id == "q15_hba1c_measurement_frequency" and eval_jur == "IQWIG"
            )

            # Primary: substring containment
            hit, closest = _contains_quote(chunks, quote)
            if hit:
                found += 1
                continue

            # q15 tolerance: try matching just the section reference
            if is_q15_iqwig:
                alt_hit = any(
                    any(s.lower() in _normalize(c) for s in Q15_IQWIG_ALT_SECTIONS)
                    for c in chunks
                )
                if alt_hit:
                    found += 1
                    continue

            # Fallback: embedding similarity
            emb_hit, emb_closest = _embedding_similarity(quote, chunks)
            if emb_hit:
                found += 1
                continue

            misses.append(
                {
                    "claim": kp.claim,
                    "expected_quote": quote[:150],
                    "closest_chunk": (closest or "")[:150],
                }
            )

        per_jur[eval_jur] = {"found": found, "total": total, "misses": misses}
        overall_found += found
        overall_total += total

    return {
        "per_jurisdiction": per_jur,
        "overall_found": overall_found,
        "overall_total": overall_total,
    }


def compute_citation_faithfulness(
    question: EvalQuestion,
    result: dict,
) -> dict:
    """Check whether summary sentences are supported by retrieved chunks.

    Splits each summary into sentences, extracts substantive tokens and
    numbers, and checks overlap against the retrieved chunks. A sentence
    is supported if at least 50% of its extracted terms appear in the chunks.

    Args:
        question: The eval question (used for jurisdiction mapping).
        result: The workflow result dict containing jurisdiction_results.

    Returns:
        Dict with "per_jurisdiction" (supported, total per jurisdiction),
        "overall_supported", and "overall_total".
    """
    jurisdiction_results = result.get("workflow_result", {}).get(
        "jurisdiction_results", []
    )
    jur_map = {"NICE": "nice-uk", "HAS": "has-france", "IQWIG": "iqwig-germany"}

    # Stopwords (minimal set)
    stops = {
        "the",
        "a",
        "an",
        "is",
        "are",
        "was",
        "were",
        "be",
        "been",
        "being",
        "have",
        "has",
        "had",
        "do",
        "does",
        "did",
        "will",
        "would",
        "shall",
        "should",
        "may",
        "might",
        "can",
        "could",
        "and",
        "but",
        "or",
        "nor",
        "not",
        "no",
        "so",
        "if",
        "then",
        "than",
        "that",
        "this",
        "these",
        "those",
        "it",
        "its",
        "for",
        "from",
        "with",
        "without",
        "to",
        "of",
        "in",
        "on",
        "at",
        "by",
        "as",
        "into",
        "about",
        "also",
        "more",
        "which",
        "who",
        "whom",
        "when",
        "where",
        "what",
        "how",
        "each",
        "their",
        "they",
        "them",
        "such",
        "both",
        "all",
        "any",
        "some",
    }

    per_jur = {}
    overall_supported = 0
    overall_total = 0

    for jr in jurisdiction_results:
        wf_key = jr["jurisdiction"]
        eval_key = next((k for k, v in jur_map.items() if v == wf_key), wf_key)
        summary = jr.get("summary", "")
        chunks = jr.get("retrieved_chunks", [])

        if not summary:
            per_jur[eval_key] = {"supported": 0, "total": 0}
            continue

        # Split into sentences
        sentences = [
            s.strip() for s in re.split(r"[.!?]+", summary) if len(s.strip()) > 10
        ]
        chunks_text = _normalize(" ".join(chunks))

        supported = 0
        for sentence in sentences:
            # Extract numbers
            numbers = set(re.findall(r"\d+\.?\d*%?", sentence))
            # Extract substantive tokens
            tokens = {
                w.lower()
                for w in re.findall(r"\b\w+\b", sentence)
                if len(w) > 4 and w.lower() not in stops
            }

            check_items = numbers | tokens
            if not check_items:
                supported += 1  # trivial sentence
                continue

            matches = sum(1 for item in check_items if item in chunks_text)
            if matches / len(check_items) >= 0.5:
                supported += 1

        per_jur[eval_key] = {"supported": supported, "total": len(sentences)}
        overall_supported += supported
        overall_total += len(sentences)

    return {
        "per_jurisdiction": per_jur,
        "overall_supported": overall_supported,
        "overall_total": overall_total,
    }


def compute_concordance_accuracy(
    question: EvalQuestion,
    result: dict,
) -> dict | None:
    """Exact match between predicted and expected concordance label.

    Args:
        question: The eval question with the expected concordance label.
        result: The workflow result dict containing the concordance assessment.

    Returns:
        Dict with "expected", "predicted", and "correct" fields.
        None if expected_concordance is "not_applicable".
    """
    if question.expected_concordance == "not_applicable":
        return None

    concordance = result.get("workflow_result", {}).get("concordance", {})
    predicted = concordance.get("score", "unknown")

    return {
        "expected": question.expected_concordance,
        "predicted": predicted,
        "correct": predicted == question.expected_concordance,
    }
