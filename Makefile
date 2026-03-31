.PHONY: up down verify slides test-python test-dotnet clean

# Start local Langfuse stack
up:
	docker compose up -d

# Stop local Langfuse stack
down:
	docker compose down

# Verify Langfuse is running
verify:
	@echo "Checking Langfuse health..."
	@curl -sf http://localhost:3000/api/public/health | python3 -m json.tool || echo "Langfuse is not running. Run 'make up' first."

# Start slide presentation
slides:
	cd slides && npx reveal-md . --port 8000

# Run Python examples (requires .env and running Langfuse)
test-python:
	@echo "Running Python examples..."
	cd examples/python && python 01_basic_tracing.py
	cd examples/python && python 02_spans_and_generations.py
	cd examples/python && python 03_prompt_management.py
	cd examples/python && python 04_fallback_strategy.py
	cd examples/python && python 05_model_selection.py
	cd examples/python && python 06_evaluation_datasets.py
	cd examples/python && python -m 07_rag_app
	cd examples/python && python 08_rag_evaluation.py
	@echo "All Python examples completed."

# Build and run .NET examples (requires .env and running Langfuse)
test-dotnet:
	@echo "Building .NET solution..."
	cd examples/dotnet && dotnet build LangfuseTraining.slnx
	@echo "Running .NET examples..."
	cd examples/dotnet && dotnet run --project 01-BasicTracing
	cd examples/dotnet && dotnet run --project 02-SpansAndGenerations
	cd examples/dotnet && dotnet run --project 03-PromptManagement
	cd examples/dotnet && dotnet run --project 04-FallbackStrategy
	cd examples/dotnet && dotnet run --project 05-RagApp
	@echo "All .NET examples completed."

# Remove Docker volumes (destructive!)
clean:
	docker compose down -v
