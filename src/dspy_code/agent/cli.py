"""Simple CLI for testing the agent."""

import argparse
import asyncio
from pathlib import Path
from typing import Optional

import dspy
from dspy.streaming import StatusMessage, StreamResponse

from .core import create_streaming_agent
from ..utils.cli import parse_ssl_verify


async def run_cli(model: str, ssl_verify: Optional[bool | str]) -> None:
    print("dspy-code agent (Ctrl+C to exit)")
    print("-" * 40)

    agent = create_streaming_agent(model=model, ssl_verify=ssl_verify)

    while True:
        try:
            task = input("\n> ").strip()
            if not task:
                continue

            step = 0
            in_thought = False
            print()

            async for chunk in agent(task=task, cwd=str(Path.cwd())):
                if isinstance(chunk, StatusMessage):
                    message = chunk.message
                    if "Calling tool" in message:
                        in_thought = False
                        print(f"\n[tool] {message}")
                    elif "finished" in message:
                        print("[tool] done")

                elif isinstance(chunk, StreamResponse):
                    if chunk.predict_name == "react" and chunk.signature_field_name == "next_thought":
                        if not in_thought:
                            step += 1
                            in_thought = True
                            print(f"\n[thought {step}] ", end="", flush=True)
                        print(chunk.chunk, end="", flush=True)
                    elif chunk.signature_field_name == "result":
                        print(chunk.chunk, end="", flush=True)

                elif isinstance(chunk, dspy.Prediction):
                    print(f"\n\n[done] {step} step(s)")

        except KeyboardInterrupt:
            print("\nBye!")
            break


def main(argv: Optional[list[str]] = None) -> None:
    parser = argparse.ArgumentParser(description="dspy-code CLI")
    parser.add_argument("--model", default="anthropic/claude-sonnet-4-20250514")
    parser.add_argument(
        "--ssl-verify",
        default=None,
        help="Set SSL verification (true/false or path to CA bundle)",
    )
    args = parser.parse_args(argv)

    ssl_verify = parse_ssl_verify(args.ssl_verify)
    asyncio.run(run_cli(model=args.model, ssl_verify=ssl_verify))


if __name__ == "__main__":
    main()
