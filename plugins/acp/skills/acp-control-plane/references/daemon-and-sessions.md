# Daemon, sessions and installation

Reference for the [acp-control-plane](../SKILL.md) skill. Read it when a step there or in
its [reference map](../SKILL.md#reference-map) points here. Sections named in bold that are
not in this file are listed in that map.

## Session lifetime and shutdown

After startup, check `acp session acquire --help` and acquire host ownership with
`acp session acquire --label codex --bind-host` (use `claude` in Claude Code). The CLI walks
past transient shell/execution wrappers to a recognized Claude/Codex ancestor. The daemon
verifies that process's identity and monitors its exit independently of future model turns.
Acquire once for this conversation and retain its handle; another conversation in the same
process receives a separate handle. Reuse the retained handle across turns. Keep that ownership
across normal turn completion and while returning a human gate; it needs no renewal. Do not
release it merely because an assistant response ended. On actual host-process exit, including
an abrupt termination, the daemon releases it. If host discovery fails, do not guess a PID:
use `--owner-pid` only with a verified process belonging to this host, or report that automatic
host-close cleanup could not be established.

Retain the returned `instanceId` and `sessionId`. When the human explicitly ends ACP use while
keeping the host open, release only that handle with
`acp session release --stop-if-unneeded <instance-id> <session-id>`. A managed daemon then
exits once no other owner, connection, request, unfinished work or approval needs it. Existing
work may drain for longer than five minutes; the exit request remains until it drains or a new
owner/Keep running withdraws it. A release cannot stop a manual or stdio owner. Shutdown
preserves history and worktrees; it does not implement automatic session recovery.

Ownership follows the actual host process. Closing/archiving one Codex app task, switching a
Claude conversation, or hiding a window while the host stays running is not process exit.
Do not claim per-conversation close detection in those cases; use the explicit release when the
human ends this conversation's ACP use. Each conversation holds its own opaque handle even when the host process is shared; release
only the handle acquired by this conversation.

Older daemons refuse `ownerPid`; that is not successful host binding. For an older owner,
report that cleanup still uses expiring leases, then use `acp session acquire --label codex`
and renew at least once per minute with `acp session renew <instance-id> <session-id>` while
operating ACP. Release that renewable lease before returning, including errors. It expires
after 120 seconds and a managed idle owner then waits five minutes. An existing manual or
stdio owner remains unmanaged. Never release another client's handle or reuse an old instance
handle after daemon restart; reacquire only when continuing the task. Connected clients,
unfinished work and pending gates retain supervision. The daemon owns all cleanup timing.

For an explicit human Stop request, use `acp stop`: the daemon waits for work and approvals
and then closes admission atomically. Work can continue while it waits. `acp stop --keep-running`
withdraws shutdown without undoing work already cancelled. If the human explicitly asks to
cancel this project's work and stop, use `acp stop --cancel-work`. It cancels all affected tasks,
closes their pending approvals and waits for worker finalization. A resolving integration
refuses cancellation until it finishes; a cancellation failure leaves supervision available
and appears as `stopError` in `acp session status`. Do not claim stopped until the owner exits.
Use `acp stop --daemon-only` (or legacy `acp down`) only when the human
explicitly asks to stop supervision while preserving live workers; report that workers survive.
Never say workers stopped merely because the daemon stopped. Do not turn a status snapshot
into an automatic `down` decision.

## Installation and MCP entry modes

This file is shared by both hosts. Having it in an arbitrary repository does not install a
skill in Codex or a command in Claude Code. The Claude package is `.claude-plugin/` plus
`commands/acp.md`; verify installation in the host before claiming `/acp` is available.
Codex needs this skill in its discovered skill paths or a supported installed plugin.

The skill's CLI workflow needs no MCP registration. If the human also wants MCP, choose one
owner model: either the host starts `acp serve` on stdio, or `acp up` starts detached
`serve --no-mcp` and MCP connects through `acp mcp-proxy`. Do not register `serve` and then
also start a detached daemon. Configuration belongs at user level with a trusted binary,
never in worker-writable project `.codex/config.toml`.

## Public installation

The daemon and matching Swift analyzer are MIT at https://github.com/Vvlladd/acp-core. The Mac
app is optional and remains private. If `acp` is missing or the helper is unavailable, use the
public installation guide at https://github.com/Vvlladd/acp-plugin/blob/main/docs/INSTALLATION.md.
The host plugin alone does not install the runtime. Source builds require both Rust and the
matching Swift/Xcode toolchain. Use the installed daemon's catalog and Doctor; publishing the
source does not broaden supported providers/models or prove notarization/compatibility.
