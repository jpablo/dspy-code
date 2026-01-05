import os
from typing import Any, AsyncGenerator, Callable, Optional

import dspy
import litellm
from dspy.streaming import StreamListener

from .signatures import CodingAgentSignature
from ..tools import ALL_TOOLS


def _configure_lm(model: str, ssl_verify: Optional[bool | str]) -> None:
    if ssl_verify is False:
        os.environ["SSL_VERIFY"] = "false"
        os.environ.setdefault("DISABLE_AIOHTTP_TRANSPORT", "true")
        litellm.disable_aiohttp_transport = True
        litellm.ssl_verify = False
    elif isinstance(ssl_verify, str):
        os.environ["SSL_CERT_FILE"] = ssl_verify
        litellm.ssl_verify = ssl_verify

    dspy.configure(lm=dspy.LM(model))


def create_agent(
    model: str = "anthropic/claude-sonnet-4-20250514",
    max_iters: int = 30,
    tools: Optional[list[Callable[..., Any]]] = None,
    ssl_verify: Optional[bool | str] = None,
) -> dspy.ReAct:
    """Create a ReAct coding agent.

    Args:
        model: LiteLLM model identifier
        max_iters: Maximum reasoning steps
        tools: List of tool functions (default: ALL_TOOLS)
        ssl_verify: SSL verification setting (bool or path to CA bundle)

    Returns:
        Configured ReAct agent
    """
    _configure_lm(model, ssl_verify)

    return dspy.ReAct(
        CodingAgentSignature,
        tools=tools or ALL_TOOLS,
        max_iters=max_iters,
    )


def create_streaming_agent(
    model: str = "anthropic/claude-sonnet-4-20250514",
    max_iters: int = 30,
    tools: Optional[list[Callable[..., Any]]] = None,
    ssl_verify: Optional[bool | str] = None,
) -> Callable[..., AsyncGenerator]:
    """Create a streaming ReAct agent.

    Args:
        model: LiteLLM model identifier
        max_iters: Maximum reasoning steps
        tools: List of tool functions
        ssl_verify: SSL verification setting (bool or path to CA bundle)

    Returns:
        Async generator function that streams agent output
    """
    _configure_lm(model, ssl_verify)

    agent = dspy.ReAct(
        CodingAgentSignature,
        tools=tools or ALL_TOOLS,
        max_iters=max_iters,
    )

    stream_listeners = [
        StreamListener(
            signature_field_name="next_thought",
            predict=agent.react,
            predict_name="react",
        ),
        StreamListener(
            signature_field_name="reasoning",
            predict=agent.extract.predict,
            predict_name="extract",
        ),
        StreamListener(
            signature_field_name="result",
            predict=agent.extract.predict,
            predict_name="extract",
        ),
    ]

    return dspy.streamify(
        agent,
        is_async_program=True,
        stream_listeners=stream_listeners,
    )
