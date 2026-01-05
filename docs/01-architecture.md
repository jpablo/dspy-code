# Architecture Overview

This document compares OpenCode's architecture with our simplified DSPy-based implementation, explaining design decisions and trade-offs.

## OpenCode Architecture (Reference)

OpenCode is a production-grade coding agent with ~20,000+ lines of TypeScript. Its architecture consists of:

### Core Loop (`packages/opencode/src/session/prompt.ts:257-625`)

```
SessionPrompt.loop()
  ├── Get last user/assistant messages
  ├── Check exit conditions (step limit, completion)
  ├── Handle pending subtasks (agent delegation)
  ├── Handle context compaction (overflow)
  └── MAIN PROCESSING:
      ├── resolveTools() - gather available tools
      ├── SessionProcessor.process() - stream handler
      │   └── LLM.stream() - invoke model
      │       └── FOR EACH stream event:
      │           ├── reasoning-start/delta/end
      │           ├── tool-input-start/tool-call/tool-result
      │           ├── text-start/delta/end
      │           └── finish
      └── Return: "continue" | "compact" | "stop"
```

### Key Components

| Component | Location | Purpose |
|-----------|----------|---------|
| `SessionPrompt` | `session/prompt.ts` | Main loop orchestration |
| `SessionProcessor` | `session/processor.ts` | Stream event handler |
| `LLM` | `session/llm.ts` | Model invocation & config |
| `MessageV2` | `session/message-v2.ts` | Message/part definitions |
| `Agent` | `agent/agent.ts` | Agent registry & config |
| `ToolRegistry` | `tool/registry.ts` | Tool discovery |
| `Session` | `session/index.ts` | State persistence |

### Message Parts (State Machine)

OpenCode uses rich message parts with state transitions:

```typescript
ToolPart: {
  state: "pending" → "running" → "completed" | "error"
  tool: string
  input: Record<string, unknown>
  output?: string
  error?: string
}
```

### Advanced Features

1. **Streaming**: Real-time event processing via `fullStream` iterator
2. **Context Compaction**: Intelligent summarization when context overflows
3. **Sub-agents**: TaskTool delegates to specialized agents (explore, plan, etc.)
4. **Permissions**: Granular tool access control with user prompts
5. **MCP**: Model Context Protocol for external tool servers
6. **Doom-loop Detection**: Detects repeated identical tool calls

---

## dspy-code Architecture (Our Implementation)

We simplify to ~1000 lines of Python while preserving core functionality.

### Core Loop (DSPy ReAct)

```python
# DSPy ReAct handles the loop internally
agent = dspy.ReAct(signature, tools, max_iters=30)
stream_program = dspy.streamify(agent, stream_listeners=[...])

async for chunk in stream_program(task=task):
    match chunk:
        case StatusMessage():   # Tool call notifications
        case StreamResponse():  # Token streaming
        case Prediction():      # Final result
```

### Architectural Mapping

| OpenCode | dspy-code | Notes |
|----------|-----------|-------|
| `SessionPrompt.loop()` | `dspy.ReAct.forward()` | DSPy handles iteration |
| `SessionProcessor` | `streamify()` async generator | Built-in streaming |
| `MessageV2.ToolPart` | `trajectory` dict | `tool_name_N`, `tool_args_N`, `observation_N` |
| `ToolRegistry` | List of `dspy.Tool` | Simpler registration |
| `Agent` configs | Signature + system prompt | Less configuration |
| `LLM.stream()` | `dspy.LM` + LiteLLM | Provider abstraction included |

### Component Diagram

```
┌─────────────────────────────────────────────────────────────────┐
│                         dspy_code                                │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  ┌──────────────────────────────────────────────────────────┐   │
│  │                    tui/app.py                            │   │
│  │                  (Textual App)                           │   │
│  │                                                          │   │
│  │  ┌────────────┐  ┌────────────────────────────────────┐ │   │
│  │  │ InputPanel │  │          OutputPanel               │ │   │
│  │  │            │  │  ┌──────────────────────────────┐  │ │   │
│  │  │ TextArea   │  │  │ ThoughtWidget (collapsible)  │  │ │   │
│  │  │            │  │  ├──────────────────────────────┤  │ │   │
│  │  │ [Submit]   │  │  │ ToolCallWidget               │  │ │   │
│  │  │            │  │  ├──────────────────────────────┤  │ │   │
│  │  │            │  │  │ ResponseWidget (markdown)    │  │ │   │
│  │  └────────────┘  │  └──────────────────────────────┘  │ │   │
│  │                  └────────────────────────────────────┘ │   │
│  └──────────────────────────────────────────────────────────┘   │
│                              │                                   │
│                              ▼                                   │
│  ┌──────────────────────────────────────────────────────────┐   │
│  │                   agent/core.py                          │   │
│  │                                                          │   │
│  │  create_agent(tools, max_iters) -> AsyncGenerator        │   │
│  │                                                          │   │
│  │  ┌────────────────────────────────────────────────────┐  │   │
│  │  │  dspy.ReAct(CodingSignature, tools, max_iters)     │  │   │
│  │  │       │                                            │  │   │
│  │  │       ▼                                            │  │   │
│  │  │  dspy.streamify(                                   │  │   │
│  │  │      agent,                                        │  │   │
│  │  │      stream_listeners=[                            │  │   │
│  │  │          StreamListener("next_thought", react),    │  │   │
│  │  │          StreamListener("reasoning", extract),     │  │   │
│  │  │          StreamListener("response", extract),      │  │   │
│  │  │      ]                                             │  │   │
│  │  │  )                                                 │  │   │
│  │  └────────────────────────────────────────────────────┘  │   │
│  └──────────────────────────────────────────────────────────┘   │
│                              │                                   │
│                              ▼                                   │
│  ┌──────────────────────────────────────────────────────────┐   │
│  │                      tools/*.py                          │   │
│  │                                                          │   │
│  │  ┌────────┐ ┌────────┐ ┌────────┐ ┌────────┐ ┌────────┐ │   │
│  │  │  bash  │ │  read  │ │  edit  │ │  write │ │  glob  │ │   │
│  │  │        │ │        │ │        │ │        │ │        │ │   │
│  │  │ async  │ │ async  │ │ async  │ │ async  │ │ async  │ │   │
│  │  └────────┘ └────────┘ └────────┘ └────────┘ └────────┘ │   │
│  │                                                          │   │
│  │  ┌────────┐ ┌────────────────────────────────────────┐  │   │
│  │  │  grep  │ │  Permission wrapper (optional)         │  │   │
│  │  └────────┘ └────────────────────────────────────────┘  │   │
│  └──────────────────────────────────────────────────────────┘   │
│                              │                                   │
│                              ▼                                   │
│  ┌──────────────────────────────────────────────────────────┐   │
│  │                      dspy.LM                             │   │
│  │              (LiteLLM provider abstraction)              │   │
│  │                                                          │   │
│  │  Anthropic │ OpenAI │ Gemini │ Ollama │ ...             │   │
│  └──────────────────────────────────────────────────────────┘   │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

---

## Design Decisions

### 1. DSPy ReAct vs Custom Loop

**Decision**: Use DSPy's built-in ReAct module instead of custom loop.

**Rationale**:
- ReAct handles thought→action→observation pattern automatically
- Built-in trajectory management
- Automatic "finish" tool for termination
- Less code to maintain
- Enables prompt optimization via MIPRO/BootstrapFewShot

**Trade-off**: Less control over loop behavior, but sufficient for our needs.

### 2. Streaming via `streamify()`

**Decision**: Use `dspy.streamify()` with `StreamListener` for streaming.

**Rationale**:
- Native DSPy integration
- Can selectively stream specific fields (`next_thought`, `response`)
- `StatusMessage` provides tool call notifications
- Async generator pattern fits Textual's reactive model

**Trade-off**: Dependent on DSPy's streaming implementation.

### 3. Async Tools

**Decision**: All tools are async functions.

**Rationale**:
- Non-blocking I/O for file operations and subprocess calls
- Works with `is_async_program=True` in streamify
- Textual is async-native
- Better responsiveness during long-running operations

### 4. Simple State Model

**Decision**: Use DSPy's trajectory dict instead of rich message parts.

**Rationale**:
- Sufficient for tracking agent state
- Built into ReAct
- Can serialize to JSON for persistence
- Reduces complexity

**Trade-off**: Less structured than OpenCode's typed message parts.

### 5. Textual for TUI

**Decision**: Use Textual instead of a custom TUI framework.

**Rationale**:
- Modern Python TUI framework
- Rich widget library
- CSS-based styling
- Good async support
- Active development and community

**Trade-off**: Dependency on external library.

---

## Feature Comparison

| Feature | OpenCode | dspy-code | Notes |
|---------|----------|-----------|-------|
| Core loop | Custom streaming processor | DSPy ReAct | Simpler |
| Streaming | Custom event system | `streamify()` | Built-in |
| Tools | Registry + MCP + Plugins | List of functions | Simpler |
| State | MessageParts + Storage | Trajectory dict + JSON | Simpler |
| Providers | Custom + AI SDK | LiteLLM (40+ providers) | Equivalent |
| TUI | OpenTUI (SolidJS) | Textual (Python) | Different stack |
| Context | Intelligent compaction | Simple truncation | Less sophisticated |
| Agents | Multi-agent delegation | Single agent (extensible) | Simpler |
| Permissions | Granular ruleset | Simple wrappers | Less sophisticated |
| Optimization | None | MIPRO/BootstrapFewShot | DSPy advantage |

---

## Extension Points

### Adding New Tools

```python
# tools/my_tool.py
async def my_tool(arg1: str, arg2: int) -> str:
    """Description of what the tool does."""
    result = await some_async_operation(arg1, arg2)
    return result

# agent/core.py
from tools.my_tool import my_tool
tools = [..., my_tool]
```

### Custom Signatures

```python
# agent/signatures.py
class DebugSignature(dspy.Signature):
    """You are a debugging expert. Find and fix the bug."""

    error_message: str = dspy.InputField(desc="The error message")
    file_path: str = dspy.InputField(desc="Path to the file with the bug")
    fix: str = dspy.OutputField(desc="The fix to apply")
```

### Prompt Optimization

```python
# DSPy enables automatic prompt optimization
from dspy.teleprompt import MIPRO

optimizer = MIPRO(metric=my_metric)
optimized_agent = optimizer.compile(agent, trainset=examples)
```

---

## Next Steps

See [Implementation Plan](05-implementation-plan.md) for the step-by-step build guide.
