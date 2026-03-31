# Python Langfuse SDK Quickstart

## Installation

```bash
pip install langfuse openai python-dotenv
```

## Configuration

```python
import os
from dotenv import load_dotenv

load_dotenv()  # Loads from .env file

# The SDK auto-reads these environment variables:
# LANGFUSE_PUBLIC_KEY, LANGFUSE_SECRET_KEY, LANGFUSE_HOST
```

## Approach 1: Drop-in OpenAI Replacement (Easiest)

```python
# Replace: from openai import AzureOpenAI
# With:
from langfuse.openai import AzureOpenAI

client = AzureOpenAI(
    azure_endpoint=os.getenv("AZURE_OPENAI_ENDPOINT"),
    api_key=os.getenv("AZURE_OPENAI_API_KEY"),
    api_version=os.getenv("AZURE_OPENAI_API_VERSION"),
)

# All calls are automatically traced to Langfuse
response = client.chat.completions.create(
    model=os.getenv("AZURE_OPENAI_DEPLOYMENT_NAME"),
    messages=[{"role": "user", "content": "Hello!"}],
    # Langfuse-specific parameters (optional):
    name="my-generation",
    trace_id="custom-trace-id",
    metadata={"user_id": "user-123"},
)
```

## Approach 2: @observe Decorator (Recommended)

```python
from langfuse.decorators import observe, langfuse_context
from openai import AzureOpenAI

client = AzureOpenAI(
    azure_endpoint=os.getenv("AZURE_OPENAI_ENDPOINT"),
    api_key=os.getenv("AZURE_OPENAI_API_KEY"),
    api_version=os.getenv("AZURE_OPENAI_API_VERSION"),
)

@observe()
def classify_input(text: str) -> str:
    """Each @observe call creates a span in the trace."""
    response = client.chat.completions.create(
        model=os.getenv("AZURE_OPENAI_DEPLOYMENT_NAME"),
        messages=[
            {"role": "system", "content": "Classify the input as: question, complaint, or feedback."},
            {"role": "user", "content": text},
        ],
    )
    result = response.choices[0].message.content

    # Add metadata to the current observation
    langfuse_context.update_current_observation(
        output=result,
        metadata={"model": response.model},
    )
    return result

@observe()
def generate_response(text: str, category: str) -> str:
    """Nested @observe calls create child spans."""
    response = client.chat.completions.create(
        model=os.getenv("AZURE_OPENAI_DEPLOYMENT_NAME"),
        messages=[
            {"role": "system", "content": f"Respond to this {category}: {text}"},
            {"role": "user", "content": text},
        ],
    )
    return response.choices[0].message.content

@observe()
def handle_request(text: str) -> str:
    """Top-level function creates the trace."""
    langfuse_context.update_current_trace(
        user_id="user-123",
        session_id="session-456",
        tags=["production"],
    )

    category = classify_input(text)
    response = generate_response(text, category)

    # Score the trace
    langfuse_context.score_current_trace(
        name="quality",
        value=1.0,
        comment="Automated score",
    )
    return response

# Run
result = handle_request("Why is my order delayed?")
print(result)

# Important: flush before exit
from langfuse import Langfuse
Langfuse().flush()
```

## Prompt Management

```python
from langfuse import Langfuse

langfuse = Langfuse()

# Fetch a prompt
prompt = langfuse.get_prompt("my-prompt", label="production")

# Compile with variables
compiled = prompt.compile(question="What is the VPN policy?")

# Use in a generation (for text prompts)
response = client.chat.completions.create(
    model="gpt-4o",
    messages=[{"role": "user", "content": compiled}],
)

# For chat prompts, compile returns a messages list
chat_prompt = langfuse.get_prompt("my-chat-prompt", type="chat")
messages = chat_prompt.compile(question="What is the VPN policy?")
response = client.chat.completions.create(
    model="gpt-4o",
    messages=messages,
)
```

## Fallback for Prompt Management

```python
prompt = langfuse.get_prompt(
    "my-prompt",
    label="production",
    cache_ttl_seconds=300,       # Cache for 5 minutes
    fallback="Default prompt: Answer the question: {{question}}",
)
```

## Flushing

The SDK sends data asynchronously. Always flush before your application exits:

```python
langfuse.flush()
# or if using decorators:
from langfuse.decorators import langfuse_context
langfuse_context.flush()
```
