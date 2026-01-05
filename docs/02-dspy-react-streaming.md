# DSPy ReAct Streaming

This document provides a deep dive into DSPy's ReAct module and streaming capabilities, based on analysis of the DSPy codebase and working implementations.

## ReAct Overview

**Location**: `/dspy/predict/react.py`

ReAct (Reasoning and Acting) implements an agent loop that alternates between:
1. **Thought**: Reasoning about the current state
2. **Action**: Selecting and calling a tool
3. **Observation**: Processing the tool result

```python
class ReAct(Module):
    def __init__(
        self,
        signature: type["Signature"],
        tools: list[Callable],
        max_iters: int = 10
    ):
```

### Internal Structure

ReAct creates two internal predictors:

```python
# 1. react: generates thought + tool selection
self.react = dspy.Predict(react_signature)
# react_signature includes:
#   - trajectory: str (input)
#   - next_thought: str (output)
#   - next_tool_name: Literal[tool_names] (output)
#   - next_tool_args: dict[str, Any] (output)

# 2. extract: extracts final answer from trajectory
self.extract = dspy.ChainOfThought(extract_signature)
# extract_signature includes:
#   - trajectory: str (input)
#   - [output fields from original signature]
```

### The Loop (`forward` method)

```python
def forward(self, **input_args):
    trajectory = {}

    for idx in range(self.max_iters):
        # 1. Get next thought and tool selection
        pred = self.react(trajectory=format(trajectory), **input_args)

        # 2. Store in trajectory
        trajectory[f"thought_{idx}"] = pred.next_thought
        trajectory[f"tool_name_{idx}"] = pred.next_tool_name
        trajectory[f"tool_args_{idx}"] = pred.next_tool_args

        # 3. Execute tool
        try:
            observation = self.tools[pred.next_tool_name](**pred.next_tool_args)
        except Exception as err:
            observation = f"Execution error: {err}"

        trajectory[f"observation_{idx}"] = observation

        # 4. Check termination
        if pred.next_tool_name == "finish":
            break

    # 5. Extract final answer
    extract = self.extract(trajectory=format(trajectory), **input_args)
    return dspy.Prediction(trajectory=trajectory, **extract)
```

### Async Variant (`aforward`)

```python
async def aforward(self, **input_args):
    # Same structure, but:
    # - Uses await for async tool calls
    # - Uses tool.acall() for async execution
```

---

## Streaming Architecture

**Location**: `/dspy/streaming/`

### Core Components

| File | Purpose |
|------|---------|
| `streamify.py` | Main streaming decorator |
| `streaming_listener.py` | Field-level token capture |
| `messages.py` | Status messages and callbacks |

### `streamify()` Function

```python
def streamify(
    program: Module,
    status_message_provider: StatusMessageProvider | None = None,
    stream_listeners: list[StreamListener] | None = None,
    include_final_prediction_in_output_stream: bool = True,
    is_async_program: bool = False,
    async_streaming: bool = True,
) -> Callable[..., AsyncGenerator]:
```

**Parameters**:
- `program`: The DSPy module to wrap (e.g., `ReAct`)
- `status_message_provider`: Custom status messages for tool/module events
- `stream_listeners`: List of `StreamListener` for specific fields
- `is_async_program`: Use `aforward` instead of `forward`
- `async_streaming`: Return async generator (recommended)

**Returns**: An async generator that yields:
- `StatusMessage`: Tool/module lifecycle events
- `StreamResponse`: Token-by-token streaming
- `Prediction`: Final result

### How Streaming Works

```
┌────────────────────────────────────────────────────────────┐
│                    streamify() wrapper                      │
│                                                            │
│  1. Sets up anyio MemoryObjectSendStream                   │
│  2. Creates task group with producer/consumer              │
│  3. Producer runs program.aforward() in background         │
│  4. Consumer yields chunks as they arrive                  │
└────────────────────────────────────────────────────────────┘
                           │
                           ▼
┌────────────────────────────────────────────────────────────┐
│                 LM._get_stream_completion_fn               │
│                 (dspy/clients/lm.py:291-336)               │
│                                                            │
│  - Intercepts LLM streaming responses                      │
│  - Attaches predict_id to each chunk                       │
│  - Sends chunks to MemoryObjectSendStream                  │
└────────────────────────────────────────────────────────────┘
                           │
                           ▼
┌────────────────────────────────────────────────────────────┐
│                    StreamListener                           │
│             (streaming_listener.py:21-348)                 │
│                                                            │
│  - Matches chunks by predict_id                            │
│  - Detects field boundaries (start/end markers)            │
│  - Buffers and yields tokens for specific fields           │
│  - Supports ChatAdapter, JSONAdapter, XMLAdapter           │
└────────────────────────────────────────────────────────────┘
                           │
                           ▼
┌────────────────────────────────────────────────────────────┐
│                   Consumer (your code)                      │
│                                                            │
│  async for chunk in stream_program(...):                   │
│      if isinstance(chunk, StatusMessage):                  │
│          # Handle tool call notifications                  │
│      elif isinstance(chunk, StreamResponse):               │
│          # Handle token streaming                          │
│      elif isinstance(chunk, Prediction):                   │
│          # Handle final result                             │
└────────────────────────────────────────────────────────────┘
```

---

## StreamListener Deep Dive

**Location**: `/dspy/streaming/streaming_listener.py`

### Constructor

```python
class StreamListener:
    def __init__(
        self,
        signature_field_name: str,
        predict: Predict | None = None,
        predict_name: str | None = None,
    ):
```

**Parameters**:
- `signature_field_name`: Which output field to stream (e.g., `"next_thought"`)
- `predict`: The Predict instance to listen to
- `predict_name`: Human-readable name for routing (e.g., `"react"`)

### Key Methods

```python
def receive(self, chunk: ModelResponseStream) -> list[StreamResponse]:
    """Process incoming chunk and return any completed tokens."""

def flush(self) -> list[StreamResponse]:
    """Flush buffered tokens."""

def finalize(self) -> list[StreamResponse]:
    """Finalize stream and flush remaining tokens."""
```

### Field Detection

StreamListener detects field boundaries based on adapter format:

**ChatAdapter** (default):
```
[[ ## next_thought ## ]]
The agent is thinking about...
[[ ## next_tool_name ## ]]
```

**JSONAdapter**:
```json
{
  "next_thought": "The agent is thinking...",
  "next_tool_name": "bash"
}
```

**XMLAdapter**:
```xml
<next_thought>The agent is thinking...</next_thought>
<next_tool_name>bash</next_tool_name>
```

---

## Practical Implementation

### Basic Setup

```python
import dspy
from dspy.streaming import StreamListener, StreamResponse, StatusMessage

# Configure LM
dspy.configure(lm=dspy.LM("anthropic/claude-sonnet-4-20250514"))

# Define tools
async def search(query: str) -> str:
    """Search for information."""
    return f"Results for: {query}"

# Create agent
agent = dspy.ReAct("question -> answer", tools=[search], max_iters=10)
```

### Streaming with Listeners

```python
# Create stream listeners for specific fields
stream_listeners = [
    # Listen to thoughts from the react predictor
    StreamListener(
        signature_field_name="next_thought",
        predict=agent.react,
        predict_name="react",
    ),
    # Listen to reasoning from the extract predictor (ChainOfThought)
    StreamListener(
        signature_field_name="reasoning",
        predict=agent.extract.predict,  # Note: .predict for CoT
        predict_name="extract",
    ),
    # Listen to final answer
    StreamListener(
        signature_field_name="answer",
        predict=agent.extract.predict,
        predict_name="extract",
    ),
]

# Wrap with streamify
stream_program = dspy.streamify(
    agent,
    is_async_program=True,  # Use aforward for async tools
    stream_listeners=stream_listeners,
)
```

### Consuming the Stream

```python
async def run_agent(question: str):
    final_answer = ""

    async for chunk in stream_program(question=question):
        if isinstance(chunk, StatusMessage):
            # Tool lifecycle events
            message = chunk.message
            if "Calling tool" in message:
                tool_name = message.split("Calling tool ")[1].split("...")[0]
                print(f"🔧 Calling: {tool_name}")
            elif "Tool calling finished" in message:
                print("✓ Tool completed")

        elif isinstance(chunk, StreamResponse):
            # Token streaming
            if chunk.predict_name == "react":
                # ReAct thought
                print(f"💭 {chunk.chunk}", end="", flush=True)
            elif chunk.signature_field_name == "reasoning":
                # Final reasoning
                print(f"🧠 {chunk.chunk}", end="", flush=True)
            elif chunk.signature_field_name == "answer":
                # Final answer
                final_answer += chunk.chunk
                print(f"📝 {chunk.chunk}", end="", flush=True)

        elif isinstance(chunk, dspy.Prediction):
            # Final prediction with full trajectory
            print(f"\n\nTrajectory: {chunk.trajectory}")
            return chunk

    return final_answer
```

---

## StreamResponse Structure

```python
@dataclass
class StreamResponse:
    chunk: str                    # The token(s)
    predict_name: str | None      # e.g., "react", "extract"
    signature_field_name: str     # e.g., "next_thought", "answer"
```

### Routing Logic

```python
if chunk.predict_name == "react" and chunk.signature_field_name == "next_thought":
    # This is a thought from the ReAct loop

elif chunk.predict_name == "extract" and chunk.signature_field_name == "reasoning":
    # This is reasoning from the final extraction (ChainOfThought)

elif chunk.signature_field_name == "answer":
    # This is the final answer
```

---

## StatusMessage Events

**Location**: `/dspy/streaming/messages.py`

### Default Messages

```python
# Tool events
"Calling tool {tool_name}..."
"Tool calling finished for {tool_name}"

# Module events
"Running module {module_name}..."
"Module {module_name} finished"

# LM events
"Calling LM..."
"LM call finished"
```

### Custom Status Provider

```python
class CustomStatusProvider(dspy.streaming.StatusMessageProvider):
    def tool_start_status_message(self, instance, inputs) -> str | None:
        return f"🔧 Executing {instance.name} with {inputs}"

    def tool_end_status_message(self, instance, outputs) -> str | None:
        return f"✅ {instance.name} completed"

stream_program = dspy.streamify(
    agent,
    status_message_provider=CustomStatusProvider(),
    ...
)
```

---

## ReAct + Streaming: Complete Example

```python
import asyncio
import dspy
from dspy.streaming import StreamListener, StreamResponse, StatusMessage

# Configure
dspy.configure(lm=dspy.LM("anthropic/claude-sonnet-4-20250514"))

# Tools
async def read_file(path: str) -> str:
    """Read contents of a file."""
    with open(path) as f:
        return f.read()

async def write_file(path: str, content: str) -> str:
    """Write content to a file."""
    with open(path, 'w') as f:
        f.write(content)
    return f"Wrote {len(content)} bytes to {path}"

async def bash(command: str) -> str:
    """Execute a shell command."""
    proc = await asyncio.create_subprocess_shell(
        command,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    stdout, stderr = await proc.communicate()
    return stdout.decode() + stderr.decode()

# Signature
class CodingAgent(dspy.Signature):
    """You are an expert coding assistant. Complete the task."""
    task: str = dspy.InputField(desc="The coding task")
    cwd: str = dspy.InputField(desc="Current working directory")
    result: str = dspy.OutputField(desc="Summary of what was done")

# Agent factory
def create_streaming_agent(max_iters: int = 20):
    tools = [read_file, write_file, bash]
    agent = dspy.ReAct(CodingAgent, tools=tools, max_iters=max_iters)

    listeners = [
        StreamListener("next_thought", agent.react, "react"),
        StreamListener("reasoning", agent.extract.predict, "extract"),
        StreamListener("result", agent.extract.predict, "extract"),
    ]

    return dspy.streamify(
        agent,
        is_async_program=True,
        stream_listeners=listeners,
    )

# Main
async def main():
    agent = create_streaming_agent()

    step = 0
    async for chunk in agent(task="List all Python files", cwd="."):
        if isinstance(chunk, StatusMessage):
            if "Calling tool" in chunk.message:
                print(f"\n[Tool] {chunk.message}")

        elif isinstance(chunk, StreamResponse):
            if chunk.predict_name == "react":
                if chunk.chunk and not step:
                    step += 1
                    print(f"\n--- Step {step} ---")
                print(chunk.chunk, end="", flush=True)
            elif chunk.signature_field_name == "result":
                print(chunk.chunk, end="", flush=True)

        elif isinstance(chunk, dspy.Prediction):
            print(f"\n\nDone! Steps: {len(chunk.trajectory) // 4}")

if __name__ == "__main__":
    asyncio.run(main())
```

---

## Key Insights

### 1. Accessing Internal Predictors

```python
agent = dspy.ReAct(signature, tools)

# The react loop predictor
agent.react  # dspy.Predict

# The extraction predictor (ChainOfThought wraps Predict)
agent.extract  # dspy.ChainOfThought
agent.extract.predict  # The inner Predict instance
```

### 2. `is_async_program=True` is Critical

Without this flag, `streamify` calls `forward()` which doesn't await async tools:

```python
# WRONG - tools won't be awaited
stream = dspy.streamify(agent)

# CORRECT - uses aforward() which awaits tools
stream = dspy.streamify(agent, is_async_program=True)
```

### 3. predict_name for Routing

Use `predict_name` to distinguish between sources:

```python
StreamListener(..., predict=agent.react, predict_name="react")
StreamListener(..., predict=agent.extract.predict, predict_name="extract")
```

Then in consumption:
```python
if chunk.predict_name == "react":
    # From the ReAct loop
elif chunk.predict_name == "extract":
    # From final extraction
```

### 4. Trajectory Structure

```python
trajectory = {
    "thought_0": "I should list Python files",
    "tool_name_0": "bash",
    "tool_args_0": {"command": "find . -name '*.py'"},
    "observation_0": "./main.py\n./utils.py\n",
    "thought_1": "Found 2 files, task complete",
    "tool_name_1": "finish",
    "tool_args_1": {},
    "observation_1": "Completed.",
}
```

---

## Next Steps

- [Tool Implementation](03-tools.md): Building tools for the agent
- [TUI Design](04-tui-design.md): Textual interface design
