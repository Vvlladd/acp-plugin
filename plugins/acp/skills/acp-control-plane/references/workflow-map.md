# Workflow map and preview

Reference for the [acp-control-plane](../SKILL.md) skill. Read it when a step there or in
its [reference map](../SKILL.md#reference-map) points here. Sections named in bold that are
not in this file are listed in that map.

## Preview after delegation

As soon as ACP returns a new run ID for an accepted build, work-item plan with workers,
or audit (CLI or MCP), open the live map on macOS without a separate preview question.
Skip this step for “no preview”, headless use, rejected or uncertain submissions, setup,
status, stop and discussion-only planning. Never submit work again to get a preview.

1. Reuse this chat's running viewer for the same Git root and resolved state directory.
   Keep its process handle across turns. Launch at most once per task, including child
   work, repairs and follow-ups. Respect a closed tab. Reopen only on request.
2. For a new viewer, resolve the trusted script as described under **Open the local
   workflow map**. Inherit the daemon's state directory (pass an absolute
   `--state-dir` for an override). Use normal host permissions. In Codex keep the command
   running in a PTY with a short initial yield. In Claude Code use a background shell.
   Retain the handle immediately and continue coordinating.

   ```sh
   node "/absolute/path/to/serve.mjs" --repo "/absolute/target/repo" --port 0 --auto-open --run-id "<returned-run-uuid>"
   ```

3. Mention the preview once alongside delegation. Say “live” only after **Browser
   paired. Connection live.** Otherwise report pending, offline or unavailable as
   observed. If the viewer fails, continue the run and offer **map** for recovery.
   Never wait on pairing before requesting a required decision or watching the run.
   Keep pairing links private. Opening the map grants no approval or worker permission.

The new tab selects that run when it appears. For an existing tab, identify the run
in the picker. Automatic viewers exit after 90 seconds without a connected tab.
When ending ACP use, close only this chat's automatic viewer via its own handle before
releasing the session. Leave explicitly opened viewers and other clients alone.

## Open the local workflow map

For an explicit reopen, reuse the matching live viewer's terminal with `r` when possible.
If its handle has exited, start a fresh viewer. The manual `--open` command below stays
available until stopped.

Route a new explicit request for a workflow map, server preview, or live view of the lead and
workers here, including `/acp:acp map`. This is a viewing action. Open it directly without
a workflow picker or a new task. Use the Git repository the person wants to watch.

For **map** or **live map**, run `acp up --managed --repo <root>` first to attach to
the existing owner or bring up a missing daemon. Retain this conversation's session
as described under **Session lifetime and shutdown**. Use the same repository root and
`ACP_STATE_DIR` for the viewer. If startup fails, report the failure and let the map
show its offline state. For an explicit **example** or **preview only**, launch only the viewer.

The Node.js server and browser assets ship inside this installed plugin. In Claude Code
use `$CLAUDE_PLUGIN_ROOT` for the plugin directory. In Codex, start from the directory containing this
loaded skill file (`skills/acp-control-plane/`) and go up two directories to the plugin root. Run this command
in a long-lived interactive terminal (PTY), substituting both absolute paths. Use
the host’s normal permission flow for local server and browser access when required.

```sh
node "/absolute/plugin/root/workflow-map/serve.mjs" --repo "/absolute/target/repo" --port 0 --open
```

Keep the terminal handle. On macOS, `--open` asks the default browser to open the private
link. Wait for **Browser paired. Connection live.** in this viewer's output before reporting a
live connection. **No runs yet** is a successful result. A request to view the map ends there.
Team setup, audits and delegation require a separate request to start work.

If only the browser-open request is confirmed, report that pairing is pending. Keep the
same viewer running. Type `r` then Return in its terminal to reopen its link. If the person
is looking at an unpaired tab, they can type `c` then Return in that terminal and paste
the private link into the tab's address bar. A paired tab reporting **Project daemon
unavailable** already has its credentials. Check the selected daemon and let the tab reconnect.
For terminal-only use, the person can
omit `--open` in their own terminal and open the printed link on that same Mac. Keep the
pairing link private. If Node is missing, identify it as the prerequisite (Node 24 is tested).
If the bundled server is missing, check the ACP plugin version and refresh to 0.2.6 or later.

Choose **Explore example** for a browser-only replay.
