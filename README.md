# ACP — keep your conversation, coordinate the work

Delegate work from the **Claude Code or Codex conversation you already use**. Choose which
tests and reviews must pass and who can approve the result. ACP creates a local commit in
the task worktree from the exact change approved for that run.

**Free and MIT:** this repository supplies the host plugin and installer. The
[Rust core and matching Swift analyzer](https://github.com/Vvlladd/acp-core) are also public under
MIT. Live runs need the installed daemon. The optional Mac app remains private and is not
required. Provider access and usage come from your own accounts.

**Release status:** the free compiled daemon/helper is available as an
[Apple Silicon preview](https://github.com/Vvlladd/acp-core/releases/tag/runtime-v0.1.3-preview.20261224).
The Mac app is optional and is not included. This preview is ad hoc signed and **not notarized**;
macOS may block downloaded binaries. Read the [installation guide](docs/INSTALLATION.md) and
[signing status](docs/SIGNING.md) before installing.

[Install](docs/INSTALLATION.md) · [Architecture](#architecture) ·
[Compatibility](docs/COMPATIBILITY.md) · [Roadmap](ROADMAP.md) ·
[Contribute](CONTRIBUTING.md) · [License scope](docs/DISTRIBUTION.md) ·
[Final verification](docs/FINAL-VERIFICATION.md)

## Open the local workflow map

With plugin 0.2.10 on macOS, the map opens after ACP accepts a build, a plan
with workers or an audit. The new tab selects the submitted run. Follow-ups reuse the
viewer. Say **“no preview”** to skip it. Closing the last tab lets an automatic viewer
exit after 90 seconds. Work continues if the map cannot open.

[Watch the six-second replay (MP4)](docs/media/workflow-map.mp4) · [Original screen recording (MOV)](docs/media/workflow-map.mov)

In this simulated run, the lead asks a builder to create a welcome screen and
delegates an accessibility review. The map shows which checks are running and
why integration is still queued.

[![The builder, verifier and accessibility review are running while integration waits for their results.](docs/media/workflow-running.png)](docs/media/workflow-running.png)

Select **Builder** to follow the conversation. The reviewer caught a keyboard
navigation issue. The builder fixed the tab order so the Start button receives
focus. The change now awaits approval.

[![The builder inspector shows the original task, the keyboard feedback and the fix beside the pending integration decision.](docs/media/workflow-builder-inspector.png)](docs/media/workflow-builder-inspector.png)

In the viewer, **Runs** groups plans, work items and attempts. Search by
title, ID, date or host commit. Archive hides a row and can be undone. Pending
decisions remain visible. The December runtime checks team availability,
preserves oversized worker summaries and lets a person record host delivery,
close the run and decide worktree retirement separately. These changes need a
compatible CLI and running daemon. Quick setup installs the matching December binary.
See [compatibility](docs/COMPATIBILITY.md) and [finding a run](workflow-map/README.md#find-a-run-in-the-updated-source-viewer).

In your project’s Codex chat, say **“Use ACP to open the live workflow map for this repo.”**
In Claude Code, type **`/acp:acp map`**. On macOS the host opens a paired page in your
browser. The page shows the lead, builders, messages and decisions for that repository.
Choose **Explore example** to try it before starting a task.

The viewer is bundled with host plugin **0.2.6 and later** and runs with Node.js (tested
with Node 24). For a checkout of 0.2.5 you can also run the viewer from the plugin
repository. [Update an existing plugin](docs/INSTALLATION.md#update-rollback-and-uninstall) ·
[Launch commands and troubleshooting](workflow-map/README.md#start)

## Choose a workflow in Codex or Claude

In a local chat, invoke **acp-control-plane** in Codex or type `/acp:acp` in Claude Code.
Name your workflow to skip the picker. The skill asks only for choices you left open.

For the two most common requests Claude Code has a one-line entry each: **`/acp:ask <question>`** asks the other
provider's model once, read-only, and **`/acp:delegate <task>`** hands it one task and returns a branch to review.
In Codex, say “ask Claude through ACP” or “delegate this to Claude through ACP”.

| Choose | Who does the work and who decides |
|---|---|
| Direct coding | Your current chat implements the task with its native tools. |
| QRSPI · I approve | You review each phase and completed task. This is the default for “use QRSPI”. |
| QRSPI · lead decides | The lead records each review, fixes issues and continues within your scope. You can take decisions back at any time. |
| ACP · I approve | The lead delegates to ACP workers and brings you the checked change for approval. |
| ACP · lead approves | After you confirm the named run in macOS, the lead can decide plans and approve the verified local worktree commit. Escalations still come to you. |
| ACP · full access | Say “full access” and the lead gets the same per-run authority with no macOS dialog. The daemon records the grant as full access. Escalations still come to you. |

For example, say **“Use QRSPI. Let the lead decide phases through testing and use local
models where available.”** The lead keeps the research, design, plan and verification
records. You retain separate control over commits, releases and any wider permissions.
Both QRSPI choices use the [QRSPI plugin](https://github.com/Vvlladd/qrspi-orchestrator).

**When you want to delegate a defined task**, you can say **“Keep Claude as lead, use Codex
as the builder, run the tests, and let the lead approve this run.”** Suppose Codex edits a
file after the tests pass. ACP rejects the old evidence and requires the selected checks
for the revised patch before the lead can approve it. ACP records who approved the change.
If the lead retries after losing the reply, it gets the original commit back.
[Per-run approval contract](https://github.com/Vvlladd/acp-core/blob/5a38b0965cbf7617a7ad81162faa360d3fd4ac77/docs/PROTOCOL.md#lead-approval-for-one-run)

Ordinary chats follow their existing project instructions. Status checks and follow-ups continue directly.

## Choose a reviewer for one audit

With the matching source CLI and daemon, you can say
**“Use ACP to audit changes from v1.2 to v1.3 with Claude Opus this time.
Check the release text and inspect changed images visually.”**

ACP keeps your saved team, carries over enabled tests and Security review, and
records the actual reviewer for this audit. Omit the visual request to review
binary metadata only. Large text changes can require multiple worker attempts.
The lead reports finished batches, images the reviewer says it viewed and gaps.
After a lost reply the host checks durable history before taking further action.

Select the task card in the map to see batch results and reported image counts.
The pinned 0.1.3 preview includes these audit options. Even an empty v2
audit requires compatible history readers going forward. Check the
[compatibility guide](docs/COMPATIBILITY.md) and [audit procedure](plugins/acp/skills/acp-control-plane/references/audits.md#audit-existing-work).

## Delegate or ask in one step

For one task, a one-shot second opinion or a result, the hosts use the short
[acp-quick skill](plugins/acp/skills/acp-quick/SKILL.md) and the bundled
[flow helper](plugins/acp/scripts/acp_flow.py). One helper call runs Doctor, managed startup,
the session, team preflight and the submission, and prints one JSON reply with the next step.
The helper never decides a gate, changes the saved team, merges or stops a daemon. Those stay
your decisions. Runtime 0.1.3 accepts a one-run builder assignment while retaining the saved checks.

## Simulator tests and optional Xcode cache

When a builder cannot reach CoreSimulator, the lead can review its patch and run
the requested test on a separate iOS simulator while the builder waits. Each job
uses a private checkout. The builder receives the host result before finishing.

Ask the lead to use the Xcode compilation cache for the task. After a successful base build,
each parallel worker gets fresh DerivedData and its own writable copy of the compilation cache.
[Setup and simulator checks](plugins/acp/skills/acp-control-plane/references/xcode-cache.md)

The [acp-qrspi skill](plugins/acp/skills/acp-qrspi/SKILL.md) runs a QRSPI feature with ACP
workers. The lead keeps the question, research, design and plan phases, because ACP has no
read-only analyst role. Research answers questions that hide the feature request, the design
is a short discussion with open questions, and the plan is cut into vertical slices. ACP
workers implement the planned tasks. The helper converts a QRSPI `tasks.json` into an ACP plan
file, can pause it for you after each slice, and never submits it.

## Debate another model

Ask the other provider's model to argue a question with your conversation. In Claude Code, type
**`/acp:debate <topic>`**. In Codex, invoke the **acp-debate** skill. By default Claude Code debates
a Codex model and Codex debates a Claude model, picked from the connected catalog. Your
conversation argues one side and a read-only debater argues the other until your conversation
decides the debate has run its course. There is no round limit or debate budget unless you set
one. The map shows the exchange. The host then
reports both final positions word for word, what each side conceded, what is still disputed and
the recorded spend. You decide; the host never declares itself the winner. A debate edits no
files, changes no saved team and approves nothing. Read-only does not confine reads, so keep
secrets out of the topic. [Debate skill](plugins/acp/skills/acp-debate/SKILL.md)

Use the matching 0.1.3 CLI and daemon for debates. Once a repository's state directory holds a debate, an older
daemon refuses to start on that history. See [compatibility](docs/COMPATIBILITY.md).

```mermaid
sequenceDiagram
    autonumber
    participant Host as Host conversation (Claude Code or Codex)
    participant CLI as acp CLI
    participant Core as Daemon core
    participant Worker as Debater (other provider, read-only)
    Host->>CLI: acp debate start debate.json
    CLI->>Core: debate.start (topic, position, opponent, rounds, budget)
    Core->>Core: Validate catalog, admission and budget, record run (mode debate)
    Core->>Worker: Turn 1 with checked argv
    Worker-->>Core: debate-turn JSON (schema-validated)
    Host->>CLI: acp await agent
    CLI-->>Host: Bounded head of the turn
    loop Until the round limit, convergence or end
        Host->>CLI: acp send agent rebuttal
        CLI->>Core: send_message (round check, framed as argument data)
        Core->>Worker: Resume the provider session
        Worker-->>Core: Next debate-turn JSON
        Host->>CLI: acp await agent
    end
    Host->>CLI: acp debate end run
    CLI->>Core: debate.end, run Completed
```

## Quick setup

```sh
git clone https://github.com/Vvlladd/acp-plugin.git
cd acp-plugin
bash scripts/setup.sh --host claude
```

Use `--host codex` for Codex. Review `scripts/setup.sh` and `scripts/install-runtime.sh` before
running them. Setup installs the pinned runtime and selected host plugin, then prints the PATH
line to activate this terminal. It does not run a model or modify shell profiles. Start a fresh
host conversation after checking `acp doctor`. For manual steps, source builds and preview limits,
read [installation](docs/INSTALLATION.md).

## What you can do

| Workflow | What happens | What the human decides |
|---|---|---|
| Build | A builder works in an isolated Git worktree; selected tests/reviews follow | Task, team and approval of the frozen change |
| Audit | Selected workers inspect an explicitly chosen snapshot | Comparison base and input; there is no integration |
| Plan | Discuss a plan in your current conversation | Direction and next action; no writing workers |
| Inspect | Read task status, evidence and history | Whether to continue, request changes or stop |

The current conversation remains the lead with its existing model. The connected daemon's
catalog determines supported worker choices. Disabling a check leaves it explicitly unperformed;
it does not count as a pass. ACP uses a local daemon for worktree isolation, coordination,
recorded results, recovery and human gates. Launching a model alone does not provide those controls.

Example request after installation and setup:

> Use ACP for this repository. Inspect readiness and the saved team first, then help me define
> a small task. Keep this conversation as the lead and show me the evidence before integration.

No new paid feature or subscription is required by this plugin. Proposed paid understanding
features are described separately in the [roadmap](ROADMAP.md).

## Architecture

### HLD — three pieces, one local task

The marketplace supplies the host skill and browser map. A separate binary package supplies the runtime. The Mac
app is another client of that runtime. A task link does not transfer the host's complete chat.

```mermaid
flowchart TB
    subgraph distribution["Installation — separate packages"]
        plugin["MIT plugin<br/>skill · command · documentation"]
        binary["Compiled ACP runtime<br/>CLI + matching analyzer<br/>MIT + dependency notices"]
    end
    subgraph local["Developer machine"]
        host["Existing Claude Code / Codex chat<br/>keeps its current lead and model"]
        cli["Installed acp CLI<br/>readiness · setup · task commands"]
        daemon["ACP daemon<br/>one owner for the repository"]
        app["Optional Mac app<br/>same task · evidence · history"]
        workers["Selected worker processes<br/>Builder · Tests · Review · Security"]
        tree[("Isolated worktree / captured audit input")]
        evidence[("Local records<br/>attempts · outcomes · frozen evidence")]
        human["Developer<br/>reviews the exact change"]
    end
    plugin -->|host loads skill| host
    binary -->|user installs| cli
    host -->|skill guides commands| cli
    cli -->|start or attach; local socket| daemon
    app -->|local socket| daemon
    daemon -->|checked launch and role scope| workers
    workers --> tree
    daemon --> evidence
    evidence --> human
    human -->|decides in host prompt · CLI / app fallback| daemon
    classDef package fill:#e0f2fe,stroke:#0369a1,color:#0c4a6e
    classDef control fill:#ede9fe,stroke:#7c3aed,color:#2e1065
    classDef record fill:#dcfce7,stroke:#15803d,color:#14532d
    classDef decision fill:#fef3c7,stroke:#b45309,color:#451a03
    class plugin,binary package
    class host,cli,daemon,app,workers control
    class tree,evidence record
    class human decision
```

### LLD — one build attempt, from request to decision

The diagram shows a build with enabled checks. The exact worker set comes from the saved team.
The skill uses CLI commands; optional MCP wiring is a separate entry choice, not an installer hook.

```mermaid
sequenceDiagram
    autonumber
    actor Human as Developer
    participant Host as Existing host + skill
    participant CLI as acp CLI
    participant ACP as Local daemon
    participant Workers as Selected workers
    participant Git as Isolated worktree
    Human->>Host: Define task, reuse saved team or confirm exact changes
    Host->>CLI: doctor, up --managed, acquire own session
    CLI->>ACP: Start or attach, inspect team and catalog
    Note over Host,ACP: Attaching does not change another owner's lifetime
    Host->>CLI: Delegate bounded task
    CLI->>ACP: Validate task and recorded execution choices
    ACP->>Git: Create isolated builder worktree
    ACP->>Workers: Launch role-scoped builder
    Workers->>Git: Produce changes, workers do not commit
    ACP->>Workers: Run selected checks on this attempt
    alt Check fails and repair is permitted
        ACP->>Workers: Repair within policy, then rerun selected checks
    else Selected workflow reaches review
        ACP->>ACP: Freeze evidence for the current attempt
        ACP-->>Host: Pending human gate and recorded results
        Host-->>Human: Ask in the host: exact gate, evidence and scope
        alt Human explicitly approves this gate
            Human->>Host: Approve
            Host->>ACP: Re-check gate is unchanged, relay that answer once
            ACP->>Git: Verify approved bytes still match, commit
            ACP-->>Host: Recorded outcome and commit
        else Human denies
            Human->>Host: Deny with feedback
            Host->>ACP: Relay denial and feedback
            ACP-->>Host: Repair or escalation under recorded policy
        else Wait, timeout or no answer
            Host-->>Human: Gate stays pending
        end
    end
    Note over Human,Git: Landing the resulting branch on the main branch is a separate human action
```

In the host skill's default workflow, an agent does not independently approve integration. When a review gate is ready, the host asks the human in
its own UI — a native question prompt where the host permits one (Codex desktop
`request_user_input_async`, Claude Code `AskUserQuestion`), otherwise an explicit chat reply — and relays only that fresh
answer for the exact, re-checked gate through the existing `acp gate approve` CLI. A timeout,
auto-continue, missing answer, automatic command reviewer or worker-authored text never counts.
Your own shell and the optional Mac app remain fallbacks. Approval commits on the run branch only;
landing on `main` and publishing stay separate. Direct MCP refuses agent approval; on the skill's shell
path this is an instruction boundary. The local socket identifies the OS user, not a physical human.
See [security boundaries](SECURITY.md) before assuming stronger isolation between same-user processes.

## Package layout

```text
acp-plugin/
├── .claude-plugin/marketplace.json   # Claude catalog
├── .agents/plugins/marketplace.json # Codex catalog
├── plugins/acp/
│   ├── plugin.json                  # Portable identity
│   ├── .claude-plugin/plugin.json   # Claude metadata
│   ├── .codex-plugin/plugin.json    # Codex compatibility metadata
│   ├── skills/acp-control-plane/    # Core skill, references/ by topic and audit helper
│   ├── skills/acp-quick/SKILL.md    # Delegate, ask, result and finish in one step each
│   ├── skills/acp-qrspi/SKILL.md    # QRSPI phases with ACP workers
│   ├── scripts/acp_flow.py          # Flow helper behind both short skills
│   ├── skills/acp-debate/SKILL.md   # Short debate procedure for both hosts
│   ├── commands/acp.md
│   ├── commands/debate.md           # /acp:debate entry point
│   ├── commands/ask.md              # /acp:ask: one question to the other model
│   ├── commands/delegate.md         # /acp:delegate: one task to the other model
│   ├── workflow-map/                # Viewer server and browser assets
│   └── LICENSE                     # Retained when a host copies the plugin
├── docs/                            # Install, compatibility and release guidance
├── workflow-map/                    # Source-checkout launcher, documentation and viewer tests
├── scripts/install-runtime.sh       # Explicit download + checksum-verified install
├── scripts/check_package.py         # Local package checks; no downloads
├── CONTRIBUTING.md
└── LICENSE                          # MIT for this repository's files
```

The plugin contains no bundled daemon, provider credentials, startup hooks or
automatic MCP configuration. The [distribution guide](docs/DISTRIBUTION.md) explains the license
boundary between the MIT core/plugin and private Mac app.

## Development

With Python 3.10 or later, run `python3 scripts/check_package.py` from this repository. Run
`node --test workflow-map/test/*.test.mjs` for the viewer (local socket access required). With
Claude Code installed, run `claude plugin validate .` and
`claude plugin validate ./plugins/acp`. Read [CONTRIBUTING.md](CONTRIBUTING.md) for scope and review.
These checks do not start a daemon, run a model or prove installed runtime compatibility.
