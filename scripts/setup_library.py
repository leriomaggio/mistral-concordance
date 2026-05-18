"""Create three Mistral Libraries (one per jurisdiction), upload guideline
documents, and create one agent per jurisdiction with DocumentLibraryTool.

Prints a JURISDICTIONS_CONFIG JSON string to add to your .env.
"""

import json
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from mistralai.client import Mistral

load_dotenv(override=True)

DATA_DIR = Path(__file__).resolve().parent.parent / "data"

JURISDICTIONS = {
    "nice-uk": {
        "library_name": "nice-uk-t2d",
        "library_desc": "NICE NG28 Type 2 Diabetes guideline (UK)",
        "doc_file": "archive/nice_uk_t2d.txt",
        "agent_name": "NICE UK T2D Retrieval",
        "agent_instructions": (
            "You are a clinical guideline retrieval assistant for UK NICE guidelines. "
            "Return the most relevant excerpts from the provided context verbatim. "
            "Do not interpret or answer the question."
        ),
    },
    "has-france": {
        "library_name": "has-france-t2d",
        "library_desc": "HAS Type 2 Diabetes guideline (France)",
        "doc_file": "archive/has_france_t2d.txt",
        "agent_name": "HAS France T2D Retrieval",
        "agent_instructions": (
            "You are a clinical guideline retrieval assistant for French HAS guidelines. "
            "Return the most relevant excerpts from the provided context verbatim. "
            "Do not interpret or answer the question."
        ),
    },
    "iqwig-germany": {
        "library_name": "iqwig-germany-t2d",
        "library_desc": "IQWiG/G-BA NVL Type 2 Diabetes guideline (Germany)",
        "doc_file": "archive/iqwig_germany_t2d.txt",
        "agent_name": "IQWiG Germany T2D Retrieval",
        "agent_instructions": (
            "You are a clinical guideline retrieval assistant for German IQWiG/G-BA guidelines. "
            "Return the most relevant excerpts from the provided context verbatim. "
            "Do not interpret or answer the question."
        ),
    },
}


def main():
    api_key = os.environ.get("MISTRAL_API_KEY")
    if not api_key:
        print("MISTRAL_API_KEY not set. Copy .env.example to .env and fill it in.")
        sys.exit(1)

    client = Mistral(api_key=api_key)
    config = {}

    for jurisdiction_key, spec in JURISDICTIONS.items():
        print(f"\n--- {jurisdiction_key} ---")

        # 1. Create Library
        print(f"  Creating library '{spec['library_name']}'...")
        library = client.beta.libraries.create(
            name=spec["library_name"],
            description=spec["library_desc"],
        )
        print(f"  Library: {library.id}")

        # 2. Upload document
        doc_path = DATA_DIR / spec["doc_file"]
        print(f"  Uploading {doc_path.name}...")
        with open(doc_path, "rb") as f:
            doc = client.beta.libraries.documents.upload(
                library_id=library.id,
                file={"file_name": doc_path.name, "content": f.read()},
            )
        print(f"  Document: {doc.id}")

        # 3. Create agent with DocumentLibraryTool
        print(f"  Creating agent '{spec['agent_name']}'...")
        agent = client.beta.agents.create(
            model="mistral-small-latest",
            name=spec["agent_name"],
            instructions=spec["agent_instructions"],
            tools=[
                {
                    "type": "document_library",
                    "library_ids": [library.id],
                }
            ],
        )
        print(f"  Agent: {agent.id}")

        config[jurisdiction_key] = {
            "library_id": library.id,
            "agent_id": agent.id,
        }

    # Print the config
    config_json = json.dumps(config)
    print("\n\nAdd this to your .env:")
    print(f"  JURISDICTIONS_CONFIG='{config_json}'")


if __name__ == "__main__":
    main()
