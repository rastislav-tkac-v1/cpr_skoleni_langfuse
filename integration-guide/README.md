# Langfuse Integration Guide for .NET Teams

This guide provides step-by-step instructions for integrating Langfuse into your .NET applications. It covers both the recommended OpenTelemetry approach and the direct REST API approach.

## Contents

1. [OpenTelemetry Setup](dotnet-otel-setup.md) - Recommended approach using OTEL exporter
2. [REST API Integration](dotnet-rest-api.md) - Direct API calls for prompt management and scoring
3. [Python Quickstart](python-quickstart.md) - Getting started with the Langfuse Python SDK
4. [RAG Tracing Patterns](rag-tracing-patterns.md) - Patterns for tracing RAG pipelines

## Which Approach to Use?

| Capability | OTEL Exporter | REST API | Python SDK |
|-----------|--------------|----------|-----------|
| Trace LLM calls | Yes | Manual | Yes (automatic) |
| Nested spans | Yes (native) | Manual | Yes (@observe) |
| Prompt management | No | Yes | Yes (native) |
| Scoring | No | Yes | Yes (native) |
| Evaluation/Experiments | No | Manual (complex) | Yes (native) |

**Recommendation**: Use OTEL for tracing + REST API for prompt management and scoring in .NET. Use the Python SDK for evaluation workflows.
