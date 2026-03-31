# Evaluation

### Module 6: Datasets, Experiments, and Scoring

Note: Evaluation is how you move from "I think this prompt works" to "I know this prompt scores 0.92 on our benchmark." This module covers Langfuse's evaluation framework end to end.

---

## Why Evaluate?

--

### Without Systematic Evaluation

```
"I changed the prompt and it seems better"
"Let me try a few examples manually"
"Ship it, we'll see if users complain"
```

### With Systematic Evaluation

```
"Prompt v3 scores 0.91 vs v2's 0.85 on 200 test cases"
"GPT-4o-mini passes 94% of our accuracy checks"
"Regression detected: faithfulness dropped from 0.88 to 0.72"
```

Note: Manual testing gives you a false sense of confidence. You test 5 examples, they look good, you ship. Then edge cases break in production. Systematic evaluation catches regressions before your users do.

--

## What to Evaluate

| Dimension | Question | Method |
|---|---|---|
| **Correctness** | Is the answer right? | Exact match, LLM-as-judge |
| **Relevance** | Does it answer the question? | LLM-as-judge |
| **Faithfulness** | Is it grounded in context? | LLM-as-judge |
| **Format** | Is the output valid JSON/etc? | Heuristic |
| **Toxicity** | Is the output safe? | Classifier |
| **Latency** | Is it fast enough? | Threshold check |
| **Cost** | Is it within budget? | Threshold check |

Note: You do not need all of these. Start with correctness and relevance. Add faithfulness for RAG apps. Add format checks for structured output. Layer in more dimensions as your quality bar rises.

---

## Langfuse Evaluation Concepts

```
Dataset
 ├── Dataset Item 1
 │    ├── input: "What is the capital of France?"
 │    └── expected_output: "Paris"
 ├── Dataset Item 2
 │    ├── input: "What is 2 + 2?"
 │    └── expected_output: "4"
 └── ...

Experiment Run
 ├── task_function(item.input) → actual_output
 ├── evaluator(actual_output, expected_output) → score
 └── results stored as traces + scores in Langfuse
```

Note: The evaluation flow is: create a dataset with input-output pairs, define a task function that produces output, define evaluator functions that score the output, run the experiment, and view results. Let's walk through each step.

--

## Concepts at a Glance

| Concept | Description |
|---|---|
| **Dataset** | Named collection of test items |
| **Dataset Item** | One test case: input + expected_output + metadata |
| **Experiment Run** | One execution of all items through a task + evaluator |
| **Task Function** | Your LLM pipeline (produces actual output) |
| **Evaluator** | Scores the output (heuristic, LLM, or human) |

Note: Datasets are versioned and can be created from production traces or imported. Items are immutable once created. Experiment runs are comparable across different prompts, models, or code versions.

---

## Creating Datasets

--

### In the UI

1. Go to **Datasets** in the sidebar
2. Click **+ New Dataset**
3. Name it (e.g., `qa-golden-set`)
4. Add items one by one, or import JSON

Note: The UI is great for small datasets and for curating items from production traces. For larger datasets, use the SDK.

--

### Via Python SDK

```python
from langfuse import Langfuse

lf = Langfuse()

# Create the dataset
dataset = lf.create_dataset(name="qa-golden-set")

# Add items
items = [
    {"input": {"question": "What is the capital of France?"},
     "expected_output": "Paris"},
    {"input": {"question": "What is the largest planet?"},
     "expected_output": "Jupiter"},
    {"input": {"question": "Who wrote Hamlet?"},
     "expected_output": "William Shakespeare"},
]

for item in items:
    lf.create_dataset_item(
        dataset_name="qa-golden-set",
        input=item["input"],
        expected_output=item["expected_output"],
    )
```

Note: Each item has an input (what goes into your pipeline) and an expected_output (the ground truth). The input can be any JSON structure, not just a string. This lets you pass complex inputs like conversation history or retrieval context.

--

### From Production Traces

```python
# Find high-quality traces and add to dataset
traces = lf.fetch_traces(
    tags=["user_feedback:positive"],
    limit=50,
)

for trace in traces.data:
    lf.create_dataset_item(
        dataset_name="qa-golden-set",
        input={"question": trace.input},
        expected_output=trace.output,
        source_trace_id=trace.id,
    )
```

Note: Creating datasets from production traces is powerful. Filter for traces with positive user feedback, human review scores, or other quality signals. This builds a realistic test set that reflects actual usage patterns.

---

## Running Experiments

--

### The Pattern

```python
from langfuse import observe, get_client, Evaluation

# 1. Define your task function
@observe()
def my_task(question: str) -> str:
    response = openai.chat.completions.create(
        model="gpt-4o-mini",
        max_completion_tokens=200,
        messages=[
            {"role": "system", "content": "Be concise."},
            {"role": "user", "content": question},
        ],
    )
    return response.choices[0].message.content

# 2. Define your evaluator (keyword args + Evaluation return)
def exact_match(*, output, expected_output, **kwargs):
    passed = expected_output.lower() in output.lower()
    return Evaluation(
        name="exact_match",
        value=1.0 if passed else 0.0,
    )
```

Note: The task function is your actual LLM pipeline, decorated with @observe so it creates a trace. Evaluators receive keyword args (input, output, expected_output, metadata) and return an Evaluation object. Keep evaluators simple and focused on one dimension.

--

### Running the Experiment with run_experiment()

```python
dataset = lf.get_dataset("qa-golden-set")

def task(item):
    return my_task(item.input["question"])

lf.run_experiment(
    name="gpt4o-mini-v1",
    data=dataset.items,
    task=task,
    evaluators=[exact_match],
)
```

Note: run_experiment() handles trace creation, dataset linking, running evaluators, and scoring automatically. The name parameter groups all items into one experiment. Use descriptive names like "gpt4o-mini-v1" or "prompt-v3-temp0" so you can compare runs later.

--

### Comparing Experiments

Run the same dataset with different configurations:

```python
experiments = [
    ("gpt4o-mini-v1", "gpt-4o-mini", 0.0),
    ("gpt4o-v1",      "gpt-4o",      0.0),
    ("gpt4o-mini-t03", "gpt-4o-mini", 0.3),
]

for run_name, model, temp in experiments:
    def make_task(m, t):
        def task(item):
            return my_task_with_config(
                item.input["question"], model=m, temperature=t)
        return task

    lf.run_experiment(
        name=run_name,
        data=dataset.items,
        task=make_task(model, temp),
        evaluators=[exact_match],
    )
```

Note: Now you have three experiment runs on the same dataset. In the Langfuse UI, you can compare them side by side with average scores, score distributions, and per-item breakdowns. This is the core evaluation workflow.

---

## Evaluator Types

--

### 1. Exact Match

```python
from langfuse import Evaluation

def exact_match(*, output, expected_output, **kwargs):
    passed = expected_output.lower() in output.lower()
    return Evaluation(
        name="exact_match",
        value=1.0 if passed else 0.0,
    )
```

- Simplest evaluator
- Good for classification, entity extraction
- Brittle for free-text answers

Note: Exact match works when there is a clear right answer. "Paris" either appears in the output or it does not. It falls apart for open-ended questions where many phrasings are correct. Evaluators receive keyword args and return Evaluation objects.

--

### 2. Heuristic Evaluators

```python
import json, re
from langfuse import Evaluation

def is_valid_json(*, output, **kwargs):
    try:
        json.loads(output)
        return Evaluation(name="valid_json", value=1.0)
    except json.JSONDecodeError:
        return Evaluation(name="valid_json", value=0.0)

def has_citation(*, output, **kwargs):
    found = bool(re.search(r'\[[\d]+\]', output))
    return Evaluation(name="has_citation", value=1.0 if found else 0.0)

def within_length(*, output, **kwargs):
    ok = len(output.split()) <= 100
    return Evaluation(name="within_length", value=1.0 if ok else 0.0)
```

Note: Heuristic evaluators check structural properties of the output. They are fast, deterministic, and cheap. Use them for format validation, length checks, presence of required elements, etc. All evaluators use the keyword-args signature and return Evaluation objects.

--

### 3. LLM-as-Judge

```python
from langfuse import observe, Evaluation

@observe()
def llm_judge_relevance(*, input, output,
                         expected_output, **kwargs):
    question = input["question"]
    response = openai.chat.completions.create(
        model="gpt-4o",  # judge with stronger model
        temperature=0.0,
        max_completion_tokens=10,
        messages=[
            {"role": "system", "content": """
Rate how well the answer addresses the question.
Return ONLY a number from 0.0 to 1.0.
1.0 = perfectly relevant
0.0 = completely irrelevant"""},
            {"role": "user", "content": f"""
Question: {question}
Answer: {output}
Expected: {expected_output}

Score:"""},
        ],
    )
    score = float(response.choices[0].message.content.strip())
    return Evaluation(
        name="relevance",
        value=max(0.0, min(1.0, score)),
    )
```

Note: LLM-as-judge uses a stronger model (typically GPT-4o) to evaluate the output of a weaker or different model. This handles nuance that exact match and heuristics cannot. The trade-off is cost and non-determinism. Always use temperature 0 for judge calls. The evaluator uses the same keyword-args signature and returns an Evaluation object.

--

### LLM-as-Judge: Best Practices

- Use a **stronger model** as judge (GPT-4o for judging GPT-4o-mini)
- **Temperature 0** for consistency
- Ask for a **numeric score** with clear rubric
- Include the **original question** and **expected output** for context
- **Validate** the returned score (parse, clamp to range)
- Consider **multiple judge calls** and averaging for critical evals

Note: LLM judges are not perfect. They have biases -- they tend to prefer longer, more detailed answers. Be explicit in your rubric about what good looks like. For high-stakes evaluations, use multiple judge prompts and average the scores.

---

## Viewing Results in Langfuse

--

### Experiment Comparison Table

In the **Datasets** section, click on your dataset to see:

| Run Name | Avg Score | Items | Duration |
|---|---|---|---|
| gpt4o-mini-v1 | 0.85 | 50 | 12s |
| gpt4o-v1 | 0.92 | 50 | 34s |
| gpt4o-mini-t03 | 0.83 | 50 | 11s |

Note: The comparison table shows aggregate scores per experiment run. Click into a run to see per-item scores and the actual inputs/outputs. This is where you identify which specific items your model struggles with.

--

### Per-Item Drill-Down

Click on an experiment run to see:

- Each item's **input**, **expected output**, **actual output**
- **Score** per evaluator
- Link to the **full trace** (with token counts, latency)
- Side-by-side comparison across runs

Note: The per-item view is invaluable for debugging. When your average score drops, drill into the failing items. Often a small number of items account for most of the score difference. Understanding why those items fail guides your next prompt iteration.

--

### Score Distribution

```
Score Distribution for "exact_match":

1.0  ████████████████████████████████████  85%
0.5  ██                                     3%
0.0  ██████                                12%
```

Note: The distribution tells you more than the average. A 0.85 average could be 85% perfect and 15% completely wrong, or it could be everything at 0.85. The former suggests specific failure modes to fix; the latter suggests a general quality ceiling.

---

## Full Example: End to End

```python
from langfuse import Langfuse, observe, get_client, Evaluation
from langfuse.openai import openai

lf = Langfuse()

# Step 1: Create dataset
lf.create_dataset(name="capital-cities")
for q, a in [("France", "Paris"), ("Japan", "Tokyo"),
             ("Brazil", "Brasilia"), ("Egypt", "Cairo")]:
    lf.create_dataset_item(
        dataset_name="capital-cities",
        input={"question": f"Capital of {q}?"},
        expected_output=a,
    )

# Step 2: Task function
@observe()
def answer(question):
    r = openai.chat.completions.create(
        model="gpt-4o-mini", temperature=0,
        max_completion_tokens=100,
        messages=[{"role": "user", "content": question}])
    return r.choices[0].message.content

# Step 3: Evaluator (keyword args + Evaluation return)
def exact_match(*, output, expected_output, **kwargs):
    passed = expected_output.lower() in output.lower()
    return Evaluation(name="exact_match",
                      value=1.0 if passed else 0.0)

# Step 4: Run experiment
dataset = lf.get_dataset("capital-cities")
lf.run_experiment(
    name="mini-v1",
    data=dataset.items,
    task=lambda item: answer(item.input["question"]),
    evaluators=[exact_match],
)
```

Note: This is a complete, runnable example. Copy it, run it, and check the results in the Langfuse UI. You should see the dataset with 4 items and one experiment run with scores. The run_experiment() method handles trace creation, dataset linking, and scoring automatically.

---

## Key Takeaways

1. **Datasets** hold input + expected_output pairs
2. Use `lf.run_experiment()` to execute your pipeline against the dataset
3. **Evaluators** receive keyword args and return `Evaluation` objects
4. Use the experiment **name** to compare different configurations
5. **LLM-as-judge** handles nuance but costs more
6. **Drill into failing items** to guide prompt improvements
7. Evaluation is **iterative**: improve, re-run, compare

Note: Make evaluation a habit, not a one-time activity. Run evaluations before every prompt change, model change, or code change that affects LLM output. Langfuse makes this fast enough to be part of your development loop.

---

## Next: RAG Evaluation →

Note: Now let's apply these evaluation concepts to the specific challenge of Retrieval-Augmented Generation, where both retrieval quality and generation quality matter.
