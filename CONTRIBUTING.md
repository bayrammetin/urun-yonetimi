# Contributing

1. `uv sync` to create the environment.
2. Make a change; keep the simulation core (`sim/`, `forecast/`, `domain/`) free of UI and I/O.
3. Add a test. The simulation is deterministic: use seeds, never wall-clock randomness.
4. `uv run ruff check .` and `uv run pytest` must both pass (CI runs the same two commands).

Code, identifiers and commit messages are in English (conventional commits: `feat:`, `fix:`, ...).
