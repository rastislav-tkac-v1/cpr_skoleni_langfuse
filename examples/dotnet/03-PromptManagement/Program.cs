using System.ClientModel;
using System.Diagnostics;
using System.Text.RegularExpressions;
using Azure.AI.OpenAI;
using LangfuseTraining.Shared;
using OpenAI.Chat;

// --- Example 03: Prompt Management ---
// Demonstrates fetching prompts from Langfuse, creating them if they don't exist,
// compiling templates with variable substitution, and tracing the full flow.

Console.WriteLine("=== 03 - Prompt Management ===\n");

using var langfuse = new LangfuseClient();

var client = new AzureOpenAIClient(
    new Uri(Configuration.AzureOpenAiEndpoint),
    new ApiKeyCredential(Configuration.AzureOpenAiApiKey));
var chatClient = client.GetChatClient(Configuration.AzureOpenAiDeploymentName);

const string promptName = "it-support-assistant";

// The template uses {{variable}} placeholders, which is Langfuse's convention
const string promptTemplate =
    """
    You are an IT support assistant for {{company_name}}.
    Your role is to help employees with {{category}} issues.
    Be concise, professional, and provide step-by-step instructions when applicable.
    Always suggest contacting the helpdesk if the issue persists.

    User question: {{user_question}}

    Provide a helpful response:
    """;

using (var rootActivity = LangfuseClient.Source.StartActivity("prompt-management-flow"))
{
    if (rootActivity != null)
    {
        LangfuseClient.SetLangfuseAttributes(rootActivity,
            userId: "user-demo",
            metadata: new Dictionary<string, object> { ["example"] = "03-prompt-management" });

        string? promptContent = null;

        // --- Step 1: Try to fetch the prompt from Langfuse ---
        using (var fetchActivity = LangfuseClient.Source.StartActivity(
            "fetch-prompt", ActivityKind.Internal, rootActivity.Context))
        {
            Console.WriteLine($"Fetching prompt '{promptName}' from Langfuse...");
            promptContent = await langfuse.GetPromptAsync(promptName);

            if (promptContent != null)
            {
                Console.WriteLine("Prompt found in Langfuse.");
                fetchActivity?.SetTag("prompt.source", "langfuse");
            }
            else
            {
                Console.WriteLine("Prompt not found. Creating it in Langfuse...");
                fetchActivity?.SetTag("prompt.source", "created");

                // Create the prompt in Langfuse so it's available for future use
                var created = await langfuse.CreatePromptAsync(promptName, promptTemplate,
                    new Dictionary<string, string>
                    {
                        ["model"] = Configuration.AzureOpenAiDeploymentName,
                        ["temperature"] = "0.7"
                    });

                if (created)
                {
                    Console.WriteLine("Prompt created successfully in Langfuse.");
                    promptContent = promptTemplate;
                }
                else
                {
                    Console.WriteLine("Failed to create prompt. Using local template.");
                    promptContent = promptTemplate;
                }
            }

            fetchActivity?.SetTag("prompt.name", promptName);
        }

        // --- Step 2: Compile the prompt by replacing {{variable}} placeholders ---
        var variables = new Dictionary<string, string>
        {
            ["company_name"] = "AcmeCorp",
            ["category"] = "software",
            ["user_question"] = "How do I request new software to be installed on my laptop?"
        };

        // Replace all {{key}} placeholders with their values
        var compiledPrompt = CompilePrompt(promptContent, variables);
        Console.WriteLine($"\nCompiled prompt:\n{compiledPrompt}\n");

        // --- Step 3: Call Azure OpenAI with the compiled prompt ---
        using (var genActivity = LangfuseClient.Source.StartActivity(
            "generate-with-managed-prompt", ActivityKind.Internal, rootActivity.Context))
        {
            if (genActivity != null)
            {
                genActivity.SetTag("prompt.name", promptName);
                genActivity.SetTag("prompt.variables", string.Join(", ", variables.Keys));

                LangfuseClient.SetGenerationAttributes(genActivity,
                    model: Configuration.AzureOpenAiDeploymentName,
                    input: compiledPrompt);

                var response = await chatClient.CompleteChatAsync(
                    [new UserChatMessage(compiledPrompt)]);

                var result = response.Value;
                var output = result.Content[0].Text;

                LangfuseClient.SetGenerationAttributes(genActivity,
                    model: Configuration.AzureOpenAiDeploymentName,
                    output: output,
                    inputTokens: result.Usage.InputTokenCount,
                    outputTokens: result.Usage.OutputTokenCount);

                Console.WriteLine($"Assistant: {output}");
            }
        }
    }
}

langfuse.Flush();
Console.WriteLine("\nPrompt management trace sent to Langfuse.");

// --- Helper: compile prompt by replacing {{variable}} placeholders ---
static string CompilePrompt(string template, Dictionary<string, string> variables)
{
    var result = template;
    foreach (var (key, value) in variables)
    {
        result = result.Replace($"{{{{{key}}}}}", value);
    }
    return result;
}
