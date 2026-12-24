# ACP host plugin

This MIT package teaches a local Claude Code or Codex host to operate a separately installed ACP
daemon. Read [the shared skill](skills/acp-control-plane/SKILL.md) for the operating contract.
The [Claude command](commands/acp.md) is a thin entry point to that same workflow.
Its detail lives in topic files under `skills/acp-control-plane/references/`.
The short [quick-flow skill](skills/acp-quick/SKILL.md) delegates one task, asks one question or
reads a result through the [flow helper](scripts/acp_flow.py), and the
[QRSPI skill](skills/acp-qrspi/SKILL.md) runs QRSPI phases with ACP workers.
In Claude Code, [`/acp:ask`](commands/ask.md) and [`/acp:delegate`](commands/delegate.md) open the quick-flow
skill directly for one question or one task. They pre-approve no shell command.
The helper's `default-model` command saves the model a person asked to keep for a provider, in
`~/.config/acp/flow-defaults.json`. A later call without `--model` uses it when the connected
catalog still lists it, and the reply names `modelSource`. Nothing else writes that file.
`default-model --local-first on` saves a policy there that tries a LocalModels builder first
for a builder task naming one or two `.py`, `.rs` or `.swift` files. The helper reads only
`local-models status`. ACP's own local worker runs the model and applies only its patch, and
the usual checks and gate follow. A declined task starts the saved fallback builder under the same
task id, or goes back to the person. Every such reply carries `localFirst`.
The short [debate skill](skills/acp-debate/SKILL.md) and its [`/acp:debate` command](commands/debate.md)
run a read-only debate with the other provider's model. The pinned 0.1.3 runtime includes debates.

The compiled daemon and matching analyzer are external dependencies, not included or licensed
by this package. The original conversation stays the lead. Human approval is the default; a
supporting runtime can grant that designated lead scoped decisions after explicit confirmation.
No automatic download hook, daemon startup hook or MCP configuration is installed here.

## Run simulator tests from a sandboxed builder

For iOS tests, plan the [simulator check](skills/acp-control-plane/references/xcode-cache.md#simulator-tests-from-a-sandbox)
before delegation. The lead reviews each patch and runs it on a separate simulator.
The builder waits for the host result. Xcode compilation caching remains optional.

## Open the local server preview

On macOS the skill opens the map after ACP accepts delegated work. Say **no preview**
to skip it. A new tab selects the run, and follow-ups reuse the map.

Open the project in Claude Code and enter `/acp:acp map`, or ask Codex **“Use ACP to open
the live workflow map for this repo.”** The host starts the bundled Node.js server and opens
the page on this Mac. Choose **Explore example** for a preview or follow a real run once
the repository daemon is connected. [Launch instructions](skills/acp-control-plane/references/workflow-map.md#open-the-local-workflow-map)

The shared skill offers [QRSPI phase decisions](skills/acp-control-plane/SKILL.md#choose-a-workflow)
and [one-run audit reviewers](skills/acp-control-plane/references/audits.md#audit-existing-work).
Use a matching 0.1.3 CLI and daemon for the audit options.

Distribution package version: **0.2.20**. Shared skill contract: **0.11.0**. They are independent
of the daemon version. Provider usage comes from the user's own provider accounts.

Copyright and permissions: [MIT license](LICENSE).

For Claude Code versions supporting one-step marketplace installs:

```text
/plugin install acp --marketplace Vvlladd/acp-plugin
```

This installs the plugin only; the separate compiled runtime is still required.

Install the required daemon using the [public installation guide](https://github.com/Vvlladd/acp-plugin/blob/main/docs/INSTALLATION.md).
The free runtime preview contains no Mac app; its current signing limitations are stated there.
