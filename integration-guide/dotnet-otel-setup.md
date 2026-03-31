# .NET OpenTelemetry Setup for Langfuse

## Overview

Langfuse supports ingesting traces via the OpenTelemetry Protocol (OTLP). This is the recommended approach for .NET applications because it leverages standard .NET observability infrastructure (`System.Diagnostics.Activity`).

## 1. Install NuGet Packages

```bash
dotnet add package OpenTelemetry
dotnet add package OpenTelemetry.Exporter.OpenTelemetryProtocol
dotnet add package Azure.AI.OpenAI
```

## 2. Configure the OTEL Exporter

```csharp
using OpenTelemetry;
using OpenTelemetry.Resources;
using OpenTelemetry.Trace;
using System.Diagnostics;

// Create an ActivitySource for your application
static readonly ActivitySource AppActivitySource = new("MyApp.AI");

// Configure OpenTelemetry to export to Langfuse
var tracerProvider = Sdk.CreateTracerProviderBuilder()
    .SetResourceBuilder(ResourceBuilder.CreateDefault().AddService("my-app"))
    .AddSource("MyApp.AI")
    .AddOtlpExporter(options =>
    {
        // Langfuse OTEL endpoint
        options.Endpoint = new Uri("http://localhost:3000/api/public/otel");

        // Authentication: Base64(publicKey:secretKey)
        var credentials = Convert.ToBase64String(
            System.Text.Encoding.UTF8.GetBytes($"{publicKey}:{secretKey}"));
        options.Headers = $"Authorization=Basic {credentials}";

        options.Protocol = OpenTelemetry.Exporter.OtlpExportProtocol.HttpProtobuf;
    })
    .Build();
```

## 3. Create Traced Spans

```csharp
// Start a trace (top-level span)
using var traceActivity = AppActivitySource.StartActivity("chat-request");
traceActivity?.SetTag("langfuse.trace.name", "chat-request");
traceActivity?.SetTag("langfuse.trace.user_id", "user-123");
traceActivity?.SetTag("langfuse.trace.session_id", "session-456");

// Create a child span for the LLM call
using var llmActivity = AppActivitySource.StartActivity("llm-generation");
llmActivity?.SetTag("gen_ai.system", "az.ai.openai");
llmActivity?.SetTag("gen_ai.request.model", "gpt-4o");

// Make the Azure OpenAI call
var client = new AzureOpenAIClient(
    new Uri(endpoint),
    new System.ClientModel.ApiKeyCredential(apiKey));
var chatClient = client.GetChatClient(deploymentName);

var response = await chatClient.CompleteChatAsync(messages);

// Record output attributes
llmActivity?.SetTag("gen_ai.response.model", response.Value.Model);
llmActivity?.SetTag("gen_ai.usage.input_tokens", response.Value.Usage.InputTokenCount);
llmActivity?.SetTag("gen_ai.usage.output_tokens", response.Value.Usage.OutputTokenCount);
```

## 4. Span Attributes Reference

### Trace-level attributes (set on the root span)
| Attribute | Description |
|-----------|-------------|
| `langfuse.trace.name` | Name shown in Langfuse UI |
| `langfuse.trace.user_id` | User identifier |
| `langfuse.trace.session_id` | Session grouping |
| `langfuse.trace.tags` | Comma-separated tags |
| `langfuse.trace.metadata` | JSON metadata string |

### Generation attributes (set on LLM call spans)
| Attribute | Description |
|-----------|-------------|
| `gen_ai.system` | AI provider (e.g., `az.ai.openai`) |
| `gen_ai.request.model` | Requested model |
| `gen_ai.response.model` | Actual model used |
| `gen_ai.usage.input_tokens` | Input token count |
| `gen_ai.usage.output_tokens` | Output token count |

## 5. Important Notes

- **Async export**: OTEL exports data asynchronously. If your app exits immediately after the LLM call, call `tracerProvider.ForceFlush()` to ensure data is sent.
- **Resilience**: If Langfuse is unreachable, the OTEL exporter silently drops spans. Your application is not affected.
- **Batching**: The exporter batches spans before sending. Default batch size is 512 spans or 5 seconds, whichever comes first.

## 6. Cleanup

```csharp
// Ensure all spans are exported before app exits
tracerProvider?.ForceFlush();
tracerProvider?.Dispose();
```
