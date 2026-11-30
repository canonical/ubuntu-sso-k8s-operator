# Go Code Review Reference

Use this checklist when reviewing `*.go`, `go.mod`, or `go.sum` changes. Check
`AGENTS.md` and `go.mod` (target Go version and dependencies) first.

## 1. Error Handling and Context

- Check that every returned `error` is either handled or explicitly documented if
  intentionally ignored; never discard errors silently with `_ = ...` on I/O,
  close-on-write, or state-mutating calls.
- Verify error wrapping uses `fmt.Errorf("...: %w", err)` with clear context and
  avoids redundant prefixes (`"failed to ...: failed to ..."`).
- Check error inspection uses `errors.Is` and `errors.As` rather than `==` or
  type assertions on wrapped errors.
- Verify `context.Context` is the first parameter on I/O or blocking functions,
  propagates cancellation/deadlines downstream, and is not stored in structs.

## 2. Concurrency, Lifetime, and Resource Safety

- Check goroutine lifetimes: every spawned goroutine must have a clear exit path
  (context cancellation, closed channel, `errgroup`, or `sync.WaitGroup`) to
  prevent goroutine leaks.
- Flag data races: shared map/slice writes, loop-variable assumptions on older
  Go versions, unguarded struct fields accessed across goroutines, or copying
  `sync.Mutex` / `sync.WaitGroup` by value.
- Check channel ownership: closing from a receiver or closing multiple times
  panics; verify buffered vs. unbuffered deadlocks.
- Verify `defer` cleanup (`resp.Body.Close()`, `rows.Close()`, `cancel()`,
  `mu.Unlock()`) is placed right after error checks and not inside unbounded
  loops (which hold resources until function return).

## 3. API Design, Performance, and Idioms

- Check interface placement: accept interfaces, return concrete types; avoid
  overly wide interfaces that hinder mocking or evolution.
- Check nil-slice vs. empty-slice handling (especially in JSON serialization) and
  `nil` pointer dereferences after type assertions (`v, ok := x.(T)`).
- Flag unnecessary allocations in hot paths (`strings.Builder` vs. `+=` in
  loops, pre-sizing slices when length is known) and HTTP clients without
  explicit `Timeout` or `http.MaxBytesReader` on untrusted bodies.

## 4. Security and Testing

- Check for SQL injection (`database/sql` parameterization), command injection
  (`exec.CommandContext` without shell interpolation), path traversal
  (`filepath.Clean` + prefix validation), and SSRF on user-controlled URLs.
- Verify tests use table-driven `t.Run` subtests, `t.Helper()` in helpers,
  `t.Cleanup` / `t.TempDir()`, and cover error paths and `-race`-sensitive
  concurrent code.
