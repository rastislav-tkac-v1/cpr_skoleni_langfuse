# .NET Direct REST API Integration with Langfuse

Use the Langfuse REST API for capabilities not available via OTEL: prompt management and scoring.

## Authentication

All API calls use HTTP Basic Auth with your Langfuse public key as username and secret key as password.

```csharp
var httpClient = new HttpClient();
httpClient.BaseAddress = new Uri("http://localhost:3000");

var credentials = Convert.ToBase64String(
    Encoding.UTF8.GetBytes($"{publicKey}:{secretKey}"));
httpClient.DefaultRequestHeaders.Authorization =
    new AuthenticationHeaderValue("Basic", credentials);
```

## Prompt Management

### Fetch a Prompt

```csharp
// GET /api/public/v2/prompts/{name}?label=production
var response = await httpClient.GetAsync(
    $"/api/public/v2/prompts/my-prompt?label=production");

var json = await response.Content.ReadFromJsonAsync<JsonElement>();
var promptText = json.GetProperty("prompt").GetString();
var version = json.GetProperty("version").GetInt32();
```

### Fetch a Chat Prompt (messages array)

```csharp
var response = await httpClient.GetAsync(
    $"/api/public/v2/prompts/my-chat-prompt?label=production");

var json = await response.Content.ReadFromJsonAsync<JsonElement>();
var promptMessages = json.GetProperty("prompt").EnumerateArray()
    .Select(m => new
    {
        Role = m.GetProperty("role").GetString(),
        Content = m.GetProperty("content").GetString()
    }).ToList();
```

### Create/Update a Prompt

```csharp
var payload = new
{
    name = "my-prompt",
    prompt = "You are a helpful assistant. Answer the question: {{question}}",
    type = "text",       // "text" or "chat"
    labels = new[] { "staging" },
    config = new { temperature = 0.7, model = "gpt-4o" }
};

var response = await httpClient.PostAsJsonAsync(
    "/api/public/v2/prompts", payload);
```

### Compile a Prompt (Variable Substitution)

Langfuse prompts use `{{variable}}` syntax. Compile client-side:

```csharp
static string CompilePrompt(string template, Dictionary<string, string> variables)
{
    var result = template;
    foreach (var (key, value) in variables)
    {
        result = result.Replace($"{{{{{key}}}}}", value);
    }
    return result;
}

// Usage
var compiled = CompilePrompt(promptText, new Dictionary<string, string>
{
    ["question"] = "What is the VPN policy?"
});
```

## Scoring

### Post a Score to a Trace

```csharp
var score = new
{
    traceId = "trace-id-from-otel",  // The OTEL trace ID
    name = "user-feedback",
    value = 1.0,                      // Numeric score
    comment = "Good answer",
    dataType = "NUMERIC"              // NUMERIC, BOOLEAN, or CATEGORICAL
};

await httpClient.PostAsJsonAsync("/api/public/scores", score);
```

### Getting the Trace ID from OTEL

```csharp
using var activity = AppActivitySource.StartActivity("my-trace");
var traceId = activity?.TraceId.ToString();
// Use this traceId when posting scores
```

## Datasets (for Evaluation)

### Create a Dataset

```csharp
var dataset = new { name = "my-eval-dataset" };
await httpClient.PostAsJsonAsync("/api/public/v2/datasets", dataset);
```

### Add Dataset Items

```csharp
var item = new
{
    datasetName = "my-eval-dataset",
    input = new { question = "What is the password policy?" },
    expectedOutput = new { answer = "Passwords must be 14+ characters..." }
};
await httpClient.PostAsJsonAsync("/api/public/v2/dataset-items", item);
```

> **Note**: While datasets can be managed via REST API in .NET, running full evaluation experiments (with automated task execution and scoring) is much more practical using the Langfuse Python SDK. See the Python examples for evaluation workflows.

## Error Handling

```csharp
try
{
    var response = await httpClient.GetAsync($"/api/public/v2/prompts/{name}");
    response.EnsureSuccessStatusCode();
    return await response.Content.ReadFromJsonAsync<JsonElement>();
}
catch (HttpRequestException ex)
{
    // Langfuse is unreachable or returned an error
    // Fall back to cached or default prompt
    Console.WriteLine($"Langfuse API error: {ex.Message}");
    return cachedPrompt;
}
```
