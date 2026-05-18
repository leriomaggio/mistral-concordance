"""Upload raw documents to v2 Mistral Libraries and create per-jurisdiction agents.

Reads PDFs from data/raw/{jurisdiction}/, creates a new Library per jurisdiction,
uploads all documents, then creates an agent with DocumentLibraryTool attached.

Prints JURISDICTIONS_CONFIG_V2 JSON for .env at the end.

Usage:
    uv run python scripts/ingest_corpus.py [--jurisdiction nice-uk|has-france|iqwig-germany]
    uv run python scripts/ingest_corpus.py  # ingests all jurisdictions
"""

import argparse
import functools
import json
import os
import sys
import time
from dataclasses import dataclass
from pathlib import Path

# Force unbuffered output so progress is visible in background runs
print = functools.partial(print, flush=True)

from dotenv import load_dotenv
from mistralai.client import Mistral

load_dotenv(override=True)

BASE_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = BASE_DIR / "data" / "raw"

JURISDICTIONS = {
    "nice-uk": {
        "library_name": "guidelines-nice-uk-v2",
        "library_desc": "NICE clinical guidelines for Type 2 Diabetes (full PDFs)",
        "agent_name": "NICE UK T2D Retrieval v2",
        "agent_instructions": (
            "You are a clinical guideline retrieval assistant for UK NICE guidelines. "
            "Return the most relevant excerpts from the provided context verbatim. "
            "Do not interpret or answer the question."
        ),
    },
    "has-france": {
        "library_name": "guidelines-has-fr-v2",
        "library_desc": "HAS clinical guidelines for Type 2 Diabetes (full PDFs)",
        "agent_name": "HAS France T2D Retrieval v2",
        "agent_instructions": (
            "You are a clinical guideline retrieval assistant for French HAS guidelines. "
            "Return the most relevant excerpts from the provided context verbatim. "
            "Do not interpret or answer the question."
        ),
    },
    "iqwig-germany": {
        "library_name": "guidelines-iqwig-de-v2",
        "library_desc": "IQWiG/G-BA clinical guidelines for Type 2 Diabetes (full PDFs)",
        "agent_name": "IQWiG Germany T2D Retrieval v2",
        "agent_instructions": (
            "You are a clinical guideline retrieval assistant for German IQWiG/G-BA guidelines. "
            "Return the most relevant excerpts from the provided context verbatim. "
            "Do not interpret or answer the question."
        ),
    },
}

UPLOAD_DELAY = 120  # seconds between uploads (2 min — conservative for overnight run)
RATE_LIMIT_WAIT = 300  # seconds to wait on 429 before retrying (5 min)
MAX_RETRIES = 10  # generous retries for overnight run


@dataclass
class UploadResult:
    filename: str
    status: str  # "uploaded", "failed"
    detail: str = ""


def _get_existing_doc_names(client: Mistral, library_id: str) -> set[str]:
    """List documents already uploaded to a Library."""
    try:
        resp = client.beta.libraries.documents.list(library_id=library_id)
        return {doc.name for doc in resp.data if hasattr(doc, "name")}
    except Exception:
        return set()


def ingest_jurisdiction(
    client: Mistral, jurisdiction: str, resume_library_id: str | None = None
) -> dict | None:
    """Create a Library (or resume into existing), upload PDFs, create agent."""
    spec = JURISDICTIONS[jurisdiction]
    raw_dir = RAW_DIR / jurisdiction

    pdfs = sorted(raw_dir.glob("*.pdf"))
    if not pdfs:
        print(f"  No PDFs found in {raw_dir}")
        return None

    print(f"\n{'='*60}")
    print(f"  {jurisdiction.upper()} — {len(pdfs)} PDFs")
    print(f"{'='*60}")

    # 1. Create or resume Library
    if resume_library_id:
        library_id = resume_library_id
        print(f"\n  Resuming into existing library: {library_id}")
        existing = _get_existing_doc_names(client, library_id)
        pdfs = [p for p in pdfs if p.name not in existing]
        print(f"  {len(existing)} already uploaded, {len(pdfs)} remaining")
        if not pdfs:
            print("  Nothing to upload.")
            return None
    else:
        print(f"\n  Creating library '{spec['library_name']}'...")
        library = client.beta.libraries.create(
            name=spec["library_name"],
            description=spec["library_desc"],
        )
        library_id = library.id
        print(f"  Library: {library_id}")

    # 2. Upload documents (with retry on rate limit)
    results: list[UploadResult] = []
    for pdf_path in pdfs:
        size_kb = pdf_path.stat().st_size / 1024
        print(f"\n  Uploading {pdf_path.name} ({size_kb:.0f} KB)...")

        uploaded = False
        for attempt in range(1, MAX_RETRIES + 1):
            try:
                with open(pdf_path, "rb") as f:
                    doc = client.beta.libraries.documents.upload(
                        library_id=library_id,
                        file={"file_name": pdf_path.name, "content": f.read()},
                    )
                results.append(
                    UploadResult(pdf_path.name, "uploaded", f"doc_id={doc.id}")
                )
                print(f"    -> UPLOADED: {doc.id}")
                uploaded = True
                break
            except Exception as e:
                err = str(e)
                if "429" in err or "rate limit" in err.lower():
                    wait = RATE_LIMIT_WAIT * attempt
                    print(
                        f"    Rate limited (attempt {attempt}/{MAX_RETRIES}), waiting {wait}s..."
                    )
                    time.sleep(wait)
                else:
                    results.append(UploadResult(pdf_path.name, "failed", err))
                    print(f"    -> FAILED: {e}")
                    break

        if not uploaded and not any(r.filename == pdf_path.name for r in results):
            results.append(
                UploadResult(pdf_path.name, "failed", "Rate limit exhausted")
            )
            print(f"    -> FAILED: Rate limit exhausted after {MAX_RETRIES} retries")

        time.sleep(UPLOAD_DELAY)

    uploaded = [r for r in results if r.status == "uploaded"]
    failed = [r for r in results if r.status == "failed"]
    print(f"\n  Upload summary: {len(uploaded)} uploaded, {len(failed)} failed")
    for r in failed:
        print(f"    FAILED: {r.filename} — {r.detail}")

    # 3. Create agent
    print(f"\n  Creating agent '{spec['agent_name']}'...")
    agent = client.beta.agents.create(
        model=os.environ.get("MISTRAL_MODEL", "mistral-medium-latest"),
        name=spec["agent_name"],
        instructions=spec["agent_instructions"],
        tools=[
            {
                "type": "document_library",
                "library_ids": [library_id],
            }
        ],
    )
    print(f"  Agent: {agent.id}")

    return {
        "library_id": library_id,
        "agent_id": agent.id,
    }


def _upload_one(client: Mistral, library_id: str, pdf_path: Path) -> UploadResult:
    """Upload a single PDF with retry on rate limit."""
    size_kb = pdf_path.stat().st_size / 1024
    print(f"  [{pdf_path.name}] ({size_kb:.0f} KB)...", end=" ")

    for attempt in range(1, MAX_RETRIES + 1):
        try:
            with open(pdf_path, "rb") as f:
                doc = client.beta.libraries.documents.upload(
                    library_id=library_id,
                    file={"file_name": pdf_path.name, "content": f.read()},
                )
            print(f"UPLOADED ({doc.id})")
            return UploadResult(pdf_path.name, "uploaded", f"doc_id={doc.id}")
        except Exception as e:
            err = str(e)
            if "429" in err or "rate limit" in err.lower():
                wait = RATE_LIMIT_WAIT * attempt
                print(f"rate limited, waiting {wait}s...", end=" ")
                time.sleep(wait)
            else:
                print(f"FAILED ({e})")
                return UploadResult(pdf_path.name, "failed", err)

    print("FAILED (rate limit exhausted)")
    return UploadResult(pdf_path.name, "failed", "Rate limit exhausted")


def round_robin_ingest(
    client: Mistral,
    resume_config: dict,
    targets: list[str],
    only_files: set[str] | None = None,
):
    """Upload one doc per jurisdiction at a time, cycling through all of them."""
    # Build per-jurisdiction pending lists
    pending: dict[str, list[Path]] = {}
    for jurisdiction in targets:
        raw_dir = RAW_DIR / jurisdiction
        all_pdfs = sorted(raw_dir.glob("*.pdf"))
        lib_id = resume_config.get(jurisdiction, {}).get("library_id")
        if lib_id:
            existing = _get_existing_doc_names(client, lib_id)
            remaining = [p for p in all_pdfs if p.name not in existing]
        else:
            remaining = all_pdfs
        already_count = len(all_pdfs) - len(remaining)
        if only_files:
            remaining = [p for p in remaining if p.name in only_files]
        pending[jurisdiction] = remaining
        skipped = len(all_pdfs) - already_count - len(remaining)
        parts = []
        if already_count:
            parts.append(f"{already_count} already uploaded")
        if skipped:
            parts.append(f"{skipped} filtered out")
        parts.append(f"{len(remaining)} to upload")
        print(f"  {jurisdiction}: {', '.join(parts)}")

    total_remaining = sum(len(v) for v in pending.values())
    print(f"\n  Total to upload: {total_remaining}")
    if total_remaining == 0:
        print("  Nothing to do.")
        return

    results: dict[str, list[UploadResult]] = {j: [] for j in targets}
    round_num = 0

    while any(pending.values()):
        round_num += 1
        uploaded_this_round = False

        for jurisdiction in targets:
            if not pending[jurisdiction]:
                continue

            pdf_path = pending[jurisdiction].pop(0)
            lib_id = resume_config[jurisdiction]["library_id"]

            print(f"\n  [{jurisdiction}]", end=" ")
            result = _upload_one(client, lib_id, pdf_path)
            results[jurisdiction].append(result)

            if result.status == "uploaded":
                uploaded_this_round = True
                time.sleep(UPLOAD_DELAY)
            elif "rate limit" in result.detail.lower():
                # Put it back at the front for next round
                pending[jurisdiction].insert(0, pdf_path)
                results[jurisdiction].pop()

        if not uploaded_this_round:
            print("\n  All jurisdictions rate limited. Stopping.")
            break

    # Summary
    print(f"\n\n{'='*60}")
    print("  UPLOAD SUMMARY")
    print(f"{'='*60}")
    for jurisdiction in targets:
        uploaded = [r for r in results[jurisdiction] if r.status == "uploaded"]
        failed = [r for r in results[jurisdiction] if r.status == "failed"]
        still_pending = len(pending[jurisdiction])
        print(
            f"  {jurisdiction}: {len(uploaded)} uploaded, {len(failed)} failed, {still_pending} pending"
        )


def main():
    parser = argparse.ArgumentParser(
        description="Ingest corpus into v2 Mistral Libraries"
    )
    parser.add_argument(
        "--jurisdiction",
        "-j",
        choices=list(JURISDICTIONS.keys()),
        help="Ingest only this jurisdiction (default: all)",
    )
    parser.add_argument(
        "--resume",
        help="Resume uploads into existing Libraries. Pass the JURISDICTIONS_CONFIG_V2 JSON string.",
    )
    parser.add_argument(
        "--round-robin",
        action="store_true",
        help="Interleave uploads across jurisdictions to maximise coverage.",
    )
    parser.add_argument(
        "--only-files",
        help="Comma-separated list of filenames to upload (skip all others). Works with --round-robin.",
    )
    parser.add_argument(
        "--create-libraries",
        action="store_true",
        help="Create new Libraries and agents (without uploading any documents).",
    )
    args = parser.parse_args()

    api_key = os.environ.get("MISTRAL_API_KEY")
    if not api_key:
        print("MISTRAL_API_KEY not set.")
        sys.exit(1)

    resume_config = json.loads(args.resume) if args.resume else {}

    client = Mistral(api_key=api_key)
    targets = [args.jurisdiction] if args.jurisdiction else list(JURISDICTIONS.keys())

    if args.create_libraries:
        config = {}
        for jurisdiction in targets:
            spec = JURISDICTIONS[jurisdiction]
            print(f"\n  Creating library '{spec['library_name']}'...")
            library = client.beta.libraries.create(
                name=spec["library_name"],
                description=spec["library_desc"],
            )
            print(f"  Library: {library.id}")
            print(f"  Creating agent '{spec['agent_name']}'...")
            agent = client.beta.agents.create(
                model=os.environ.get("MISTRAL_MODEL", "mistral-medium-latest"),
                name=spec["agent_name"],
                instructions=spec["agent_instructions"],
                tools=[{"type": "document_library", "library_ids": [library.id]}],
            )
            print(f"  Agent: {agent.id}")
            config[jurisdiction] = {"library_id": library.id, "agent_id": agent.id}
        config_json = json.dumps(config)
        print(f"\n\n{'='*60}")
        print("  Add this to your .env:")
        print(f"{'='*60}")
        print(f"  JURISDICTIONS_CONFIG_V2='{config_json}'")
        return

    only_files = set(args.only_files.split(",")) if args.only_files else None

    if args.round_robin and args.resume:
        round_robin_ingest(client, resume_config, targets, only_files=only_files)
        return

    config = {}
    for jurisdiction in targets:
        lib_id = resume_config.get(jurisdiction, {}).get("library_id")
        result = ingest_jurisdiction(client, jurisdiction, resume_library_id=lib_id)
        if result:
            config[jurisdiction] = result
        elif lib_id:
            config[jurisdiction] = resume_config[jurisdiction]

    if config:
        config_json = json.dumps(config)
        print(f"\n\n{'='*60}")
        print("  Add this to your .env:")
        print(f"{'='*60}")
        print(f"  JURISDICTIONS_CONFIG_V2='{config_json}'")


if __name__ == "__main__":
    main()
