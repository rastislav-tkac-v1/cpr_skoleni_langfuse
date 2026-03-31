# Langfuse Training Course

Hands-on training for integrating Langfuse into AI applications — covering observability, prompt management, evaluation, and RAG pipelines. Examples in both .NET and Python.

## Prerequisites

- **Docker Desktop** (for local Langfuse instance)
- **.NET 8 SDK** or later
- **Python 3.11+** with pip
- **Azure OpenAI** access (GPT-4o deployment + text-embedding-3-small)
- **Node.js 18+** (for slides only)

## Quick Start

### 1. Start Langfuse

```bash
make up
# Wait ~30 seconds for all services to start
make verify
```

Open [http://localhost:3000](http://localhost:3000), create an account, create a project, and copy the API keys.

### 2. Configure Environment

```bash
cp .env.template .env
# Edit .env with your Azure OpenAI and Langfuse credentials
```

### 3. Run Examples

**Python:**
```bash
cd examples/python
pip install -r requirements.txt
python 01_basic_tracing.py
```

**.NET:**
```bash
cd examples/dotnet
dotnet run --project 01-BasicTracing
```

## Course Structure (3 hours)

| Time | Topic |
|------|-------|
| 0:00 | Welcome + Setup Check |
| 0:15 | Tracing Basics |
| 0:45 | Spans, Generations, Scores |
| 1:15 | Prompt Management |
| 1:35 | Fallback Strategy |
| 1:50 | *Break* |
| 2:00 | Model Selection Guidelines |
| 2:15 | Evaluation: Datasets & Experiments |
| 2:45 | RAG Pipeline Evaluation |
| 3:10 | Wrap-up & Q&A |

## Repository Structure

```
slides/          - Reveal.js presentation
data/            - Sample knowledge base for RAG apps
examples/dotnet/ - .NET examples (Azure.AI.OpenAI + OTEL)
examples/python/ - Python examples (langfuse SDK + LangChain)
integration-guide/ - Step-by-step integration guides
```

## Slides

```bash
cd slides
npm install
make slides
```

## Troubleshooting

- **Langfuse not starting**: Check Docker Desktop is running, then `docker compose logs langfuse-web`
- **OTEL traces not appearing**: Verify `OTEL_EXPORTER_OTLP_ENDPOINT` points to `http://localhost:3000/api/public/otel`
- **Python SDK errors**: Ensure `LANGFUSE_HOST`, `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY` are set in `.env`
