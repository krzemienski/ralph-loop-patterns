"""Basic usage of Ralph Loop Patterns."""

from ralph_loop_patterns.core import (
    RalphLoop, HatOutput, Hat, QualityLevel,
    BUILDER_WRITER_REVIEWER, FULL_CYCLE,
    run_simulated_loop,
)

# Run a simulated loop
print("=== Simulated Builder-Writer-Reviewer Loop ===")
loop = run_simulated_loop(
    task="Implement user authentication with JWT tokens",
    pattern=BUILDER_WRITER_REVIEWER,
    max_iterations=3,
)
print(loop.get_summary())

# Manual loop control
print("\n=== Manual Loop ===")
manual = RalphLoop(
    pattern=BUILDER_WRITER_REVIEWER,
    max_iterations=5,
    convergence_threshold=0,
    task_description="Build REST API for blog posts",
)

manual.start_iteration()

# Builder hat
prompt = manual.get_hat_prompt(Hat.BUILDER)
print(f"Builder prompt: {prompt[:80]}...")
manual.submit_hat_output(HatOutput(
    hat=Hat.BUILDER,
    content="Implemented POST/GET/PUT/DELETE endpoints for /api/posts",
    artifacts=("src/api/posts.ts",),
    quality_score=QualityLevel.GOOD,
    duration_seconds=45.0,
))

# Writer hat
manual.submit_hat_output(HatOutput(
    hat=Hat.WRITER,
    content="Added API documentation with request/response examples",
    artifacts=("docs/api.md",),
    quality_score=QualityLevel.GOOD,
    duration_seconds=20.0,
))

# Reviewer hat
manual.submit_hat_output(HatOutput(
    hat=Hat.REVIEWER,
    content="Review complete — no critical issues",
    quality_score=QualityLevel.EXCELLENT,
    issues_found=(),
    duration_seconds=15.0,
))

print(f"Converged: {manual.is_converged}")
print(f"Iterations: {manual.iteration_count}")
print(manual.get_summary())
