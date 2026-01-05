# dspy-code

A simplified, educational AI coding agent built with DSPy + Textual, inspired by OpenCode.

## Status

- ReAct agent loop + streaming: ✅
- Core tools (bash, read, edit, write, glob, grep): ✅
- CLI test harness: ✅
- Textual TUI: 🚧 (planned)

## Quick start (uv)

```bash
uv venv --python 3.12
uv pip install -e .

# set your API key
export ANTHROPIC_API_KEY="your-key"

# run CLI
python -m dspy_code.agent.cli
```

If you use a MITM proxy (e.g., Proxyman), you can disable SSL verification for LiteLLM:

```bash
HTTP_PROXY=http://127.0.0.1:9090 HTTPS_PROXY=http://127.0.0.1:9090 \
python -m dspy_code.agent.cli --ssl-verify false
```

## Docs

- Architecture: `docs/01-architecture.md`
- DSPy ReAct streaming: `docs/02-dspy-react-streaming.md`
- Tools: `docs/03-tools.md`
- TUI design: `docs/04-tui-design.md`
- Implementation plan: `docs/05-implementation-plan.md`

## License

MIT
