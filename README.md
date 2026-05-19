# Concordance

Cross-jurisdictional clinical guideline disagreement detection, built on Mistral AI Studio.

`Python 3.12+` · `MIT License` · `Demo project`

## What this is

Concordance retrieves clinical guidelines for adult Type 2 diabetes from three EU jurisdictions (NICE UK, HAS France, IQWiG/G-BA Germany), generates per-jurisdiction summaries, and classifies the level of concordance between them. When jurisdictions materially disagree, the workflow pauses for clinician review.

This is a demo, not a production system. The architecture and evaluation methodology are deliberately production-shaped. PII handling, multi-tenancy, and production observability are explicitly out of scope and would be added for real deployment.

## Architecture

![Architecture diagram](docs/architecture.png)

Mistral Workflows orchestrates the pipeline with durable execution. Mistral Libraries stores and retrieves the guideline corpus. Mistral Medium 3.5 (cloud) handles cross-jurisdictional concordance classification. Mistral 7B Instruct (local, 4-bit MLX on Apple Silicon) handles per-jurisdiction summarisation. The Streamlit UI surfaces results and collects clinician review when needed.

## Workflow execution

![Workflow execution diagram](docs/workflow.png)

The diagram walks through a single run end-to-end: the clinician submits a query through the Streamlit UI, the worker extracts and normalises the inputs, then fans out per-jurisdiction retrieval and on-device summarisation in parallel. Stage A scores concordance per clinical dimension on the cloud model, Stage B applies a deterministic aggregation rule, and the HITL gate pauses the workflow only when the jurisdictions materially disagree. The final report, per-dimension breakdown, and execution telemetry are returned to the UI; the Mistral Workflows, Observability, and Libraries surfaces underpin orchestration, tracing, and retrieval throughout.

See [ARCHITECTURE.md](ARCHITECTURE.md) for the full component walkthrough and design decisions.

## Platform support

Local inference uses [MLX](https://github.com/ml-explore/mlx), which is Apple Silicon only (M-series Macs). On Intel Macs, Linux, or Windows the rest of the stack installs cleanly, but the local summarisation activity will fail at runtime when it tries to load the MLX model.

To run on other platforms, replace the MLX backend in `src/clinical_demo/activities.py` (the `_get_mlx_model` loader and the summarisation activity that calls it) with an alternative — for example [llama.cpp](https://github.com/ggerganov/llama.cpp) / GGUF, [Ollama](https://ollama.com/), or HuggingFace `transformers` with bitsandbytes on CUDA — or route the summarisation step through the Mistral cloud API. Only that activity is platform-bound; the rest of the workflow is backend-agnostic.

## Quick start

Prerequisites: Python 3.12+ and [uv](https://docs.astral.sh/uv/getting-started/installation/).

```bash
git clone https://github.com/leriomaggio/mistral-concordance.git
cd mistral-concordance
uv sync
```

Copy the environment file and add your Mistral API key:

```bash
cp .env.example .env
# edit .env: set MISTRAL_API_KEY (DEPLOYMENT_NAME and MISTRAL_MODEL have sane defaults)
# JURISDICTIONS_CONFIG is filled in after the corpus setup step below.
```

Set up the corpus. This is a three-step flow: download the guideline PDFs, create one Mistral Library per jurisdiction with an attached retrieval agent, then upload the documents:

```bash
# 1. Download guideline PDFs from official sources into data/raw/{jurisdiction}/
uv run python scripts/fetch_corpus.py

# 2. Create the three Libraries and per-jurisdiction agents (prints a partial config)
uv run python scripts/ingest_corpus.py --create-libraries

# 3. Upload PDFs round-robin and resume into the config printed above
uv run python scripts/ingest_corpus.py --round-robin --resume '<config from previous step>'
```

The final ingest step prints a `JURISDICTIONS_CONFIG` JSON object mapping each jurisdiction to its `library_id` and `agent_id`. Copy it into `.env` as a **single-quoted, single-line** value — the worker and Streamlit UI read it at startup to resolve each jurisdiction to its retrieval agent:

```bash
# in .env
JURISDICTIONS_CONFIG='{"nice-uk": {"library_id": "...", "agent_id": "..."}, "has-france": {...}, "iqwig-germany": {...}}'
```

Start the worker and the UI:

```bash
uv run worker &
uv run streamlit run src/clinical_demo/app.py
```

Open http://localhost:8501, select jurisdictions, and submit a clinical question.

## Running the evaluation

The evaluation harness runs 17 questions through the live workflow and scores retrieval recall, citation faithfulness, and concordance accuracy. All metrics are deterministic; no LLM-as-judge.

```bash
uv run python -m clinical_demo.eval
```

Results are written to `eval/results/`. See [EVAL.md](EVAL.md) for the full methodology, findings, and the conciliation-bias root cause analysis.

## Project structure

```
src/clinical_demo/        Application code
  workflow.py             Workflow definition (retrieve, summarise, concordance, HITL)
  activities.py           Workflow activities (Library retrieval, MLX generation, concordance)
  models.py               Pydantic models for workflow I/O
  settings.py             Configuration and dependency injection
  app.py                  Streamlit UI (Demo and Eval modes)
  components.py           Reusable Streamlit components (per-dimension breakdown, eval block)
  telemetry.py            Execution telemetry (trace summary, activity timeline)
  worker.py               Workflow worker entrypoint
  eval/                   Evaluation harness (loader, runner, metrics, report)

scripts/                  Corpus and workflow utilities
  fetch_corpus.py         Download guideline PDFs from official sources
  ingest_corpus.py        Upload documents to Mistral Libraries (round-robin, resumable)
  setup_library.py        One-shot alternative: create Libraries + agents in a single pass
  resume_workflow.py      CLI helper to resume a workflow paused on wait_for_input

data/                     Guideline corpus (6 PDFs, 2 per jurisdiction)
eval/                     Question set, archived versions, and results
docs/                     Architecture and workflow diagrams
```

## What this demonstrates

- **Mistral Workflows as the orchestration layer** — durable execution and automatic retry across a multi-step AI pipeline.
- **Mistral Libraries as the knowledge layer** — real clinical guideline PDFs indexed and queried via the conversations API.
- **Two-envelope inference architecture** — on-device (local MLX, for throughput and sovereignty) and cloud (Mistral Medium 3.5, for reasoning quality).
- **Human-in-the-loop as a workflow primitive** — pausing and resuming on clinician signal without custom queue infrastructure.
- **Built-in observability** via the Studio Executions tab — full audit trail of every workflow run.
- **Execution telemetry surfaced in the UI** — per-activity duration timeline and a direct link to the full trace in Studio. Underlying traces are OpenTelemetry-formatted and exportable to external backends (Jaeger, Grafana Tempo).

## What this does not demonstrate

- Production-grade PII handling and de-identification.
- Multi-tenancy and role-based access control.
- Comprehensive clinical coverage (the corpus covers Type 2 diabetes only).
- Production-scale evaluation (the current 17 questions establish the methodology, not the scale).
- Production monitoring and continuous integration.

## Context

This project was built in a few days to explore and demonstrate the Mistral developer platform surface: [Workflows](https://docs.mistral.ai/workflows/getting-started/introduction), [Libraries](https://docs.mistral.ai/studio-api/knowledge-rag/libraries), and [AI Studio](https://console.mistral.ai).

## License

MIT. See [LICENSE](LICENSE).

## Acknowledgements

Mistral AI for the platform. NICE, HAS, and IQWiG/G-BA for the published clinical guidelines that form the corpus. The open-source projects this builds on: [mistralai-workflows](https://pypi.org/project/mistralai-workflows/), [mlx-lm](https://github.com/ml-explore/mlx-examples), and [Streamlit](https://streamlit.io).
