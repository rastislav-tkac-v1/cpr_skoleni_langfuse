using System.ClientModel;
using System.Diagnostics;
using Azure.AI.OpenAI;
using LangfuseTraining.Shared;
using OpenAI.Chat;

// --- Example 02: Spans and Generations ---
// Demonstrates nested spans (parent-child relationships), metadata, and scoring.
// Pipeline: classify user input -> generate response based on classification.

Console.WriteLine("=== 02 - Spans and Generations ===\n");

using var langfuse = new LangfuseClient();

var client = new AzureOpenAIClient(
    new Uri(Configuration.AzureOpenAiEndpoint),
    new ApiKeyCredential(Configuration.AzureOpenAiApiKey));
var chatClient = client.GetChatClient(Configuration.AzureOpenAiDeploymentName);

var userInput = "My laptop keeps crashing when I open more than 3 browser tabs. What should I do?";
Console.WriteLine($"User: {userInput}\n");

string? traceId = null;
string classification = "";
string finalResponse = "";

// Root span represents the entire pipeline trace.
// Setting user_id and session_id helps with filtering in Langfuse.
using (var rootActivity = LangfuseClient.Source.StartActivity("classify-and-respond"))
{
    if (rootActivity != null)
    {
        traceId = rootActivity.TraceId.ToString();

        // Langfuse metadata: attach user and session info to the trace
        LangfuseClient.SetLangfuseAttributes(rootActivity,
            userId: "user-42",
            sessionId: "session-abc-123",
            metadata: new Dictionary<string, object>
            {
                ["pipeline"] = "classify-and-respond",
                ["source"] = "training-example"
            });

        // --- Step 1: Classification span (child of root) ---
        using (var classifyActivity = LangfuseClient.Source.StartActivity(
            "classify-input", ActivityKind.Internal, rootActivity.Context))
        {
            if (classifyActivity != null)
            {
                var classifyPrompt = $"Classify the following user message into exactly one category: " +
                    $"'hardware', 'software', 'network', or 'general'.\n\n" +
                    $"User message: {userInput}\n\nCategory:";

                LangfuseClient.SetGenerationAttributes(classifyActivity,
                    model: Configuration.AzureOpenAiDeploymentName,
                    input: classifyPrompt);

                var classifyResponse = await chatClient.CompleteChatAsync(
                    [new UserChatMessage(classifyPrompt)]);

                classification = classifyResponse.Value.Content[0].Text.Trim().ToLower();

                LangfuseClient.SetGenerationAttributes(classifyActivity,
                    model: Configuration.AzureOpenAiDeploymentName,
                    output: classification,
                    inputTokens: classifyResponse.Value.Usage.InputTokenCount,
                    outputTokens: classifyResponse.Value.Usage.OutputTokenCount);

                classifyActivity.SetTag("classification.result", classification);
                Console.WriteLine($"Classification: {classification}");
            }
        }

        // --- Step 2: Response generation span (child of root) ---
        using (var generateActivity = LangfuseClient.Source.StartActivity(
            "generate-response", ActivityKind.Internal, rootActivity.Context))
        {
            if (generateActivity != null)
            {
                var generatePrompt = $"You are a helpful IT support assistant. " +
                    $"The user's issue has been classified as: {classification}.\n\n" +
                    $"Provide a helpful, concise response to their question.\n\n" +
                    $"User: {userInput}\n\nAssistant:";

                LangfuseClient.SetGenerationAttributes(generateActivity,
                    model: Configuration.AzureOpenAiDeploymentName,
                    input: generatePrompt);

                var genResponse = await chatClient.CompleteChatAsync(
                    [new UserChatMessage(generatePrompt)]);

                finalResponse = genResponse.Value.Content[0].Text;

                LangfuseClient.SetGenerationAttributes(generateActivity,
                    model: Configuration.AzureOpenAiDeploymentName,
                    output: finalResponse,
                    inputTokens: genResponse.Value.Usage.InputTokenCount,
                    outputTokens: genResponse.Value.Usage.OutputTokenCount);

                Console.WriteLine($"\nAssistant: {finalResponse}");
            }
        }
    }
}

// Flush traces before posting the score (score needs a valid trace ID)
langfuse.Flush();

// --- Post a score to evaluate the trace ---
// Scores in Langfuse let you track quality metrics (manual feedback, automated evals, etc.)
if (traceId != null)
{
    Console.WriteLine($"\nTrace ID: {traceId}");
    await langfuse.PostScoreAsync(traceId, "quality", 0.9, "Correctly classified and provided relevant help");
}

Console.WriteLine("\nTrace with nested spans and score sent to Langfuse.");
