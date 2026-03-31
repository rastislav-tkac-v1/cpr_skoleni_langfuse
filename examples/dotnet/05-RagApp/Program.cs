using System.ClientModel;
using Azure.AI.OpenAI;
using LangfuseTraining.Shared;
using LangfuseTraining.RagApp;

// --- Example 05: RAG Application ---
// Complete Retrieval-Augmented Generation app with full Langfuse tracing.
// Loads documents, generates embeddings, then runs an interactive Q&A loop.
// Each question creates a traced pipeline: retrieve -> augment prompt -> generate answer.

Console.WriteLine("=== 05 - RAG Application ===\n");

// Initialize services
using var langfuse = new LangfuseClient();

var openAiClient = new AzureOpenAIClient(
    new Uri(Configuration.AzureOpenAiEndpoint),
    new ApiKeyCredential(Configuration.AzureOpenAiApiKey));

// --- Step 1: Load and index documents ---
Console.WriteLine("Loading knowledge base...");
var documents = DocumentLoader.LoadDocuments();
Console.WriteLine($"Loaded {documents.Count} documents.\n");

var vectorStore = new InMemoryVectorStore(openAiClient, Configuration.AzureOpenAiEmbeddingDeploymentName);
await vectorStore.IndexDocumentsAsync(documents);

// Create the RAG pipeline
var pipeline = new RagPipeline(vectorStore, openAiClient, Configuration.AzureOpenAiDeploymentName);

// --- Step 2: Interactive Q&A loop ---
Console.WriteLine("\nRAG system ready! Ask questions about the knowledge base.");
Console.WriteLine("Type 'exit' to quit.\n");

while (true)
{
    Console.Write("You: ");
    var question = Console.ReadLine()?.Trim();

    if (string.IsNullOrEmpty(question))
        continue;

    if (question.Equals("exit", StringComparison.OrdinalIgnoreCase))
    {
        Console.WriteLine("Goodbye!");
        break;
    }

    Console.WriteLine();

    try
    {
        var answer = await pipeline.AnswerAsync(question);
        Console.WriteLine($"\nAssistant: {answer}\n");
    }
    catch (Exception ex)
    {
        Console.WriteLine($"\nError: {ex.Message}\n");
    }

    // Flush after each question so traces appear in Langfuse promptly
    langfuse.Flush();
}

// Final flush before exit
langfuse.Flush();
Console.WriteLine("All traces sent to Langfuse.");
