# dspy-code

A simplified, educational implementation of an AI-powered coding agent built with [DSPy](https://github.com/stanfordnlp/dspy) and [Textual](https://github.com/Textualize/textual).

Inspired by [OpenCode](https://github.com/anthropics/claude-code), this project demonstrates how to build a terminal-based coding assistant using DSPy's ReAct module with full streaming support.

## Goals

- **Educational**: Understand how agentic coding assistants work
- **Simple**: Minimal codebase (~1000 lines vs OpenCode's ~20,000+)
- **Pythonic**: Pure Python implementation using modern async patterns
- **Extensible**: Easy to add new tools and modify behavior

## Features

| Feature | Status |
|---------|--------|
| ReAct agent loop | Planned |
| Streaming output | Planned |
| Core tools (bash, read, edit, write, glob, grep) | Planned |
| Textual TUI | Planned |
| Multi-provider support (via DSPy/LiteLLM) | Planned |
| Session persistence | Planned |
| Permission system | Planned |

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                        Textual TUI                          │
│  ┌─────────────────┐  ┌─────────────────────────────────┐  │
│  │   Input Panel   │  │         Output Panel            │  │
│  │                 │  │  - Streaming thoughts           │  │
│  │  > user input   │  │  - Tool calls                   │  │
│  │                 │  │  - Final response               │  │
│  └─────────────────┘  └─────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                     Agent Layer                              │
│  ┌─────────────────────────────────────────────────────┐   │
│  │              dspy.ReAct + streamify()               │   │
│  │                                                      │   │
│  │  thought → tool_call → observation → thought → ...  │   │
│  └─────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                      Tool Layer                              │
│  ┌────────┐ ┌────────┐ ┌────────┐ ┌────────┐ ┌────────┐   │
│  │  bash  │ │  read  │ │  edit  │ │  write │ │  glob  │   │
│  └────────┘ └────────┘ └────────┘ └────────┘ └────────┘   │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                    LLM Providers                             │
│         (Anthropic, OpenAI, etc. via LiteLLM)               │
└─────────────────────────────────────────────────────────────┘
```

## Documentation

- [Architecture Overview](docs/01-architecture.md) - Design decisions and comparisons
- [DSPy ReAct Streaming](docs/02-dspy-react-streaming.md) - How streaming works
- [Tool Implementation](docs/03-tools.md) - Building tools for the agent
- [TUI Design](docs/04-tui-design.md) - Textual interface design
- [Implementation Plan](docs/05-implementation-plan.md) - Step-by-step build guide

## Quick Start

```bash
# Clone the repository
git clone https://github.com/your-username/dspy-code.git
cd dspy-code

# Install dependencies
pip install -e .

# Set your API key
export ANTHROPIC_API_KEY="your-key"

# Run the agent
python -m dspy_code
```

## Project Structure

```
dspy-code/
├── README.md
├── pyproject.toml
├── docs/
│   ├── 01-architecture.md
│   ├── 02-dspy-react-streaming.md
│   ├── 03-tools.md
│   ├── 04-tui-design.md
│   └── 05-implementation-plan.md
└── src/
    └── dspy_code/
        ├── __init__.py
        ├── __main__.py          # Entry point
        ├── agent/
        │   ├── __init__.py
        │   ├── core.py          # ReAct agent setup
        │   └── signatures.py    # DSPy signatures
        ├── tools/
        │   ├── __init__.py
        │   ├── bash.py
        │   ├── read.py
        │   ├── edit.py
        │   ├── write.py
        │   ├── glob.py
        │   └── grep.py
        ├── tui/
        │   ├── __init__.py
        │   ├── app.py           # Textual App
        │   ├── widgets.py       # Custom widgets
        │   └── styles.tcss      # Textual CSS
        └── utils/
            ├── __init__.py
            └── permissions.py   # Permission system
```

## License

MIT
