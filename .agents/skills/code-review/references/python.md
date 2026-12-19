# Python Code Review Reference

Use this checklist when reviewing `*.py`, `pyproject.toml`, `tox.ini`, or
`uv.lock` changes. Check the repository's `AGENTS.md`, `AGENTS.STYLE.md`, and
`pyproject.toml` first; repository-specific rules take precedence over defaults.

## 1. Correctness and Safety

- Check edge cases: `None` handling, empty collections, off-by-one boundaries,
  division by zero, and timezone-naive vs. timezone-aware `datetime` usage.
- Verify error handling follows EAFP where idiomatic, catches specific
  exceptions rather than broad `Exception` (unless at an explicit boundary with
  logging/re-raise), and preserves exception chaining (`raise ... from err`).
- Check resource management: files, sockets, locks, HTTP clients, and temp
  resources use `with` context managers and handle cleanup on error paths.
- Check concurrency/async safety: shared mutable state, blocking I/O inside
  `async` functions, and race conditions (check-then-act vs. atomic operations).
- Flag mutable default arguments (`def f(x=[])`) and late-binding closure bugs
  inside loops.

## 2. Architecture, Types, and Idioms

- Verify changes match the target Python version in `pyproject.toml` (e.g.,
  Python 3.12+ union syntax `X | Y`, built-in generics `list[str]`, `dict[K, V]`,
  `Self`, `StrEnum`, `type` aliases).
- Check public functions, methods, and classes for complete, accurate type
  annotations without unnecessary `Any` escapes.
- Flag duplicated logic across branches or modules, overly deep nesting (prefer
  early returns), and god functions mixing orchestration with low-level I/O.
- Check logging calls: prefer lazy/deferred `%s` formatting over eager f-strings
  in `logger.*(...)` calls, and never log secrets, tokens, or credentials.

## 3. Security

- Check for command injection (`subprocess.run(..., shell=True)` with untrusted
  input), path traversal (`Path.resolve()` checks on user-supplied paths),
  unsafe deserialization (`yaml.load` without `SafeLoader`, `pickle`), and SQL
  string interpolation.
- Verify secrets or PII are redacted in logs, exceptions, and serialized outputs.
- Check HTTP clients for timeouts, TLS verification (`verify=True`), and safe
  retry bounds.

## 4. Performance and I/O

- Flag N+1 query/API patterns inside loops, repeated expensive parsing or regex
  compilation inside hot paths, and unbounded `.read()` / `.readlines()` on
  potentially large streams or files.
- Check data structures: `set`/`dict` membership lookups instead of repeated linear
  scans on lists where appropriate.

## 5. Testing and Tooling

- Verify new behavior, branches, and failure modes have unit tests (`pytest` /
  `pytest-mock`), not only happy-path coverage.
- Flag brittle mocks that assert internal call counts instead of observable
  state/outputs, or mocks that mask real contract mismatches.
- Check `pyproject.toml` / lockfile changes: ensure dependency versions and
  optional groups remain consistent and pinned appropriately.
