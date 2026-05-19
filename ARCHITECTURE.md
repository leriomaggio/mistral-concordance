# Architecture

## Overview

**Concordance** is a multi-jurisdiction clinical guideline navigator. It retrieves guideline documents from three EU national bodies, generates per-jurisdiction summaries, and classifies the level of agreement between them. When the jurisdictions materially disagree, the workflow pauses for clinician review before producing a final report.

The system runs across two deployment envelopes. Mistral AI Studio hosts the orchestration control plane and the knowledge layer. The local environment runs the workflow worker, on-device inference, and the clinician-facing UI. The worker connects outbound to Mistral; Mistral does not initiate connections into the local network.

![Architecture diagram](docs/architecture.png)

## Components

### Mistral Workflows (orchestration layer)

Workflows provides durable execution for multi-step AI pipelines. In this system, a single workflow definition (`src/clinical_demo/workflow.py`) coordinates retrieval, summarisation, concordance analysis, and clinician review. Each step is an activity that can fail and retry independently. The workflow survives worker restarts because execution state lives in Mistral's control plane, not in local memory.

The SDK is [`mistralai-workflows`](https://pypi.org/project/mistralai-workflows/), built on [Temporal](https://temporal.io/) for durable execution. Documentation is at [docs.mistral.ai](https://docs.mistral.ai/workflows/getting-started/introduction).

### Mistral Libraries (knowledge layer)

Libraries is the first-party document indexing and retrieval service. Three Libraries hold the clinical guideline corpus, one per jurisdiction:

- `guidelines-nice-uk-v2`: NICE NG28 (core guideline) and TA924 (tirzepatide appraisal)
- `guidelines-has-fr-v2`: HAS main recommendations (May 2024) and care pathway guide (June 2025)
- `guidelines-iqwig-de-v2`: G-BA DMP requirements (June 2022) and IQWiG DMP guideline synopsis (Oct 2025)

Documents are uploaded once via `scripts/ingest_corpus.py`. Retrieval is queryable indefinitely through per-jurisdiction agents created with the `DocumentLibraryTool`. The agents API handles document search and context assembly in a single round-trip.

Libraries is a beta API. Documentation is at [docs.mistral.ai](https://docs.mistral.ai/studio-api/knowledge-rag/libraries).

### Mistral Medium 3.5 (cloud reasoning)

The concordance classification step calls Mistral Medium 3.5 via the chat completions API. This is the one step where reasoning quality matters more than throughput or locality. The model receives the three per-jurisdiction summaries and assigns a concordance label (high, partial, low, contradiction) with structured JSON output.

The model identifier is configurable via the `MISTRAL_MODEL` environment variable.

### Mistral 7B Instruct, 4-bit MLX (on-device generation)

Per-jurisdiction summarisation runs locally on Apple Silicon using [MLX-LM](https://github.com/ml-explore/mlx-examples/tree/main/llms). The model is Mistral 7B Instruct v0.3 quantised to 4-bit, requiring approximately 4.5 GB of unified memory.

Local inference serves two purposes. First, it handles the high-volume per-jurisdiction work (three summarisation calls per query) without consuming API quota. Second, it demonstrates the on-premise deployment pattern: in a production clinical setting, patient context would stay on the local network rather than crossing to the cloud.

**Portability caveat.** MLX is Apple Silicon only. On Intel Macs, Linux, or Windows the local summarisation activity will fail at model-load time. The swap point is contained: only `src/clinical_demo/activities.py` (the `_get_mlx_model` loader and the summarisation activity that calls it) needs to change. Drop-in alternatives include [llama.cpp](https://github.com/ggerganov/llama.cpp) / GGUF, [Ollama](https://ollama.com/), or HuggingFace `transformers` with bitsandbytes on CUDA. Alternatively the step can be routed through the Mistral cloud API, at the cost of the on-device sovereignty property the two-envelope architecture is designed to demonstrate.

### Workflow worker

The worker is a single Python process (`src/clinical_demo/worker.py`) that polls Mistral's control plane for tasks. It registers the workflow definition and all activities, then runs them locally. Starting the worker is `uv run worker`.

The worker connects outbound via TLS to `wf-scheduler.mistral.ai`. No inbound ports are required.

### Streamlit UI and HITL approval

The Streamlit application (`src/clinical_demo/app.py`) serves as the clinician-facing surface. It triggers workflow executions via the Mistral API, polls execution history for live progress updates, and displays the structured results with per-jurisdiction tabs.

When the concordance score is partial or contradiction, the workflow pauses via `InteractiveWorkflow.wait_for_input()`. The Streamlit UI detects the pause, renders a review form, and submits the clinician's decision back through the `update_workflow_execution` API.

For the demo, HITL approval happens in Streamlit. The primitive is surface-agnostic. Production deployments would choose the approval surface based on clinician workflow (Le Chat, Teams Connector, internal tool).

### Observability and execution telemetry

Workflow executions are visible in the AI Studio Executions tab. Each execution shows the full activity timeline, inputs, outputs, and duration. OpenTelemetry traces stream natively from the Workflows runtime without additional instrumentation.

The Streamlit UI surfaces execution telemetry directly. After each completed run, an expandable "Execution telemetry" section shows total duration, activity count, error count, and a per-activity timeline with proportional duration bars. A direct link to the execution in Studio is included. The telemetry is fetched from the SDK trace summary and the Temporal execution history; if either call fails, the section falls back to a minimal message with the Studio link.

The underlying trace data is OpenTelemetry-formatted and exportable to external backends (Jaeger, Grafana Tempo) via `get_workflow_execution_trace_otel`. This is not surfaced in the demo UI but is the integration path for production observability pipelines.

Production-tier observability features (Studio Datasets, Judges, Campaigns) are out of scope for this demo.

## Workflow definition

![Workflow execution diagram](docs/workflow.png)

The diagram above traces a single run end-to-end across the components: the clinician submits a query via the Streamlit UI, the worker extracts and normalises the inputs, then fans out per-jurisdiction retrieval and on-device summarisation in parallel. Concordance evaluation is split into two stages — Stage A scores each clinical dimension on Mistral Medium 3.5, Stage B applies a deterministic aggregation rule to produce the holistic label. The HITL gate only fires when jurisdictions materially disagree; otherwise the workflow proceeds straight to the final report. Mistral Workflows, the Observability layer, and Mistral Libraries underpin orchestration, tracing, and retrieval throughout.

The workflow executes the following steps in order:

1. For each selected jurisdiction, retrieve relevant guideline chunks from the corresponding Library via the conversations API.
2. For each jurisdiction, generate a one-paragraph summary using local Mistral 7B via MLX.
3. Cross-reference all per-jurisdiction summaries and assign a per-dimension concordance label using Mistral Medium 3.5 (Stage A), then aggregate to a holistic label with a deterministic rule (Stage B).
4. If concordance is high, proceed directly to the final report. If partial, low, or contradiction, pause for clinician review via `wait_for_input`.
5. On clinician approval, return the structured report with per-jurisdiction results, concordance assessment, and clinician notes.

The workflow definition is at `src/clinical_demo/workflow.py`. Activities are at `src/clinical_demo/activities.py`.

## Data flow and trust boundary

The system has a clear boundary between the local environment and Mistral's control plane.

Crosses the boundary: workflow orchestration metadata, retrieved corpus chunks (public guideline content), concordance classification prompts, and per-jurisdiction summaries sent to the cloud model.

Does not cross the boundary: patient context, clinician identity, hospital-specific configuration. In a production deployment, the local summarisation step would handle any PHI-bearing context, and only de-identified or public content would reach the cloud.

The demo uses public guideline content only. PHI handling is explicitly out of scope.

## Design decisions

### Why Workflows instead of plain orchestration?

Durable execution is the core value. If the worker crashes mid-pipeline, the workflow resumes from the last completed step. `wait_condition` is a native HITL primitive that requires no custom queue infrastructure. Observability comes built in rather than bolted on.

### Why Libraries instead of a local vector database?

Libraries is the first-party knowledge layer with built-in `mistral-embed` indexing. It keeps the corpus in Mistral's EU data-resident infrastructure. It also aligns with the Context product surface, which is the production path for enterprise RAG on Mistral.

### Why two deployment envelopes?

The architecture splits inference across local and cloud deliberately. Local 4-bit Mistral 7B handles per-jurisdiction summarisation comfortably on Apple Silicon. Cross-referencing needs stronger reasoning, so it uses Mistral Medium 3.5 via API. This split demonstrates that the architecture is portable across the sovereignty spectrum rather than locked to one envelope.

### Why in-Streamlit HITL instead of a webhook?

Demo simplicity. Streamlit is already the user surface; approving in the same UI is the smallest viable path. The `InteractiveWorkflow` HITL primitive is surface-agnostic. The same `wait_for_input` / `update_workflow_execution` pattern works with any approval surface.

### Why deterministic evaluation (no LLM-as-judge)?

Using the same model family to grade itself is circular evaluation. Deterministic metrics (string matching, embedding similarity, exact label comparison) are methodologically defensible under questioning. They also surface real failure modes. The conciliation-bias finding emerged precisely because the evaluation did not smooth over the concordance classifier's systematic errors. An LLM-as-judge would likely have obscured it.

The eval harness scores at two levels. Level 1 compares the system's holistic concordance label against the human-adjudicated ground truth. Level 2 compares the system's per-dimension assessments (five clinical dimensions) against per-dimension expected values. Both levels use deterministic scoring only.

See [EVAL.md](EVAL.md) for the full methodology and findings.

## Reproducibility

All LLM calls use `temperature=0.0` and a fixed `random_seed=42` to maximise reproducibility across eval runs. These values are centralised in `Settings` and configurable via `LLM_TEMPERATURE` and `LLM_RANDOM_SEED` environment variables.

Three call sites are affected:

1. **Retrieval** (`conversations.start`): temperature and seed passed via `CompletionArgs`.
2. **Local summarisation** (`mlx_lm.generate`): temperature passed as `temp=0.0`; MLX random state seeded via `mx.random.seed()` before each generation call.
3. **Concordance classification** (`chat.complete`): temperature and random_seed passed directly.

Cloud-side determinism is not guaranteed even with these settings. Mistral's API may introduce variance from provider-side batching or routing. In practice, the same query produces the same concordance label on approximately 9 out of 10 runs. Local MLX inference is deterministic on the same hardware.

## Out of scope

The following would be added for a production deployment:

- PII handling and de-identification
- Multi-tenancy and role-based access control
- Production-scale evaluation (orders of magnitude more questions)
- Voice input via Voxtral
- Production observability suite (Studio Datasets, Judges, Campaigns)
- Continuous integration and automated testing
- Guideline update detection and re-ingestion triggers

## References

- [Mistral Workflows documentation](https://docs.mistral.ai/workflows/getting-started/introduction)
- [Mistral Libraries documentation](https://docs.mistral.ai/studio-api/knowledge-rag/libraries)
- [Mistral AI Studio](https://console.mistral.ai)
- [NICE NG28: Type 2 diabetes in adults](https://www.nice.org.uk/guidance/ng28)
- [HAS: Strategie therapeutique du patient vivant avec un DT2](https://www.has-sante.fr/jcms/p_3520364/fr/strategie-therapeutique-du-patient-vivant-avec-un-diabete-de-type-2-recommandations)
- [G-BA DMP Diabetes mellitus Typ 2](https://www.g-ba.de/beschluesse/5503/)
