# Persistent Native Terminal Sessions

**Status:** Implemented as an owner-gated, process-local PTY manager. CI and real Android validation are pending.

## Tools

The local MCP server registers these tools only when the device-local Native Full Access grant is active:

- `bridge_terminal_session_start(cwd?)`: start an interactive Native Termux shell and return an opaque session ID.
- `bridge_terminal_session_write(session_id, data)`: write text to the PTY. Send a newline to submit a shell command.
- `bridge_terminal_session_read(session_id, wait_seconds?, max_bytes?)`: retrieve bounded output.
- `bridge_terminal_session_list()`: list Bridge-owned sessions.
- `bridge_terminal_session_close(session_id)`: terminate the session process group and release its PTY.

The same operations are available in the provider-neutral Core API as `bridge.terminal.session.*`.

## Bounds and ownership

- Four concurrent sessions by default.
- 32 KiB maximum input per write.
- 64 KiB maximum output per read.
- Read wait is limited to 15 seconds.
- Sessions expire after one hour without read/write activity.
- Each session is created by this Bridge process, tracked by a random opaque ID, and isolated in its own POSIX process group.
- The server closes all sessions when its MCP process exits.
- A session's working directory is canonicalized and checked by the Core policy before start.
- Sessions run as the Termux app UID. They do not gain root or bypass Android's app sandbox.

## Limitations

- Session state is in memory and is lost when the Bridge process exits.
- No durable reconnect/resume, background job registry, resource quotas, or cross-process session sharing.
- The PTY layer has not yet been validated on Android/Termux or against interactive applications such as editors, pagers, or full-screen TUIs.
- This capability is not connected to a remote relay and must not be exposed to untrusted clients.
- Native Full Access remains a broad local grant: shell commands may read, modify, or delete any data accessible to Termux. The Bridge does not scan shared storage automatically, but shell text can access it if Android permission was already granted.

## Validation

Unit tests cover disabled-by-default behavior, session capacity, input/read bounds, persistent shell state, session close, and Core/MCP tool gating. A dedicated real MCP SDK stdio integration test exercises the complete start/write/read/close flow. The test result must be checked in GitHub Actions before calling this feature CI-verified. Real-device validation remains a separate gate.


## PTY concurrency

The session map uses a short-lived manager lock. Each session has independent read and write locks, so a blocking select wait in one session cannot block writes to that session or lifecycle operations on unrelated sessions. Multiple reads and multiple writes to the same PTY are serialized independently; closing a session first detaches it from the map, then waits for active I/O before closing the file descriptor. Idle-session cleanup follows the same detach-before-dispose rule.
