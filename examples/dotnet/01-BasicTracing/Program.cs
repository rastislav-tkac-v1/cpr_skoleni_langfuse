using System.ClientModel;
using System.Diagnostics;
using Azure.AI.OpenAI;
using LangfuseTraining.Shared;
using OpenAI.Chat;

// --- Example 01: Basic Tracing ---
// Demonstrates the simplest Langfuse integration: a single Azure OpenAI call
// wrapped in an OpenTelemetry span that gets exported to Langfuse.

Console.WriteLine("=== 01 - Basic Tracing ===\n");

// Initialize the Langfuse client (sets up OpenTelemetry + OTLP exporter)
using var langfuse = new LangfuseClient();

// Create an Azure OpenAI client
var client = new AzureOpenAIClient(
    new Uri(Configuration.AzureOpenAiEndpoint),
    new ApiKeyCredential(Configuration.AzureOpenAiApiKey));

var chatClient = client.GetChatClient(Configuration.AzureOpenAiDeploymentName);

var userMessage = "What are three benefits of using observability in LLM applications?";
Console.WriteLine($"User: {userMessage}\n");

// Start a trace span. Every Activity created from LangfuseClient.Source
// will be exported to Langfuse as part of the trace.
using (var activity = LangfuseClient.Source.StartActivity("basic-chat-completion"))
{
    if (activity != null)
    {
        // Set Langfuse-relevant attributes so the trace is enriched in the UI
        LangfuseClient.SetGenerationAttributes(activity,
            model: Configuration.AzureOpenAiDeploymentName,
            input: userMessage);

        // Call Azure OpenAI
        var response = await chatClient.CompleteChatAsync(
            [new UserChatMessage(userMessage)]);

        var result = response.Value;
        var outputText = result.Content[0].Text;

        // Add the output to the span
        LangfuseClient.SetGenerationAttributes(activity,
            model: Configuration.AzureOpenAiDeploymentName,
            output: outputText,
            inputTokens: result.Usage.InputTokenCount,
            outputTokens: result.Usage.OutputTokenCount);

        Console.WriteLine($"Assistant: {outputText}\n");
        Console.WriteLine($"Tokens: {result.Usage.InputTokenCount} input, {result.Usage.OutputTokenCount} output");
        Console.WriteLine($"Trace ID: {activity.TraceId}");
    }
}

// Ensure all spans are flushed to Langfuse before exit
langfuse.Flush();
Console.WriteLine("\nTrace sent to Langfuse. Check your Langfuse dashboard.");
