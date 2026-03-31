using System.Diagnostics;
using System.Net.Http.Headers;
using System.Text;
using System.Text.Json;
using OpenTelemetry;
using OpenTelemetry.Resources;
using OpenTelemetry.Trace;
using Langfuse.OpenTelemetry;

namespace LangfuseTraining.Shared;

/// <summary>
/// Configures OpenTelemetry tracing to export spans to Langfuse.
/// Also provides helpers for Langfuse-specific attributes and REST API calls.
/// </summary>
public sealed class LangfuseClient : IDisposable
{
    public static readonly ActivitySource Source = new("LangfuseTraining", "1.0.0");

    private readonly TracerProvider _tracerProvider;
    private readonly HttpClient _httpClient;

    public LangfuseClient()
    {
        // The Langfuse exporter reads LANGFUSE_PUBLIC_KEY, LANGFUSE_SECRET_KEY,
        // and LANGFUSE_HOST from environment variables automatically.
        // We set them from our .env-based Configuration so it just works.
        // The Langfuse .NET package reads LANGFUSE_BASE_URL (not LANGFUSE_HOST)
        Environment.SetEnvironmentVariable("LANGFUSE_PUBLIC_KEY", Configuration.LangfusePublicKey);
        Environment.SetEnvironmentVariable("LANGFUSE_SECRET_KEY", Configuration.LangfuseSecretKey);
        Environment.SetEnvironmentVariable("LANGFUSE_BASE_URL", Configuration.LangfuseHost);

        _tracerProvider = Sdk.CreateTracerProviderBuilder()
            .SetResourceBuilder(ResourceBuilder.CreateDefault().AddService("LangfuseTraining"))
            .AddSource(Source.Name)
            .AddLangfuseExporter()
            .Build()!;

        // HTTP client for Langfuse REST API calls (scores, prompts)
        _httpClient = new HttpClient
        {
            BaseAddress = new Uri(Configuration.LangfuseHost.TrimEnd('/') + "/")
        };
        var authBytes = Encoding.UTF8.GetBytes(
            $"{Configuration.LangfusePublicKey}:{Configuration.LangfuseSecretKey}");
        _httpClient.DefaultRequestHeaders.Authorization =
            new AuthenticationHeaderValue("Basic", Convert.ToBase64String(authBytes));
    }

    /// <summary>
    /// Sets gen_ai.* OpenTelemetry semantic convention attributes on an Activity.
    /// Langfuse uses these to populate generation details in the UI.
    /// </summary>
    public static void SetGenerationAttributes(
        Activity activity,
        string model,
        string? input = null,
        string? output = null,
        int? inputTokens = null,
        int? outputTokens = null,
        double? temperature = null,
        double? topP = null,
        int? maxTokens = null,
        double? frequencyPenalty = null,
        double? presencePenalty = null)
    {
        activity.SetTag("gen_ai.system", "az.ai.openai");
        activity.SetTag("gen_ai.request.model", model);

        if (input != null)
            activity.SetTag("gen_ai.prompt", input);
        if (output != null)
            activity.SetTag("gen_ai.completion", output);
        if (inputTokens.HasValue)
            activity.SetTag("gen_ai.usage.input_tokens", inputTokens.Value);
        if (outputTokens.HasValue)
            activity.SetTag("gen_ai.usage.output_tokens", outputTokens.Value);
        if (temperature.HasValue)
            activity.SetTag("gen_ai.request.temperature", temperature.Value);
        if (topP.HasValue)
            activity.SetTag("gen_ai.request.top_p", topP.Value);
        if (maxTokens.HasValue)
            activity.SetTag("gen_ai.request.max_tokens", maxTokens.Value);
        if (frequencyPenalty.HasValue)
            activity.SetTag("gen_ai.request.frequency_penalty", frequencyPenalty.Value);
        if (presencePenalty.HasValue)
            activity.SetTag("gen_ai.request.presence_penalty", presencePenalty.Value);
    }

    /// <summary>
    /// Sets Langfuse-specific metadata attributes on an Activity.
    /// </summary>
    public static void SetLangfuseAttributes(
        Activity activity,
        string? userId = null,
        string? sessionId = null,
        Dictionary<string, object>? metadata = null)
    {
        if (userId != null)
            activity.SetTag("langfuse.user.id", userId);
        if (sessionId != null)
            activity.SetTag("langfuse.session.id", sessionId);
        if (metadata != null)
        {
            foreach (var (key, value) in metadata)
                activity.SetTag($"langfuse.metadata.{key}", value?.ToString());
        }
    }

    /// <summary>
    /// Posts a score to Langfuse via the REST API.
    /// </summary>
    public async Task PostScoreAsync(string traceId, string name, double value, string? comment = null)
    {
        var payload = new Dictionary<string, object?>
        {
            ["traceId"] = traceId,
            ["name"] = name,
            ["value"] = value,
            ["comment"] = comment
        };

        var json = JsonSerializer.Serialize(payload);
        var content = new StringContent(json, Encoding.UTF8, "application/json");

        var response = await _httpClient.PostAsync("api/public/scores", content);
        if (response.IsSuccessStatusCode)
            Console.WriteLine($"  Score '{name}' = {value} posted for trace {traceId}");
        else
            Console.WriteLine($"  WARNING: Failed to post score: {response.StatusCode}");
    }

    /// <summary>
    /// Fetches a prompt from Langfuse by name.
    /// </summary>
    public async Task<string?> GetPromptAsync(string name, int? version = null)
    {
        var url = $"api/public/v2/prompts/{Uri.EscapeDataString(name)}";
        if (version.HasValue)
            url += $"?version={version.Value}";

        var response = await _httpClient.GetAsync(url);
        if (!response.IsSuccessStatusCode)
            return null;

        var json = await response.Content.ReadAsStringAsync();
        using var doc = JsonDocument.Parse(json);

        if (doc.RootElement.TryGetProperty("prompt", out var promptElement))
        {
            if (promptElement.ValueKind == JsonValueKind.String)
                return promptElement.GetString();
            if (promptElement.ValueKind == JsonValueKind.Array)
                return promptElement.GetRawText();
        }

        return null;
    }

    /// <summary>
    /// Creates a text prompt in Langfuse.
    /// </summary>
    public async Task<bool> CreatePromptAsync(string name, string promptContent, Dictionary<string, string>? config = null)
    {
        var payload = new Dictionary<string, object?>
        {
            ["name"] = name,
            ["prompt"] = promptContent,
            ["type"] = "text",
            ["isActive"] = true
        };

        if (config != null)
            payload["config"] = config;

        var json = JsonSerializer.Serialize(payload);
        var content = new StringContent(json, Encoding.UTF8, "application/json");

        var response = await _httpClient.PostAsync("api/public/v2/prompts", content);
        return response.IsSuccessStatusCode;
    }

    public void Flush() => _tracerProvider.ForceFlush();

    public void Dispose()
    {
        _tracerProvider.ForceFlush();
        _tracerProvider.Dispose();
        _httpClient.Dispose();
    }
}
