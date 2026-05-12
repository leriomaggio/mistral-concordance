# Mistral Workflows Clinical Demo

Navigating clinical guidelines across EU jurisdictions (NICE, HAS, IQWiG/G-BA), orchestrated by Mistral Workflows.

## Architecture

Hybrid setup: Mistral hosts the Workflows control plane and Libraries; the worker, local MLX inference, and UI run on your laptop.

**Mistral Workflows** handles durable orchestration. **Libraries** indexes clinical guideline documents for retrieval. **MLX-LM** runs Mistral 7B locally on Apple Silicon for per-jurisdiction summaries. Clinician review is built in via `InteractiveWorkflow.wait_for_input()`.

## Quick start

```bash
cp .env.example .env
# add your MISTRAL_API_KEY

uv sync
uv run python scripts/setup_library.py
uv run worker
```

Trigger the workflow from AI Studio (Workflows > Executions).

## Status

Feasibility slice. Full three-jurisdiction corpus, concordance logic, Streamlit UI, and evaluation harness come next.
