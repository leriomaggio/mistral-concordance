"""Download real clinical guideline documents from official sources.

Saves raw files to data/raw/{jurisdiction}/ for later ingestion into
Mistral Libraries. Logs every fetch attempt with success/failure status.

Usage:
    uv run python scripts/fetch_corpus.py [--jurisdiction nice-uk|has-france|iqwig-germany]
    uv run python scripts/fetch_corpus.py  # fetches all jurisdictions
"""

import argparse
import re
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

import httpx

BASE_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = BASE_DIR / "data" / "raw"

# Delay between HTTP requests (seconds)
REQUEST_DELAY = 1.5


@dataclass
class Document:
    id: str
    title: str
    source_url: str
    pdf_url: str = (
        ""  # Direct PDF URL (for JS-rendered sites where we can't extract from HTML)
    )
    filename: str = ""
    jurisdiction: str = ""


@dataclass
class FetchResult:
    doc: Document
    status: str  # "fetched", "failed", "skipped"
    detail: str = ""
    local_path: str = ""


# ---------------------------------------------------------------------------
# NICE (UK) document manifest
# ---------------------------------------------------------------------------
NICE_DOCS = [
    Document(
        id="NG28",
        title="Type 2 diabetes in adults: management",
        source_url="https://www.nice.org.uk/guidance/ng28",
    ),
    Document(
        id="QS209",
        title="Type 2 diabetes in adults (quality standard)",
        source_url="https://www.nice.org.uk/guidance/qs209",
    ),
    Document(
        id="TA924",
        title="Tirzepatide for treating type 2 diabetes",
        source_url="https://www.nice.org.uk/guidance/ta924",
    ),
    Document(
        id="TA877",
        title="Finerenone for treating CKD in type 2 diabetes",
        source_url="https://www.nice.org.uk/guidance/ta877",
    ),
    Document(
        id="TA583",
        title="Ertugliflozin with metformin and DPP-4 inhibitor for T2D",
        source_url="https://www.nice.org.uk/guidance/ta583",
    ),
    Document(
        id="TA572",
        title="Ertugliflozin as monotherapy or with metformin for T2D",
        source_url="https://www.nice.org.uk/guidance/ta572",
    ),
    Document(
        id="TA418",
        title="Dapagliflozin in triple therapy for T2D",
        source_url="https://www.nice.org.uk/guidance/ta418",
    ),
    Document(
        id="TA390",
        title="Canagliflozin, dapagliflozin and empagliflozin as monotherapies for T2D",
        source_url="https://www.nice.org.uk/guidance/ta390",
    ),
    Document(
        id="TA336",
        title="Empagliflozin in combination therapy for T2D",
        source_url="https://www.nice.org.uk/guidance/ta336",
    ),
    Document(
        id="TA288",
        title="Dapagliflozin in combination therapy for T2D",
        source_url="https://www.nice.org.uk/guidance/ta288",
    ),
]

# ---------------------------------------------------------------------------
# HAS (France) document manifest
# ---------------------------------------------------------------------------
HAS_DOCS = [
    Document(
        id="HAS-RBP-DT2-2024",
        title="Strategie therapeutique du patient vivant avec un DT2 - Recommandations",
        source_url="https://www.has-sante.fr/jcms/p_3520364/fr/strategie-therapeutique-du-patient-vivant-avec-un-diabete-de-type-2-recommandations",
        pdf_url="https://www.has-sante.fr/upload/docs/application/pdf/2024-06/strategie_therapeutique_du_patient_vivant_avec_un_diabete_de_type_2_-_recommandations.pdf",
    ),
    Document(
        id="HAS-FICHE-SYNTHESE-DT2-2024",
        title="Strategie therapeutique du DT2 - Fiche de synthese",
        source_url="https://www.has-sante.fr/jcms/p_3520361/fr/strategie-therapeutique-du-patient-vivant-avec-un-diabete-de-type-2-fiche-de-synthese",
        pdf_url="https://www.has-sante.fr/upload/docs/application/pdf/2024-06/strategie_therapeutique_du_patient_vivant_avec_un_diabete_de_type_2_-_fiche_de_synthese.pdf",
    ),
    Document(
        id="HAS-GPS-DT2-2025",
        title="Parcours de soins du patient adulte vivant avec un DT2 - Guide",
        source_url="https://www.has-sante.fr/jcms/p_3634754/fr/parcours-de-soins-du-patient-adulte-vivant-avec-un-diabete-de-type-2",
        pdf_url="https://www.has-sante.fr/upload/docs/application/pdf/2025-07/parcours_de_soins_du_patient_adulte_vivant_avec_un_diabete_de_type_2_-_guide_2025-07-15_16-42-8_797.pdf",
    ),
    Document(
        id="HAS-NOTE-CADRAGE-DT2",
        title="Strategie therapeutique du DT2 - Note de cadrage",
        source_url="https://www.has-sante.fr/jcms/p_3191108/fr/strategie-therapeutique-du-diabete-du-type-2-fiche-memo-et-parcours-de-soins-integres-note-de-cadrage",
        pdf_url="https://www.has-sante.fr/upload/docs/application/pdf/2020-06/strategie_therapeutique_du_diabete_du_type_2_-_fiche_memo_et_parcours_de_soins_integres_-_note_de_cadrage.pdf",
    ),
    Document(
        id="HAS-PRESENTATION-DT2-2024",
        title="Strategie therapeutique du DT2 - Presentation",
        source_url="https://www.has-sante.fr/jcms/p_3520364/fr/strategie-therapeutique-du-patient-vivant-avec-un-diabete-de-type-2-recommandations",
        pdf_url="https://www.has-sante.fr/upload/docs/application/pdf/2024-07/point_4_-_presentation_diabete.pdf",
    ),
]

# ---------------------------------------------------------------------------
# IQWiG / G-BA (Germany) document manifest
# ---------------------------------------------------------------------------
IQWIG_DOCS = [
    Document(
        id="GBA-DMP-DM2-2022",
        title="G-BA DMP Anforderungen Diabetes mellitus Typ 2 (Beschluss 2022)",
        source_url="https://www.g-ba.de/beschluesse/5503/",
        pdf_url="https://www.g-ba.de/downloads/39-261-5503/2022-06-16_DMP-A-RL_Aenderung-Anlage-1-2-8-Diabetes-mellitus_BAnz.pdf",
    ),
    Document(
        id="IQWIG-A23-112",
        title="Tirzepatid - Nutzenbewertung (Diabetes mellitus Typ 2)",
        source_url="https://www.iqwig.de/en/projects/a23-112.html",
        pdf_url="https://www.iqwig.de/download/a23-112_tirzepatid_nutzenbewertung-35a-sgb-v_v1-0.pdf",
    ),
    Document(
        id="IQWIG-A23-78",
        title="Empagliflozin - Nutzenbewertung (Diabetes mellitus Typ 2)",
        source_url="https://www.iqwig.de/projekte/a23-78.html",
        pdf_url="https://www.iqwig.de/download/a23-78_empagliflozin_nutzenbewertung-35a-sgb-v_v1-0.pdf",
    ),
    Document(
        id="IQWIG-A23-11",
        title="Dapagliflozin - Nutzenbewertung (Diabetes mellitus Typ 2)",
        source_url="https://www.iqwig.de/projekte/a19-53.html",
        pdf_url="https://www.iqwig.de/download/a23-11_dapagliflozin_nutzenbewertung-35a-sgb-v_v1-0.pdf",
    ),
    Document(
        id="IQWIG-A18-75",
        title="Semaglutid - Nutzenbewertung (Diabetes mellitus Typ 2)",
        source_url="https://www.iqwig.de/projekte/a18-75.html",
        pdf_url="https://www.iqwig.de/download/a18-75_semaglutid_nutzenbewertung-35a-sgb-v_v1-0.pdf",
    ),
    Document(
        id="IQWIG-A20-93",
        title="Semaglutid - Nutzenbewertung neue Erkenntnisse (Diabetes mellitus Typ 2)",
        source_url="https://www.iqwig.de/projekte/a20-93.html",
        pdf_url="https://www.iqwig.de/download/a20-93_semaglutid_kurzfassung_nutzenbewertung-35a-sgb-v_v1-0.pdf",
    ),
    Document(
        id="IQWIG-V24-11",
        title="Leitliniensynopse DMP Diabetes mellitus Typ 2 (Abschlussbericht)",
        source_url="https://www.g-ba.de/beschluesse/6870/",
        pdf_url="https://www.iqwig.de/download/v24-11_dmp-diabetes-mellitus-typ-2_abschlussbericht_v1-0.pdf",
    ),
]

JURISDICTIONS = {
    "nice-uk": NICE_DOCS,
    "has-france": HAS_DOCS,
    "iqwig-germany": IQWIG_DOCS,
}


def _make_client() -> httpx.Client:
    return httpx.Client(
        timeout=30,
        follow_redirects=True,
        headers={
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) clinical-demo-corpus-fetch/1.0",
            "Accept": "text/html,application/pdf,application/xhtml+xml,*/*",
        },
    )


def _extract_nice_pdf_url(html: str, guidance_id: str) -> str | None:
    """Extract the PDF download URL from a NICE guidance overview page."""
    # Pattern: /guidance/{id}/resources/{slug}-pdf-{number}
    pattern = rf'/guidance/{guidance_id.lower()}/resources/[^"\']+?-pdf-\d+'
    match = re.search(pattern, html, re.IGNORECASE)
    if match:
        return "https://www.nice.org.uk" + match.group(0)
    return None


def _extract_has_pdf_url(html: str) -> str | None:
    """Try to extract a PDF link from an HAS page."""
    # HAS PDF links often contain /upload/docs/application/pdf/
    patterns = [
        r'href="([^"]*?/upload/docs/application/pdf/[^"]+\.pdf)"',
        r'href="([^"]*?\.pdf)"',
    ]
    for pattern in patterns:
        match = re.search(pattern, html, re.IGNORECASE)
        if match:
            url = match.group(1)
            if not url.startswith("http"):
                url = "https://www.has-sante.fr" + url
            return url
    return None


def _extract_iqwig_pdf_url(html: str) -> str | None:
    """Try to extract a PDF link from an IQWiG project page."""
    patterns = [
        r'href="([^"]*?\.pdf)"',
        r'href="(/download/[^"]+)"',
    ]
    for pattern in patterns:
        match = re.search(pattern, html, re.IGNORECASE)
        if match:
            url = match.group(1)
            if not url.startswith("http"):
                url = "https://www.iqwig.de" + url
            return url
    return None


def fetch_nice(doc: Document, client: httpx.Client, out_dir: Path) -> FetchResult:
    """Fetch a NICE guidance PDF."""
    # Step 1: get the guidance overview page
    resp = client.get(doc.source_url)
    if resp.status_code != 200:
        return FetchResult(doc, "failed", f"Overview page returned {resp.status_code}")

    # Step 2: extract PDF URL
    pdf_url = _extract_nice_pdf_url(resp.text, doc.id)
    if not pdf_url:
        return FetchResult(doc, "failed", "Could not find PDF link on overview page")

    time.sleep(REQUEST_DELAY)

    # Step 3: download PDF
    pdf_resp = client.get(pdf_url)
    if pdf_resp.status_code != 200:
        return FetchResult(
            doc, "failed", f"PDF download returned {pdf_resp.status_code}: {pdf_url}"
        )

    content_type = pdf_resp.headers.get("content-type", "")
    if "pdf" not in content_type and len(pdf_resp.content) < 1000:
        return FetchResult(
            doc, "failed", f"Response not a PDF (content-type: {content_type})"
        )

    filename = f"nice_{doc.id.lower()}.pdf"
    path = out_dir / filename
    path.write_bytes(pdf_resp.content)

    size_kb = len(pdf_resp.content) / 1024
    return FetchResult(doc, "fetched", f"{size_kb:.0f} KB", str(path))


def _fetch_direct_pdf(
    doc: Document, client: httpx.Client, out_dir: Path, prefix: str
) -> FetchResult:
    """Download a PDF from a known direct URL."""
    pdf_url = doc.pdf_url
    if not pdf_url:
        return FetchResult(doc, "failed", "No direct PDF URL configured")

    pdf_resp = client.get(pdf_url)
    if pdf_resp.status_code != 200:
        return FetchResult(
            doc, "failed", f"PDF download returned {pdf_resp.status_code}: {pdf_url}"
        )

    content_type = pdf_resp.headers.get("content-type", "")
    if "pdf" not in content_type and len(pdf_resp.content) < 1000:
        return FetchResult(
            doc, "failed", f"Response not a PDF (content-type: {content_type})"
        )

    filename = f"{prefix}_{doc.id.lower()}.pdf"
    path = out_dir / filename
    path.write_bytes(pdf_resp.content)

    size_kb = len(pdf_resp.content) / 1024
    return FetchResult(doc, "fetched", f"{size_kb:.0f} KB", str(path))


def fetch_has(doc: Document, client: httpx.Client, out_dir: Path) -> FetchResult:
    """Fetch an HAS document PDF (uses direct URL — HAS site is JS-rendered)."""
    return _fetch_direct_pdf(doc, client, out_dir, "has")


def fetch_iqwig(doc: Document, client: httpx.Client, out_dir: Path) -> FetchResult:
    """Fetch an IQWiG/G-BA document PDF (uses direct URL)."""
    prefix = "gba" if "g-ba.de" in (doc.pdf_url or "") else "iqwig"
    return _fetch_direct_pdf(doc, client, out_dir, prefix)


FETCH_FNS = {
    "nice-uk": fetch_nice,
    "has-france": fetch_has,
    "iqwig-germany": fetch_iqwig,
}


def fetch_jurisdiction(jurisdiction: str) -> list[FetchResult]:
    docs = JURISDICTIONS[jurisdiction]
    out_dir = RAW_DIR / jurisdiction
    out_dir.mkdir(parents=True, exist_ok=True)
    fetch_fn = FETCH_FNS[jurisdiction]
    results = []

    print(f"\n{'='*60}")
    print(f"  {jurisdiction.upper()} — {len(docs)} documents")
    print(f"{'='*60}")

    client = _make_client()
    for doc in docs:
        print(f"\n  [{doc.id}] {doc.title}")
        print(f"    URL: {doc.source_url}")
        try:
            result = fetch_fn(doc, client, out_dir)
        except Exception as e:
            result = FetchResult(doc, "failed", f"Exception: {e}")

        if result.status == "fetched":
            print(f"    -> FETCHED ({result.detail}) -> {result.local_path}")
        else:
            print(f"    -> FAILED: {result.detail}")

        results.append(result)
        time.sleep(REQUEST_DELAY)

    client.close()
    return results


def print_summary(all_results: dict[str, list[FetchResult]]):
    print(f"\n\n{'='*60}")
    print("  SUMMARY")
    print(f"{'='*60}")

    total_fetched = 0
    total_failed = 0

    for jurisdiction, results in all_results.items():
        fetched = [r for r in results if r.status == "fetched"]
        failed = [r for r in results if r.status == "failed"]
        total_fetched += len(fetched)
        total_failed += len(failed)

        print(f"\n  {jurisdiction}: {len(fetched)} fetched, {len(failed)} failed")
        for r in failed:
            print(f"    FAILED: [{r.doc.id}] {r.doc.title}")
            print(f"            {r.detail}")

    print(f"\n  TOTAL: {total_fetched} fetched, {total_failed} failed")


def main():
    parser = argparse.ArgumentParser(description="Fetch clinical guideline corpus")
    parser.add_argument(
        "--jurisdiction",
        "-j",
        choices=list(JURISDICTIONS.keys()),
        help="Fetch only this jurisdiction (default: all)",
    )
    args = parser.parse_args()

    targets = [args.jurisdiction] if args.jurisdiction else list(JURISDICTIONS.keys())
    all_results = {}

    for jurisdiction in targets:
        all_results[jurisdiction] = fetch_jurisdiction(jurisdiction)

    print_summary(all_results)


if __name__ == "__main__":
    main()
