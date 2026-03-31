namespace LangfuseTraining.Shared;

/// <summary>
/// Loads configuration from a .env file located at the repository root (../../.env relative to examples/dotnet/).
/// </summary>
public static class Configuration
{
    public static string AzureOpenAiEndpoint { get; private set; } = "";
    public static string AzureOpenAiApiKey { get; private set; } = "";
    public static string AzureOpenAiDeploymentName { get; private set; } = "";
    public static string AzureOpenAiEmbeddingDeploymentName { get; private set; } = "";
    public static string LangfuseHost { get; private set; } = "";
    public static string LangfusePublicKey { get; private set; } = "";
    public static string LangfuseSecretKey { get; private set; } = "";
    public static string OtelEndpoint { get; private set; } = "";

    static Configuration()
    {
        Load();
    }

    private static void Load()
    {
        // Resolve .env path: ../../.env relative to examples/dotnet/
        var baseDir = AppContext.BaseDirectory;
        var envPath = Path.GetFullPath(Path.Combine(baseDir, "..", "..", "..", "..", "..", "..", ".env"));

        // Also try a more direct path from the working directory
        if (!File.Exists(envPath))
        {
            envPath = Path.GetFullPath(Path.Combine(Directory.GetCurrentDirectory(), "..", "..", ".env"));
        }
        if (!File.Exists(envPath))
        {
            envPath = Path.GetFullPath(Path.Combine(Directory.GetCurrentDirectory(), ".env"));
        }

        if (!File.Exists(envPath))
        {
            Console.WriteLine($"WARNING: .env file not found. Falling back to environment variables.");
            LoadFromEnvironment();
            return;
        }

        Console.WriteLine($"Loading configuration from: {envPath}");
        var values = ParseEnvFile(envPath);

        AzureOpenAiEndpoint = GetValue(values, "AZURE_OPENAI_ENDPOINT");
        AzureOpenAiApiKey = GetValue(values, "AZURE_OPENAI_API_KEY");
        AzureOpenAiDeploymentName = GetValue(values, "AZURE_OPENAI_DEPLOYMENT_NAME");
        AzureOpenAiEmbeddingDeploymentName = GetValue(values, "AZURE_OPENAI_EMBEDDING_DEPLOYMENT_NAME");
        // Accept both LANGFUSE_HOST and LANGFUSE_BASE_URL (Langfuse UI copies the latter)
        LangfuseHost = GetValue(values, "LANGFUSE_HOST");
        if (string.IsNullOrEmpty(LangfuseHost))
            LangfuseHost = GetValue(values, "LANGFUSE_BASE_URL");
        LangfusePublicKey = GetValue(values, "LANGFUSE_PUBLIC_KEY");
        LangfuseSecretKey = GetValue(values, "LANGFUSE_SECRET_KEY");

        // OTEL endpoint: Langfuse expects traces at {host}/api/public/otel/v1/traces
        OtelEndpoint = GetValue(values, "OTEL_EXPORTER_OTLP_ENDPOINT");
        if (string.IsNullOrEmpty(OtelEndpoint) && !string.IsNullOrEmpty(LangfuseHost))
        {
            OtelEndpoint = $"{LangfuseHost.TrimEnd('/')}/api/public/otel/v1/traces";
        }
        else if (!string.IsNullOrEmpty(OtelEndpoint) && !OtelEndpoint.Contains("/v1/traces"))
        {
            OtelEndpoint = $"{OtelEndpoint.TrimEnd('/')}/v1/traces";
        }
    }

    private static void LoadFromEnvironment()
    {
        AzureOpenAiEndpoint = Environment.GetEnvironmentVariable("AZURE_OPENAI_ENDPOINT") ?? "";
        AzureOpenAiApiKey = Environment.GetEnvironmentVariable("AZURE_OPENAI_API_KEY") ?? "";
        AzureOpenAiDeploymentName = Environment.GetEnvironmentVariable("AZURE_OPENAI_DEPLOYMENT_NAME") ?? "";
        AzureOpenAiEmbeddingDeploymentName = Environment.GetEnvironmentVariable("AZURE_OPENAI_EMBEDDING_DEPLOYMENT_NAME") ?? "";
        LangfuseHost = Environment.GetEnvironmentVariable("LANGFUSE_HOST") ?? "";
        LangfusePublicKey = Environment.GetEnvironmentVariable("LANGFUSE_PUBLIC_KEY") ?? "";
        LangfuseSecretKey = Environment.GetEnvironmentVariable("LANGFUSE_SECRET_KEY") ?? "";
        OtelEndpoint = Environment.GetEnvironmentVariable("OTEL_EXPORTER_OTLP_ENDPOINT") ?? "";
    }

    private static Dictionary<string, string> ParseEnvFile(string path)
    {
        var values = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);

        foreach (var line in File.ReadAllLines(path))
        {
            var trimmed = line.Trim();
            if (string.IsNullOrEmpty(trimmed) || trimmed.StartsWith('#'))
                continue;

            var eqIndex = trimmed.IndexOf('=');
            if (eqIndex < 0) continue;

            var key = trimmed[..eqIndex].Trim();
            var value = trimmed[(eqIndex + 1)..].Trim();

            // Strip surrounding quotes
            if (value.Length >= 2 &&
                ((value.StartsWith('"') && value.EndsWith('"')) ||
                 (value.StartsWith('\'') && value.EndsWith('\''))))
            {
                value = value[1..^1];
            }

            values[key] = value;
        }

        return values;
    }

    private static string GetValue(Dictionary<string, string> values, string key)
    {
        if (values.TryGetValue(key, out var val) && !string.IsNullOrEmpty(val))
            return val;

        return Environment.GetEnvironmentVariable(key) ?? "";
    }
}
