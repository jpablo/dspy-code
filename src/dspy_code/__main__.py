import argparse
import asyncio

from dspy_code.utils.cli import parse_ssl_verify


def main() -> None:
    parser = argparse.ArgumentParser(description="AI coding agent")
    parser.add_argument("--model", default="anthropic/claude-sonnet-4-20250514")
    parser.add_argument("--cli", action="store_true", help="Use CLI instead of TUI")
    parser.add_argument(
        "--ssl-verify",
        default=None,
        help="Set SSL verification (true/false or path to CA bundle)",
    )
    args = parser.parse_args()

    if args.cli:
        from dspy_code.agent.cli import run_cli

        ssl_verify = parse_ssl_verify(args.ssl_verify)
        asyncio.run(run_cli(model=args.model, ssl_verify=ssl_verify))
        return

    try:
        from dspy_code.tui.app import DspyCodeApp

        DspyCodeApp(model=args.model).run()
    except Exception as exc:  # pragma: no cover - user-facing fallback
        print("TUI not available yet. Run with --cli.")
        print(f"Details: {exc}")


if __name__ == "__main__":
    main()
