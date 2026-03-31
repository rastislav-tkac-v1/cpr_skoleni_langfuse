# Langfuse: LLM Observability, Prompt Management & Evaluation

### CPR Training Course

Note: Welcome everyone. This course covers Langfuse -- an open-source LLM engineering platform. We will work through practical examples in both Python and .NET over the next 3 hours.

---

## What is Langfuse?

An **open-source LLM engineering platform** for teams building production AI applications.

- Observe every LLM call in your application <!-- .element: class="fragment" -->
- Manage prompts outside your codebase <!-- .element: class="fragment" -->
- Evaluate quality systematically <!-- .element: class="fragment" -->
- Debug issues across complex chains <!-- .element: class="fragment" -->

Note: Langfuse is MIT-licensed and can be self-hosted. It fills the gap between "print debugging" LLM apps and having real production observability. Think of it as Datadog specifically designed for LLM workloads.

--

## Why Do We Need LLM-Specific Observability?

Traditional APM tools track latency and errors, but LLM apps need more:

| Traditional APM | LLM Observability |
|---|---|
| HTTP status codes | Output quality scores |
| Response time | Token usage & cost |
| Error rates | Hallucination detection |
| Request/response logs | Prompt version tracking |

Note: Standard observability misses the core question with LLMs: "Was the output actually good?" Langfuse addresses this directly.

---

## Core Capabilities

--

### 1. Tracing

Track every LLM call, chain, and tool invocation with full input/output capture.

```
Trace
 ├── Span: "retrieve_documents"
 │    └── Event: "vector_search_complete"
 ├── Generation: "gpt-4o call"
 └── Span: "format_response"
```

Note: Tracing is the foundation. Every other feature builds on traces. We will cover this in depth in module 2.

--

### 2. Prompt Management

Version, deploy, and A/B test prompts without code changes.

- Named prompts with version history
- Labels: `production`, `staging`, `latest`
- Variable interpolation with `{{variable}}`

Note: Prompt management lets your team iterate on prompts without redeploying. Product managers can tweak prompts in the UI while developers focus on code.

--

### 3. Evaluation

Measure output quality with datasets, experiments, and scoring.

- Create datasets with expected outputs
- Run experiments across model/prompt combos
- Score with heuristics or LLM-as-judge

Note: Evaluation closes the loop. Without it, you are flying blind when you change prompts or models.

--

### 4. Datasets

Curated input/expected-output pairs for repeatable evaluation.

- Create from production traces
- Import from CSV/JSON
- Ground truth for regression testing

Note: Datasets are the backbone of systematic evaluation. We will build one together in module 6.

---

## Architecture

```
┌──────────────┐     ┌──────────────┐
│  Your App    │────▶│  Langfuse    │
│ (Python/.NET)│     │  Web + API   │
└──────────────┘     └───────┬──────┘
                             │
                    ┌────────┼───────────┐
                    │        │           │
               ┌────▼───┐ ┌──▼──┐   ┌────▼────┐
               │Postgres│ │Redis│   │  MinIO  │
               │        │ │     │   │  (S3)   │
               └────────┘ └──┬──┘   └────┬────┘
                             │           │
                        ┌────▼───────────▼────┐
                        │   Worker Container  │
                        └─────────┬───────────┘
                                  │
                            ┌─────▼──────┐
                            │ ClickHouse │
                            └────────────┘
```

Note: The architecture has two main containers: Web (serves UI and API) and Worker (processes async ingestion). Redis queues events from Web to Worker. Worker writes raw events to MinIO (S3-compatible storage), then processes them into ClickHouse for analytical queries. Postgres stores metadata and prompts. In production, MinIO can be replaced by Azure Blob Storage or AWS S3.

--

## Architecture Components

| Component | Role |
|---|---|
| **Web** | UI, REST API, authentication |
| **Worker** | Async trace ingestion, score computation |
| **Postgres** | Prompts, users, projects, metadata |
| **ClickHouse** | Traces, observations, scores (analytics) |
| **Redis** | Event queue between Web and Worker |
| **MinIO / S3** | Raw event & media storage (intermediary before ClickHouse) |

Note: In our Docker Compose setup, all six components run as separate containers. In production, ClickHouse and Postgres would typically be managed services, and MinIO would be replaced by Azure Blob Storage or AWS S3.

---

## Course Agenda

| # | Topic | Duration |
|---|---|---|
| 1 | Introduction & Setup | 15 min |
| 2 | Tracing Basics | 30 min |
| 3 | Prompt Management | 25 min |
| 4 | Fallback Strategy | 20 min |
| 5 | Model Selection | 20 min |
| 6 | Evaluation | 30 min |
| 7 | RAG Evaluation & Wrap-up | 30 min |

**Total: ~3 hours** (with breaks)

Note: We will alternate between slides and hands-on exercises. Each module has code examples in both Python and .NET that you can run from the examples directory.

---

## Setup Check

Before we begin, verify your environment:

```bash
# 1. Langfuse should be running
docker compose ps

# 2. Open the UI
open http://localhost:3000

# 3. Verify API access
curl -s http://localhost:3000/api/public/health
```

Note: Everyone should see the Langfuse login screen at localhost:3000. If not, run docker compose up -d from the project root. The health endpoint should return a 200 OK.

--

## Create Your Project

1. Log in at `http://localhost:3000`
2. Create a new project (e.g., "training")
3. Go to **Settings** -> **API Keys**
4. Copy your keys:

```bash
export LANGFUSE_PUBLIC_KEY="pk-lf-..."
export LANGFUSE_SECRET_KEY="sk-lf-..."
export LANGFUSE_HOST="http://localhost:3000"
```

Note: Each participant should create their own project and API keys. The Python SDK reads LANGFUSE_HOST. The .NET Langfuse.OpenTelemetry package reads LANGFUSE_BASE_URL (set both if using both SDKs).

--

## Verify SDK Connectivity

<div class="columns">
<div class="column">

**Python**
```python
from langfuse import Langfuse

lf = Langfuse()
# Should not throw
print("Connected:", lf.auth_check())
```

</div>
<div class="column">

**.NET**
```csharp
// Verify via health endpoint
var http = new HttpClient();
var resp = await http.GetAsync(
    "http://localhost:3000/api/public/health"
);
Console.WriteLine(resp.StatusCode);
```

</div>
</div>

Note: The Python SDK has a built-in auth_check method. For .NET, we verify by hitting the health endpoint. The actual .NET tracing uses OpenTelemetry, which we will set up in the next module.

---

## Ready?

Let's dive into **Tracing Basics** →

Note: Make sure everyone has their API keys set and can see the Langfuse UI before proceeding.
