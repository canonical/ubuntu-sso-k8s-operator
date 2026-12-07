# Python Code Review Reference

Use this lens when reviewing `*.py`, `pyproject.toml`, `tox.ini`, or `uv.lock`
changes. Check the repository's `AGENTS.md`, `AGENTS.STYLE.md`, and
`pyproject.toml` first so project-specific rules lead.

## Correctness and Safety

- Check edge cases: `None` handling, empty collections, off-by-one boundaries,
  division by zero, and naive vs. timezone-aware `datetime` objects.
- Prefer EAFP where idiomatic, catch specific exceptions instead of broad
  `Exception` (unless at an explicit boundary with logging or re-raising), and
  preserve exception context (`raise ... from err`).
- Verify files, sockets, locks, HTTP clients, and temp resources use `with`
  context managers and clean up safely on failure paths.
- Check concurrency and async boundaries: shared mutable state, blocking I/O
  inside `async` coroutines, and check-then-act races.
- Watch for mutable default arguments (`def f(x=[])`) and late-binding closure
  bugs inside loops.

## Architecture, Types, and Idioms

- Confirm syntax and typing match the target version in `pyproject.toml` (for
  Python 3.12+: `X | Y` unions, `list[str]`, `dict[K, V]`, `Self`, `StrEnum`,
  `type` aliases).
- Check public functions, methods, and classes for accurate type hints without
  unnecessary `Any` escapes.
- Spot duplicated logic, deep nesting that could use early returns, or modules
  mixing high-level orchestration with low-level I/O.
- Check logging: prefer deferred `%s` formatting over eager f-strings in
  `logger.*(...)` calls, and ensure tokens or secrets are never logged.

## Security

- Check for command injection (`subprocess.run(..., shell=True)` on untrusted
  inputs), path traversal (`Path.resolve()` checks), unsafe deserialization
  (`yaml.load` without `SafeLoader`, `pickle`), and SQL interpolation.
- Verify HTTP requests specify timeouts, keep TLS verification enabled, and
  bound retries safely.

## Performance and Testing

- Flag N+1 loops, repeated regex compilation or parsing inside hot loops, and
  unbounded `.read()` / `.readlines()` on potentially large inputs.
- Verify new branches and error paths have `pytest` / `pytest-mock` tests that
  assert observable behavior rather than brittle internal call counts.
- Check dependency changes in `pyproject.toml` and lockfiles for consistency.
