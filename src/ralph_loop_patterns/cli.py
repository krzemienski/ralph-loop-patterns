"""CLI for Ralph Loop Patterns."""

from __future__ import annotations

import argparse
import json

from .core import (
    run_simulated_loop, BUILDER_WRITER_REVIEWER, PLAN_BUILD_REVIEW,
    BUILD_REVIEW_REFACTOR, FULL_CYCLE, Hat,
)

PATTERNS = {
    "builder-writer-reviewer": BUILDER_WRITER_REVIEWER,
    "plan-build-review": PLAN_BUILD_REVIEW,
    "build-review-refactor": BUILD_REVIEW_REFACTOR,
    "full-cycle": FULL_CYCLE,
}


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="ralph-loop",
        description="Single-responsibility hat rotation patterns for agent orchestration",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    # simulate
    sp = subparsers.add_parser("simulate", help="Run a simulated hat rotation loop")
    sp.add_argument("task", help="Task description")
    sp.add_argument("--pattern", choices=list(PATTERNS.keys()), default="builder-writer-reviewer")
    sp.add_argument("--max-iterations", type=int, default=3)
    sp.add_argument("--format", choices=["text", "json"], default="text")

    # patterns
    subparsers.add_parser("patterns", help="List available hat rotation patterns")

    args = parser.parse_args()

    if args.command == "patterns":
        for name, hats in PATTERNS.items():
            sequence = " -> ".join(h.value for h in hats)
            print(f"  {name}: {sequence}")

    elif args.command == "simulate":
        pattern = PATTERNS[args.pattern]
        loop = run_simulated_loop(args.task, pattern=pattern, max_iterations=args.max_iterations)

        if args.format == "json":
            print(json.dumps(loop.get_progress(), indent=2))
        else:
            print(loop.get_summary())


if __name__ == "__main__":
    main()
