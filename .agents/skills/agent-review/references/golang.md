# Go Code Review Reference

Use this lens when reviewing `*.go`, `go.mod`, or `go.sum` changes. Check
`AGENTS.md` and `go.mod` for the target Go version and conventions first.

## Error Handling and Context

- Verify every returned `error` is handled or explicitly explained when ignored;
  never discard errors on I/O, close-on-write, or state-changing operations.
- Check error wrapping uses `fmt.Errorf("...: %w", err)` cleanly without
  redundant `"failed to ...: failed to ..."` chaining, and error checks use
  `errors.Is` / `errors.As` instead of `==` or direct type assertions.
- Verify `context.Context` is passed as the first argument to blocking or I/O
  functions, propagates deadlines/cancellation, and is not stored in structs.

## Concurrency and Resource Lifetimes

- Check every spawned goroutine has a clear termination path (context
  cancellation, closed channel, `errgroup`, or `sync.WaitGroup`) to avoid
  leaks.
- Watch for data races: unsynchronized map/slice access, copying `sync.Mutex`
  or `sync.WaitGroup` by value, or closing channels from a receiver or multiple
  writers.
- Verify `defer` cleanup (`resp.Body.Close()`, `rows.Close()`, `cancel()`,
  `mu.Unlock()`) runs immediately after error checks and is not trapped inside
  long-running loops.

## Idioms, Security, and Testing

- Check interface design (accept interfaces, return concrete structs), nil-slice
  vs. empty-slice JSON semantics, and safe type assertions (`v, ok := x.(T)`).
- Flag HTTP clients without timeouts, missing `http.MaxBytesReader` on untrusted
  request bodies, SQL string interpolation, command injection, and path
  traversal (`filepath.Clean` + prefix validation).
- Verify tests use table-driven `t.Run` subtests, `t.Helper()`, `t.TempDir()`,
  and cover error paths and concurrent code under `-race`.
