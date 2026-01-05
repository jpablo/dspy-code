# TUI Design with Textual

This document covers the terminal user interface design for dspy-code using [Textual](https://textual.textualize.io/).

## Why Textual?

| Feature | Textual | Alternatives |
|---------|---------|--------------|
| **Python native** | Yes | Rich (no widgets), curses (low-level) |
| **Async support** | Built-in | Varies |
| **Widgets** | Rich library | Limited |
| **Styling** | CSS-based | Code-based |
| **Markdown** | Built-in | Manual |
| **Active development** | Yes | Varies |

## UI Layout

```
┌─────────────────────────────────────────────────────────────────┐
│  dspy-code v0.1.0                              model: claude    │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  ┌───────────────────────────────────────────────────────────┐  │
│  │                    Output Panel                           │  │
│  │                    (ScrollView)                           │  │
│  │                                                           │  │
│  │  ▼ Step 1: Thinking...                                    │  │
│  │    I need to read the file first to understand...         │  │
│  │                                                           │  │
│  │  🔧 Tool: read_file                                       │  │
│  │     path: "/Users/jpablo/project/main.py"                 │  │
│  │  ✓ Completed (245 bytes)                                  │  │
│  │                                                           │  │
│  │  ▼ Step 2: Analyzing...                                   │  │
│  │    The file contains a function that...                   │  │
│  │                                                           │  │
│  │  ─────────────────────────────────────────────────────── │  │
│  │  ## Response                                              │  │
│  │                                                           │  │
│  │  I've analyzed the file and found...                      │  │
│  │                                                           │  │
│  └───────────────────────────────────────────────────────────┘  │
│                                                                 │
├─────────────────────────────────────────────────────────────────┤
│  ┌───────────────────────────────────────────────────────────┐  │
│  │ > Fix the type error in main.py                        █  │  │
│  └───────────────────────────────────────────────────────────┘  │
│  [Enter] Send  [Ctrl+C] Cancel  [Ctrl+D] Exit                   │
└─────────────────────────────────────────────────────────────────┘
```

## Component Hierarchy

```
App (DspyCodeApp)
├── Header
│   └── Title + Model indicator
├── Container (main)
│   └── OutputPanel (VerticalScroll)
│       ├── ThoughtWidget (Collapsible)
│       │   └── Markdown content
│       ├── ToolCallWidget (Static)
│       │   └── Tool name + args + status
│       ├── ThoughtWidget
│       ├── ToolCallWidget
│       └── ResponseWidget (Markdown)
├── Container (input)
│   └── InputArea (TextArea)
└── Footer
    └── Key bindings
```

---

## Core Widgets

### 1. Main Application

```python
# src/dspy_code/tui/app.py
from textual.app import App, ComposeResult
from textual.containers import Container, VerticalScroll
from textual.widgets import Header, Footer, TextArea, Static, Markdown
from textual.binding import Binding

class DspyCodeApp(App):
    """Main TUI application for dspy-code."""

    TITLE = "dspy-code"
    CSS_PATH = "styles.tcss"

    BINDINGS = [
        Binding("ctrl+c", "cancel", "Cancel"),
        Binding("ctrl+d", "quit", "Exit"),
        Binding("ctrl+l", "clear", "Clear"),
    ]

    def __init__(self, model: str = "anthropic/claude-sonnet-4-20250514"):
        super().__init__()
        self.model = model
        self.agent = None
        self.current_task = None

    def compose(self) -> ComposeResult:
        yield Header()
        yield Container(
            VerticalScroll(id="output-panel"),
            id="main-container",
        )
        yield Container(
            TextArea(id="input-area", placeholder="Enter your task..."),
            id="input-container",
        )
        yield Footer()

    async def on_mount(self) -> None:
        """Initialize agent when app starts."""
        from dspy_code.agent import create_streaming_agent
        self.agent = create_streaming_agent(model=self.model)

        # Focus input
        self.query_one("#input-area").focus()

    async def on_text_area_submitted(self, event: TextArea.Submitted) -> None:
        """Handle user input submission."""
        task = event.value.strip()
        if not task:
            return

        # Clear input
        event.text_area.clear()

        # Add user message to output
        output = self.query_one("#output-panel")
        output.mount(UserMessage(task))

        # Run agent
        await self.run_agent(task)

    async def run_agent(self, task: str) -> None:
        """Run the agent and stream output."""
        import dspy
        from dspy.streaming import StreamResponse, StatusMessage

        output = self.query_one("#output-panel")
        step_widget = None
        step_num = 0

        async for chunk in self.agent(task=task, cwd=str(Path.cwd())):
            if isinstance(chunk, StatusMessage):
                if "Calling tool" in chunk.message:
                    # Extract tool name
                    tool_name = chunk.message.split("Calling tool ")[1].split("...")[0]
                    tool_widget = ToolCallWidget(tool_name, status="running")
                    output.mount(tool_widget)
                elif "Tool calling finished" in chunk.message:
                    # Update last tool widget status
                    tools = output.query(ToolCallWidget)
                    if tools:
                        tools[-1].set_status("completed")

            elif isinstance(chunk, StreamResponse):
                if chunk.predict_name == "react" and chunk.signature_field_name == "next_thought":
                    # Start new step if needed
                    if step_widget is None or step_widget.is_finalized:
                        step_num += 1
                        step_widget = ThoughtWidget(step_num)
                        output.mount(step_widget)
                    step_widget.append_text(chunk.chunk)

                elif chunk.signature_field_name in ("response", "result"):
                    # Final response
                    response_widget = output.query_one(ResponseWidget, None)
                    if response_widget is None:
                        response_widget = ResponseWidget()
                        output.mount(response_widget)
                    response_widget.append_text(chunk.chunk)

            elif isinstance(chunk, dspy.Prediction):
                # Finalize
                if step_widget:
                    step_widget.finalize()

        # Scroll to bottom
        output.scroll_end()

    def action_cancel(self) -> None:
        """Cancel current operation."""
        if self.current_task:
            self.current_task.cancel()

    def action_clear(self) -> None:
        """Clear output panel."""
        output = self.query_one("#output-panel")
        output.remove_children()
```

### 2. Thought Widget (Collapsible)

```python
# src/dspy_code/tui/widgets.py
from textual.widgets import Static, Collapsible, Markdown
from textual.reactive import reactive

class ThoughtWidget(Static):
    """Collapsible widget for agent thoughts."""

    text = reactive("")
    is_finalized = reactive(False)

    def __init__(self, step_num: int):
        super().__init__()
        self.step_num = step_num
        self._content = ""

    def compose(self) -> ComposeResult:
        with Collapsible(title=f"Step {self.step_num}: Thinking...", collapsed=False):
            yield Markdown(id=f"thought-content-{self.step_num}")

    def append_text(self, text: str) -> None:
        """Append text to the thought."""
        self._content += text
        markdown = self.query_one(f"#thought-content-{self.step_num}")
        markdown.update(self._content)

    def finalize(self) -> None:
        """Mark thought as complete and collapse."""
        self.is_finalized = True
        collapsible = self.query_one(Collapsible)
        # Update title to show completion
        first_line = self._content.split("\n")[0][:50]
        collapsible.title = f"Step {self.step_num}: {first_line}..."
        collapsible.collapsed = True
```

### 3. Tool Call Widget

```python
class ToolCallWidget(Static):
    """Widget displaying a tool call."""

    status = reactive("pending")

    STATUS_ICONS = {
        "pending": "⏳",
        "running": "🔧",
        "completed": "✓",
        "error": "✗",
    }

    def __init__(self, tool_name: str, args: dict = None, status: str = "pending"):
        super().__init__()
        self.tool_name = tool_name
        self.tool_args = args or {}
        self.status = status

    def render(self) -> str:
        icon = self.STATUS_ICONS.get(self.status, "?")
        args_str = ", ".join(f"{k}={repr(v)[:30]}" for k, v in self.tool_args.items())

        if self.status == "completed":
            return f"{icon} [green]{self.tool_name}[/green]({args_str})"
        elif self.status == "error":
            return f"{icon} [red]{self.tool_name}[/red]({args_str})"
        elif self.status == "running":
            return f"{icon} [yellow]{self.tool_name}[/yellow]({args_str})"
        else:
            return f"{icon} {self.tool_name}({args_str})"

    def set_status(self, status: str) -> None:
        self.status = status
        self.refresh()
```

### 4. Response Widget

```python
class ResponseWidget(Static):
    """Widget for final response with markdown rendering."""

    def __init__(self):
        super().__init__()
        self._content = ""

    def compose(self) -> ComposeResult:
        yield Static("─" * 60, classes="divider")
        yield Static("## Response", classes="response-header")
        yield Markdown(id="response-content")

    def append_text(self, text: str) -> None:
        """Append text to the response."""
        self._content += text
        markdown = self.query_one("#response-content")
        markdown.update(self._content)
```

### 5. User Message Widget

```python
class UserMessage(Static):
    """Widget for user messages."""

    def __init__(self, message: str):
        super().__init__()
        self.message = message

    def render(self) -> str:
        return f"[bold blue]>[/bold blue] {self.message}"
```

---

## Styling (TCSS)

```css
/* src/dspy_code/tui/styles.tcss */

/* Main layout */
#main-container {
    height: 1fr;
    border: solid $primary;
}

#output-panel {
    height: 100%;
    padding: 1 2;
}

#input-container {
    height: auto;
    max-height: 10;
    padding: 1;
}

#input-area {
    height: auto;
    min-height: 3;
    border: solid $accent;
}

/* Widgets */
ThoughtWidget {
    margin: 1 0;
}

ThoughtWidget Collapsible {
    border: solid $surface;
    padding: 0 1;
}

ThoughtWidget Markdown {
    padding: 1;
    color: $text-muted;
}

ToolCallWidget {
    margin: 0 0 0 2;
    padding: 0 1;
}

ResponseWidget {
    margin: 2 0;
}

ResponseWidget .divider {
    color: $surface;
}

ResponseWidget .response-header {
    color: $success;
    text-style: bold;
}

ResponseWidget Markdown {
    padding: 1;
}

UserMessage {
    margin: 1 0;
    padding: 0 1;
    background: $surface;
}

/* Status colors */
.status-running {
    color: $warning;
}

.status-completed {
    color: $success;
}

.status-error {
    color: $error;
}
```

---

## Permission Dialog

```python
from textual.screen import ModalScreen
from textual.widgets import Button, Label
from textual.containers import Vertical, Horizontal

class PermissionDialog(ModalScreen[bool]):
    """Modal dialog for tool permission requests."""

    def __init__(self, tool_name: str, args: dict):
        super().__init__()
        self.tool_name = tool_name
        self.tool_args = args

    def compose(self) -> ComposeResult:
        with Vertical(id="permission-dialog"):
            yield Label(f"Allow {self.tool_name}?", classes="dialog-title")
            yield Label(self._format_args(), classes="dialog-args")
            with Horizontal(classes="dialog-buttons"):
                yield Button("Allow", variant="success", id="allow")
                yield Button("Deny", variant="error", id="deny")
                yield Button("Allow All", variant="primary", id="allow-all")

    def _format_args(self) -> str:
        return "\n".join(f"  {k}: {repr(v)[:50]}" for k, v in self.tool_args.items())

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "allow":
            self.dismiss(True)
        elif event.button.id == "deny":
            self.dismiss(False)
        elif event.button.id == "allow-all":
            # Set auto-approve mode
            self.dismiss(True)
```

---

## Async Integration

### Running Agent in Background

```python
from textual.worker import Worker, WorkerState

class DspyCodeApp(App):
    ...

    async def run_agent(self, task: str) -> None:
        """Run agent as a worker."""
        self.current_worker = self.run_worker(
            self._agent_worker(task),
            name="agent",
            exclusive=True,
        )

    async def _agent_worker(self, task: str) -> None:
        """Worker function for running agent."""
        # ... streaming logic here ...
        pass

    def on_worker_state_changed(self, event: Worker.StateChanged) -> None:
        """Handle worker state changes."""
        if event.state == WorkerState.CANCELLED:
            self.notify("Agent cancelled")
        elif event.state == WorkerState.ERROR:
            self.notify(f"Agent error: {event.worker.error}", severity="error")

    def action_cancel(self) -> None:
        """Cancel current agent."""
        if hasattr(self, "current_worker"):
            self.current_worker.cancel()
```

### Message Passing

```python
from textual.message import Message

class AgentThought(Message):
    """Message for agent thought updates."""
    def __init__(self, step: int, text: str):
        super().__init__()
        self.step = step
        self.text = text

class AgentToolCall(Message):
    """Message for tool calls."""
    def __init__(self, tool: str, args: dict, status: str):
        super().__init__()
        self.tool = tool
        self.args = args
        self.status = status

class AgentResponse(Message):
    """Message for final response."""
    def __init__(self, text: str):
        super().__init__()
        self.text = text

# In worker:
async def _agent_worker(self, task: str) -> None:
    async for chunk in self.agent(task=task, cwd=...):
        if isinstance(chunk, StreamResponse):
            if chunk.predict_name == "react":
                self.post_message(AgentThought(step, chunk.chunk))
            elif chunk.signature_field_name == "response":
                self.post_message(AgentResponse(chunk.chunk))
        ...

# In app:
def on_agent_thought(self, message: AgentThought) -> None:
    ...

def on_agent_response(self, message: AgentResponse) -> None:
    ...
```

---

## Entry Point

```python
# src/dspy_code/__main__.py
import argparse
from pathlib import Path

def main():
    parser = argparse.ArgumentParser(description="AI coding agent")
    parser.add_argument(
        "--model",
        default="anthropic/claude-sonnet-4-20250514",
        help="Model to use (default: claude-sonnet-4-20250514)",
    )
    parser.add_argument(
        "--cwd",
        default=".",
        help="Working directory (default: current)",
    )
    parser.add_argument(
        "--auto-approve",
        action="store_true",
        help="Auto-approve all tool calls",
    )

    args = parser.parse_args()

    from dspy_code.tui.app import DspyCodeApp

    app = DspyCodeApp(
        model=args.model,
        cwd=Path(args.cwd).resolve(),
        auto_approve=args.auto_approve,
    )
    app.run()

if __name__ == "__main__":
    main()
```

---

## Key Textual Concepts

### 1. Reactive Attributes

```python
class MyWidget(Static):
    count = reactive(0)  # Automatically triggers refresh on change

    def watch_count(self, old: int, new: int) -> None:
        """Called when count changes."""
        self.refresh()
```

### 2. CSS Classes

```python
# Add/remove classes dynamically
widget.add_class("active")
widget.remove_class("active")
widget.toggle_class("active")

# Check class
if widget.has_class("active"):
    ...
```

### 3. Queries

```python
# Get single widget
input = self.query_one("#input-area", TextArea)

# Get all matching widgets
tools = self.query(ToolCallWidget)

# With type
tool = self.query_one(ToolCallWidget)
```

### 4. Notifications

```python
self.notify("Operation completed", severity="information")
self.notify("Error occurred", severity="error", timeout=10)
```

---

## Testing the TUI

```python
# tests/test_tui.py
import pytest
from textual.pilot import Pilot
from dspy_code.tui.app import DspyCodeApp

@pytest.mark.asyncio
async def test_app_starts():
    app = DspyCodeApp()
    async with app.run_test() as pilot:
        # Check initial state
        assert app.query_one("#input-area") is not None
        assert app.query_one("#output-panel") is not None

@pytest.mark.asyncio
async def test_input_submission():
    app = DspyCodeApp()
    async with app.run_test() as pilot:
        # Type in input
        await pilot.type("hello world")
        await pilot.press("enter")

        # Check output
        output = app.query_one("#output-panel")
        messages = output.query(UserMessage)
        assert len(messages) == 1
        assert "hello world" in messages[0].message
```

---

## Next Steps

- [Implementation Plan](05-implementation-plan.md): Step-by-step build guide
