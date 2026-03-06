"""Ralph Loop Patterns — Single-responsibility hat rotation for agent orchestration.

Implements the Builder-Writer-Reviewer rotation pattern where each agent wears
exactly one hat per iteration. Supports configurable hat sequences, quality
gates between rotations, and iteration management with convergence detection.
"""

from __future__ import annotations

import json
import hashlib
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any, Callable, Optional


class Hat(Enum):
    BUILDER = "builder"
    WRITER = "writer"
    REVIEWER = "reviewer"
    REFACTORER = "refactorer"
    VERIFIER = "verifier"
    PLANNER = "planner"
    DEBUGGER = "debugger"


class IterationState(Enum):
    PENDING = "pending"
    ACTIVE = "active"
    COMPLETE = "complete"
    FAILED = "failed"
    CONVERGED = "converged"


class QualityLevel(Enum):
    UNACCEPTABLE = 0
    POOR = 1
    ACCEPTABLE = 2
    GOOD = 3
    EXCELLENT = 4


@dataclass(frozen=True)
class HatConfig:
    hat: Hat
    prompt_template: str
    max_retries: int = 2
    quality_threshold: QualityLevel = QualityLevel.ACCEPTABLE
    timeout_seconds: int = 300
    context_keys: tuple[str, ...] = ()


@dataclass(frozen=True)
class HatOutput:
    hat: Hat
    content: str
    artifacts: tuple[str, ...] = ()
    quality_score: QualityLevel = QualityLevel.ACCEPTABLE
    issues_found: tuple[str, ...] = ()
    suggestions: tuple[str, ...] = ()
    duration_seconds: float = 0.0
    timestamp: str = ""

    def to_dict(self) -> dict:
        return {
            "hat": self.hat.value,
            "quality_score": self.quality_score.name,
            "artifacts": list(self.artifacts),
            "issues_found": list(self.issues_found),
            "suggestions": list(self.suggestions),
            "duration_seconds": round(self.duration_seconds, 2),
            "timestamp": self.timestamp,
            "content_length": len(self.content),
        }


@dataclass(frozen=True)
class Iteration:
    number: int
    state: IterationState
    hat_outputs: tuple[HatOutput, ...] = ()
    started_at: str = ""
    finished_at: str = ""

    @property
    def current_hat_index(self) -> int:
        return len(self.hat_outputs)

    @property
    def total_issues(self) -> int:
        return sum(len(o.issues_found) for o in self.hat_outputs)

    @property
    def has_review(self) -> bool:
        return any(o.hat == Hat.REVIEWER for o in self.hat_outputs)

    def to_dict(self) -> dict:
        return {
            "number": self.number,
            "state": self.state.value,
            "hat_outputs": [o.to_dict() for o in self.hat_outputs],
            "total_issues": self.total_issues,
            "started_at": self.started_at,
            "finished_at": self.finished_at,
        }


# ── Pattern definitions ────────────────────────────────────────────

BUILDER_WRITER_REVIEWER: tuple[Hat, ...] = (Hat.BUILDER, Hat.WRITER, Hat.REVIEWER)
PLAN_BUILD_REVIEW: tuple[Hat, ...] = (Hat.PLANNER, Hat.BUILDER, Hat.REVIEWER)
BUILD_REVIEW_REFACTOR: tuple[Hat, ...] = (Hat.BUILDER, Hat.REVIEWER, Hat.REFACTORER)
FULL_CYCLE: tuple[Hat, ...] = (Hat.PLANNER, Hat.BUILDER, Hat.WRITER, Hat.REVIEWER, Hat.VERIFIER)

DEFAULT_PROMPTS: dict[Hat, str] = {
    Hat.PLANNER: "You are the PLANNER. Analyze the task and create a detailed implementation plan. Focus on: decomposition, dependencies, risks, and acceptance criteria. Output a structured plan.",
    Hat.BUILDER: "You are the BUILDER. Implement the feature according to the plan. Focus on: working code, clean architecture, error handling. Do NOT write documentation or review your own work.",
    Hat.WRITER: "You are the WRITER. Write documentation for the implementation. Focus on: README updates, inline comments for complex logic, usage examples. Do NOT modify implementation code.",
    Hat.REVIEWER: "You are the REVIEWER. Critically review the implementation and documentation. Focus on: bugs, edge cases, missing error handling, code clarity, naming. List every issue found with severity.",
    Hat.REFACTORER: "You are the REFACTORER. Improve code quality based on review feedback. Focus on: simplification, better naming, reduced complexity, DRY violations. Do NOT add new features.",
    Hat.VERIFIER: "You are the VERIFIER. Verify that the implementation meets all acceptance criteria. Focus on: functional correctness, evidence collection, gap identification. Report pass/fail with evidence.",
    Hat.DEBUGGER: "You are the DEBUGGER. Investigate and fix issues found during review or verification. Focus on: root cause analysis, minimal fix, regression prevention.",
}


def build_default_hat_configs(pattern: tuple[Hat, ...] = BUILDER_WRITER_REVIEWER) -> tuple[HatConfig, ...]:
    """Build default HatConfig for each hat in a pattern."""
    return tuple(
        HatConfig(
            hat=hat,
            prompt_template=DEFAULT_PROMPTS.get(hat, f"You are the {hat.value.upper()}."),
            context_keys=("task_description", "previous_output", "review_feedback"),
        )
        for hat in pattern
    )


class RalphLoop:
    """Manages the hat rotation loop with quality gates and convergence detection."""

    def __init__(
        self,
        pattern: tuple[Hat, ...] = BUILDER_WRITER_REVIEWER,
        hat_configs: Optional[tuple[HatConfig, ...]] = None,
        max_iterations: int = 5,
        convergence_threshold: int = 0,
        task_description: str = "",
    ):
        self._pattern = pattern
        self._hat_configs = hat_configs or build_default_hat_configs(pattern)
        self._max_iterations = max_iterations
        self._convergence_threshold = convergence_threshold
        self._task_description = task_description
        self._iterations: list[Iteration] = []
        self._context: dict[str, Any] = {"task_description": task_description}
        self._started_at = datetime.now(timezone.utc).isoformat()

    @property
    def current_iteration(self) -> Optional[Iteration]:
        return self._iterations[-1] if self._iterations else None

    @property
    def iteration_count(self) -> int:
        return len(self._iterations)

    @property
    def is_converged(self) -> bool:
        if len(self._iterations) < 2:
            return False
        last = self._iterations[-1]
        return last.total_issues <= self._convergence_threshold

    @property
    def is_complete(self) -> bool:
        return self.is_converged or self.iteration_count >= self._max_iterations

    def start_iteration(self) -> Iteration:
        """Start a new iteration of the hat rotation."""
        if self.is_complete:
            raise RuntimeError("Loop is complete (converged or max iterations reached)")

        iteration = Iteration(
            number=self.iteration_count + 1,
            state=IterationState.ACTIVE,
            started_at=datetime.now(timezone.utc).isoformat(),
        )
        self._iterations.append(iteration)
        return iteration

    def get_current_hat(self) -> Optional[Hat]:
        """Get the hat that should be worn next in the current iteration."""
        if not self._iterations:
            return None
        current = self._iterations[-1]
        if current.current_hat_index >= len(self._pattern):
            return None
        return self._pattern[current.current_hat_index]

    def get_hat_prompt(self, hat: Hat) -> str:
        """Build the full prompt for a hat including context."""
        config = next((c for c in self._hat_configs if c.hat == hat), None)
        if not config:
            return DEFAULT_PROMPTS.get(hat, "")

        parts = [config.prompt_template]
        parts.append(f"\n\nTask: {self._task_description}")

        if self._iterations and self._iterations[-1].hat_outputs:
            last_output = self._iterations[-1].hat_outputs[-1]
            parts.append(f"\n\nPrevious ({last_output.hat.value}) output summary: {len(last_output.content)} chars, {len(last_output.issues_found)} issues")

        prev_iteration = self._iterations[-2] if len(self._iterations) >= 2 else None
        if prev_iteration and prev_iteration.has_review:
            review = next((o for o in prev_iteration.hat_outputs if o.hat == Hat.REVIEWER), None)
            if review and review.issues_found:
                parts.append(f"\n\nPrevious review issues to address:\n" + "\n".join(f"- {i}" for i in review.issues_found))

        return "\n".join(parts)

    def submit_hat_output(self, output: HatOutput) -> Iteration:
        """Submit output from the current hat and advance the rotation."""
        if not self._iterations:
            raise RuntimeError("No active iteration — call start_iteration first")

        current = self._iterations[-1]
        if current.state != IterationState.ACTIVE:
            raise RuntimeError(f"Current iteration is {current.state.value}, not active")

        updated = Iteration(
            number=current.number,
            state=current.state,
            hat_outputs=current.hat_outputs + (output,),
            started_at=current.started_at,
            finished_at=current.finished_at,
        )

        if updated.current_hat_index >= len(self._pattern):
            state = IterationState.COMPLETE
            if updated.total_issues <= self._convergence_threshold:
                state = IterationState.CONVERGED
            updated = Iteration(
                number=updated.number,
                state=state,
                hat_outputs=updated.hat_outputs,
                started_at=updated.started_at,
                finished_at=datetime.now(timezone.utc).isoformat(),
            )

        self._iterations[-1] = updated
        return updated

    def get_progress(self) -> dict[str, Any]:
        """Return current loop progress."""
        return {
            "task": self._task_description,
            "pattern": [h.value for h in self._pattern],
            "iteration": self.iteration_count,
            "max_iterations": self._max_iterations,
            "is_converged": self.is_converged,
            "is_complete": self.is_complete,
            "current_hat": self.get_current_hat().value if self.get_current_hat() else None,
            "iterations": [i.to_dict() for i in self._iterations],
        }

    def get_summary(self) -> str:
        """Generate a human-readable summary of the loop execution."""
        lines = []
        lines.append(f"Ralph Loop — {' -> '.join(h.value for h in self._pattern)}")
        lines.append(f"Task: {self._task_description}")
        lines.append(f"Iterations: {self.iteration_count}/{self._max_iterations}")
        lines.append(f"Status: {'CONVERGED' if self.is_converged else 'COMPLETE' if self.is_complete else 'IN PROGRESS'}")
        lines.append("")

        for iteration in self._iterations:
            issues = iteration.total_issues
            lines.append(f"  Iteration {iteration.number} [{iteration.state.value}] — {issues} issue(s)")
            for output in iteration.hat_outputs:
                quality = output.quality_score.name
                n_issues = len(output.issues_found)
                lines.append(f"    [{output.hat.value}] quality={quality} issues={n_issues} ({output.duration_seconds:.1f}s)")
                for issue in output.issues_found[:3]:
                    lines.append(f"      - {issue}")
                if len(output.issues_found) > 3:
                    lines.append(f"      ... and {len(output.issues_found) - 3} more")

        return "\n".join(lines)


def run_simulated_loop(
    task: str,
    pattern: tuple[Hat, ...] = BUILDER_WRITER_REVIEWER,
    max_iterations: int = 3,
) -> RalphLoop:
    """Run a simulated loop for demonstration purposes."""
    import random
    loop = RalphLoop(pattern=pattern, max_iterations=max_iterations, task_description=task)

    for _ in range(max_iterations):
        if loop.is_complete:
            break
        loop.start_iteration()

        for hat in pattern:
            issue_count = max(0, random.randint(0, 5) - loop.iteration_count)
            issues = tuple(f"Issue {i+1} from {hat.value}" for i in range(issue_count))
            quality = QualityLevel(min(4, 2 + loop.iteration_count))
            output = HatOutput(
                hat=hat,
                content=f"Simulated {hat.value} output for iteration {loop.iteration_count}",
                quality_score=quality,
                issues_found=issues,
                duration_seconds=random.uniform(10, 120),
                timestamp=datetime.now(timezone.utc).isoformat(),
            )
            loop.submit_hat_output(output)

    return loop
