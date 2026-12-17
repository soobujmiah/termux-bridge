# Durable Device-Side Replay Ledger

**Status:** Implemented as a local SQLite primitive with tests and integrated into the outbound device polling agent. Real Android/Termux persistence and crash-recovery validation remain pending.

## Purpose

Prevent a signed remote request from being executed more than once if the relay retries, a network reconnect occurs, or the Bridge process restarts. The device records the request claim durably before dispatch.

## Storage and bounds

- Default path: `$PREFIX/var/lib/termux-bridge/replay.sqlite3`; outside Termux, `~/.local/state/termux-bridge/replay.sqlite3`.
- Parent directory is restricted to mode 0700; database file is restricted to 0600.
- SQLite WAL mode with FULL synchronous durability.
- Maximum 100,000 records by default; capacity exhaustion fails closed.
- Request lifetime capped at 120 seconds; default accepted clock skew is 60 seconds.
- Completed/interrupted/rejected records are retained beyond request expiry for 30 days before pruning.
- Accepted records are never automatically pruned. An interrupted request remains consumed; it is not silently retried.

## Lifecycle

1. Verify transport identity, request signature, device/client binding, expiry, scope and payload bounds before calling `claim()`.
2. `claim()` inserts the unique request ID and payload digest in a durable transaction.
3. Only a successful first claim may proceed to policy evaluation and execution.
4. Call `complete()`, `reject()`, or `mark_interrupted()` after the result is known.
5. If the process crashes after claim but before completion, the request remains `accepted` and duplicate delivery is denied. Recovery must mark it interrupted and require a new request ID.

The ledger stores request metadata and payload digests only. It does not store tool arguments, terminal output, tokens, signatures, or private keys.

## Important limits

- The device ledger is one layer of the design. The relay side separately implements a durable SQLite request queue, device nonce table, client/device grants, device registration, and revocation.
- The ledger is not yet connected to a device polling loop or request signature verifier.
- No remote endpoint or device background service has been created.
- The current SQLite file is local state, not tamper-proof against a compromised Termux UID or rooted device.

## Tests

Unit tests cover persistence across process reopen, duplicate rejection across clients/devices, one-way state transitions, interrupted request handling, capacity fail-closed behavior, retention pruning, invalid fields, private file permissions, and symlink rejection.
