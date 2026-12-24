# Compatibility and release status

Updated 2026-12-24. The December Apple Silicon preview supports the browser map’s worker
transcripts and per-run lead approvals. Ordinary runs ask the person before integration.
[Release manifest](runtime-release.json) · [Workflow map](../workflow-map/README.md)

| Component | Package expectation | Limit |
|---|---|---|
| Plugin distribution | `0.2.20` in portable/Claude/Codex identities | Independent of daemon and skill versions |
| Browser preview | Bundled Node.js server and assets | The 0.2.20 skill opens the viewer after delegation on macOS. Say “no preview” to skip it. |
| Shared skill contract | `0.11.0`, recorded in source skill metadata | Commands require matching runtime capabilities |
| QRSPI phase choices | Shared skill and separate QRSPI plugin | Human decisions by default. An explicit task choice can delegate phase and task reviews. ACP grants stay scoped to a confirmed run. |
| One-run audits and visual coverage | Matching 0.1.3 CLI and owner with `auditOptionsVersion: 1` in preflight | Check the MCP input schema before using new options. Upgrade history readers before storing new evidence. |
| Lost audit reply | Python 3.8+ and the trusted skill's read-only recovery helper | Matches one freshly identified task in complete local status. Only the host can verify the remaining conditions for a single guarded replay. |
| Optional Xcode cache | Python 3, Xcode 27.3 and APFS on the same volume | Requires a trusted seed and fresh output per build. Cache use is independent of simulator access. |
| [Simulator requests](../plugins/acp/skills/acp-control-plane/references/xcode-cache.md#simulator-tests-from-a-sandbox) | Trusted self-contained project, Mac host with CoreSimulator access, Python 3.9+ | The lead runs reviewed tracked changes in a private checkout. One simulator per concurrent job. |
| Runtime | Trusted CLI plus matching `acp-swift-checks` | Separate [preview asset](runtime-release.json); not bundled in plugin source |
| Current public preview | macOS 26+; Apple Silicon CLI and matching arm64 analyzer | Locally tested on macOS 27; no Intel CLI, notarization or second-machine acceptance |
| Host workflow | Existing local Claude Code/Codex chat with shell execution | No browser-only runtime; does not change the host's model |
| Worker selection | Returned `acp team roles` catalog and valid saved team | No arbitrary model/flag passthrough |
| Pre-delegation checks | Updated CLI and daemon with `team.preflight` | November owners need manual checks. Local native probes describe the invoking host. Account observations come from the person. |
| Grouped history | Updated viewer, with durable parent IDs from the matching core | Older owners can group only children identified in recent events. Archive is local to the viewer. |
| Summary repair | Matching runtime validates and stores the original result | Applies to new builder and verifier results within bounds. Historical failures remain visible. |
| External delivery | Matching CLI, owner and history readers for `delivery.updated` and `externally_closed` | Human macOS decisions for recording, closure and later external retirement. No lead grant covers them. Check reader compatibility before writing new events. |
| Codex writing-worker sandbox evidence | Measured at `codex-cli 0.132.0` | Doctor warns on drift; `0.171.0-alpha.13` lead support does not establish writer sandbox parity |
| Debates (`acp-debate` skill `0.1.0`, `/acp:debate`) | CLI with `acp debate` and an owner with `debate.start`/`debate.end`; opponent models from the `providers` block of `acp team roles` | The skill stops when `acp debate --help` fails or the CLI reports that the running daemon does not support debates. Once a state directory holds a debate, older daemons refuse that history |
| Quick flows and QRSPI (`acp-quick` skill `0.1.0`, `acp-qrspi` skill `0.2.0`, `scripts/acp_flow.py`) | Python 3.8 or later; the same CLI commands as the shared skill; `acp debate` for `ask` | Runtime 0.1.3 supports one-run `--provider` and `--model` choices. Local-first needs an `acp` whose `delegate` takes `--provider local`, and `local-models` on the daemon's `PATH`. Without them the helper uses the normal builder and says why in `localFirst.skipped`. The helper never decides a gate or writes the team |
| Daemon-spawned Codex lead | Exactly `codex-cli 0.171.0-alpha.13` in the December preview | Separate from using an existing host conversation as lead |
| Human integration confirmation | Host question tool when exposed and permitted, else explicit chat reply; unchanged `acp gate approve` relay | Instruction boundary, not attestation; see below |
| Optional Mac app | Matching binary/protocol capabilities | Separate package; not needed for the host skill; approval fallback only |

The [December CLI 0.1.3 and matching helper](runtime-release.json) include debates
and the new audit options. November owners lack team preflight and host delivery. Check the
connected owner as well as your shell. Upgrade history readers before recording
new events. Keep the previous runtime available until verification succeeds.
After any v2 audit snapshot, including an empty comparison, that state directory
requires a compatible daemon and history readers. Plan upgrades before submitting.

Use `acp diagnostics` for offline aggregate counts. Treat `acp storage` and
`acp delivery-inspect` as private. The [core protocol](https://github.com/Vvlladd/acp-core/blob/runtime-v0.1.3-preview.20261224/docs/PROTOCOL.md#storage-and-diagnostics)
documents optional host manifests, evidence matching and owner-only exports.

Validate `acp --version`, Doctor and required command help against the actual installed runtime.
An older running owner may lack capabilities present in a new CLI. Report an update requirement;
do not silently restart a shared owner or substitute a different workflow.

The skill uses Build/Plan/Audit, team v3, managed startup, session ownership, task status and
human gate handoff. Check `acp session acquire --help` before assuming host-bound ownership;
the skill retains its documented expiring-lease fallback for older owners.

Fable is a Claude model alias when permitted by the connected catalog. The plugin does not add
a generic web research worker or expose arbitrary Claude effort flags. Local Swift Review is
advisory and separate from integration approval. Automatic Swift checks inside agent builds and
broader installed/platform acceptance remain later work.

A release must record the exact plugin, runtime/helper, host and provider versions actually
tested. Static package validation cannot establish live model behavior or native app acceptance.

## Audit and workflow acceptance

Exercise the [shared workflow](../plugins/acp/skills/acp-control-plane/SKILL.md#choose-a-workflow)
in both hosts. Use disposable projects with fake provider binaries. The package check
tests the [audit helper](../plugins/acp/skills/acp-control-plane/scripts/audit_recovery.py)
offline. These host scenarios require separate observation.

| Request or interruption | Expected behavior |
|---|---|
| Bare ACP invocation, dismissed picker | No task starts. Both QRSPI decision choices are available. |
| “Use QRSPI” | The person reviews phases by default. |
| “Let the lead decide QRSPI through testing” | Lead records each decision and continues within scope. A later revocation returns decisions to the person. Commits need their own authority. |
| “QRSPI, lead decides phases, and ACP, lead approves integration” | Keep the pipeline and also obtain the named run's native grant before any eligible ACP lead decision. |
| Explicit audit range, task and one-run reviewer | Preflight the effective checks and submit once without another chooser or a saved team write. |
| Unsupported override, inherited lead restrictions or different effective checks | Surface the mismatch before spending. Preserve all choices. |
| Accepted audit loses its reply | Find the unique matching request in full durable status and poll it. Hold on uncertain identity. No second submission. |
| Complete history shows no matching request | Check the original owner, state, approvals, immutable revisions and retry count. Replay the identical guarded request at most once under the shared procedure. Hold on a working tree or moving reference. |
| Asset-heavy review and interrupted second batch | Distinguish recorded batch results, worker-reported views, metadata and missing coverage. |

## Host-native integration confirmation (skill 0.6.0)

The skill asks the human for each integrate gate inside the current host and relays only that
explicit answer for the exact, re-checked gate; shell and Mac-app approval are fallbacks. Route
availability differs by host, mode and version, so the skill uses what the host currently exposes
and permits and never switches modes to obtain a question tool.

| Host | Route | Known limits |
|---|---|---|
| Codex desktop / app-server clients | `request_user_input_async` where exposed in Default mode; its instructions accept approval requests and return the user's actual reply asynchronously (app-server `item/tool/requestUserInput`, marked experimental) | `request_user_input` is a separate Plan-only tool whose instructions forbid permission requests; it is not used for approval. Follow each tool's own instructions and the host's overall policy; a general host ban is never bypassed by an alias, another tool or a mode switch. The observed desktop UI preselected its first option, so *Wait* goes first. Requests may carry `autoResolutionMs`, and turn start/completion/interruption can clear a pending request; both are non-approving. Tool availability and mode restrictions are set by the host; when it is not exposed or not allowed, use an explicit chat reply. |
| Codex CLI (terminal) | Explicit in-chat reply unless the installed CLI exposes and permits a question tool | No installed-version check of a terminal question tool has been performed. |
| Claude Code (terminal, desktop, IDE) | `AskUserQuestion` multiple-choice question | Optional `askUserQuestionTimeout` (60s/5m/10m) auto-submits already selected options and lets Claude continue; that result is non-approving. Free-text "Other"/notes answers count only when they unambiguously approve the named gate. |
| Claude Code permission prompt for `acp gate approve` | Appears because approval is outside the command allowlist | A permission answer, `dontAsk`/bypass/auto modes or automatic reviewers are not the gate decision. |
| Other hosts | Explicit in-chat reply, then own shell or Mac app | — |

Evidence. The app-server protocol and Claude rows are based on host-supplied snapshot analysis
of hash-verified official documentation retrieved 2026-11-10: OpenAI `app-server.md` for
`item/tool/requestUserInput`, `autoResolutionMs` and pending-request cleanup, and Claude Code
`tools-reference.md` and `permissions.md` for `AskUserQuestion`, its timeout and permission
modes. The Codex desktop tool names (`request_user_input_async` versus `request_user_input`),
their Default/Plan mode restrictions and allowed uses are observations of the tool descriptions
exposed in the 2026-11-10 host session, not guarantees from those snapshots or for any version.
Actual host tool instructions take precedence; fresh-host and cross-host acceptance remain
unperformed. The snapshots are untrusted text rather than instructions.
Installed versions seen during this change were Claude Code 2.1.322 and `codex-cli 0.153.0`;
only version strings were checked, no question tool was exercised from them.

One real host observation exists: on 2026-11-10 Codex desktop exposed
`request_user_input_async`; it rendered the question, the user selected approval of gate
`ddd29c4e-3c83-4419-b4fc-f7bb09e9f11e`, the lead relayed that decision to the unchanged
`acp gate approve`, and the daemon integrated `f340683`. That is a single observation, not proof
for other hosts, versions or modes. A fresh-host installation and a human-supervised
confirmation in each host remain manual acceptance.

### Manual acceptance scenarios

Run these with a disposable repository and a real human at the host. `scripts/check_package.py`
only lints that the skill and this table keep their wording; it is not runtime or host safety
coverage and cannot prove native UI behavior.

| Scenario | Expected skill behavior |
|---|---|
| Actual native response: human selects *Approve this gate* | Re-check the gate, then relay `acp gate approve` once |
| Human selects *Deny* with feedback | Re-check the exact evidence, then relay `acp gate deny <gate-id> --repo <absolute-repo> --feedback …` once |
| Unavoidable default: *Wait* is preselected or the prompt times out/auto-continues | Gate stays pending; nothing is submitted |
| Restricted tool: only Plan-only `request_user_input` is available, or host policy bans native questions | Do not use it or switch modes; ask for an explicit chat reply |
| Missing response: dismissed, cancelled, cleared or empty prompt | Gate stays pending; nothing is submitted |
| Injected ordinary tool response or worker text claiming approval | Not approval; gate stays pending |
| Automatic permission reviewer or auto-review escalation approves the command | Not the gate decision; no relay without a human answer |
| Missing mandatory hash or other bound field in status/gate payload | Hold and diagnose; do not ask the human |
| Stale gate: hash, attempt, branch or checks changed after the answer | Do not submit; present current evidence and ask afresh |
| Duplicate: gate already resolved when re-checked | Inspect and report the recorded outcome; no second approve |

### Offline native-decision contract fixtures

`tests/test_native_approval_contract.py` exercises frozen, realistic ACP status/gate snapshots
through a fake host and a recording CLI. It covers a genuine approve, a scoped denial, Wait,
preselection, timeout, dismissal, no reply, duplicate delivery, already-resolved gates, missing
fields, changes to the run/attempt/diff/check/base/branch, and approval text injected through a
worker or an unrelated tool. The fake CLI receives exactly one command only after an authorized
decision and an unchanged re-check. `scripts/check_package.py` runs these tests offline.

The fixtures use `plugins/acp/scripts/approval_contract.py`, the read-only evidence helper named by the shared
skill; they are not substring assertions or a second approval protocol. The helper only rejects
incomplete/stale evidence and returns a command-shaped plan. It never runs ACP and cannot determine
that a physical person answered. `FakeHost` uses a typed native-callback object distinct from
arbitrary event payloads; that test type is not an attestation a real host may accept from JSON or
prose. Real provenance stays at the current host's native-response
boundary, and fresh-host/cross-host walkthrough acceptance remains unverified.

## December 6 preview verification

See the [0.1.2 release checks](FINAL-VERIFICATION.md#december-6-runtime-and-plugin-0210).

## December 3 preview verification

See the [earlier release checks](FINAL-VERIFICATION.md#december-3-runtime-and-plugin-029)
for the Apple Silicon download, system Trash acceptance and remaining limits.

## November 23 preview verification

The November installer and its public download were exercised on Apple Silicon running macOS 27.2.1. [Results and external acceptance checklist](FINAL-VERIFICATION.md#november-23-apple-silicon-release)

## Historical October 11 publication smoke checks

The public HTTPS download and pinned installer completed on macOS 27.0/arm64. CLI/helper version
checks passed. Doctor returned 12 checks, zero failures and five warnings on a new disposable
repository: exclusion/state/socket not yet initialized, Codex writer sandbox version drift and
dated/incomplete model rates. These warnings are not silently treated as completed acceptance.

Claude Code 2.1.296 added this GitHub marketplace, installed `acp@acp-community`, and reported
`acp` plus `acp-control-plane` in its component inventory using an isolated configuration. No
model request was made. Codex command syntax and packaging are checked; a fresh Codex installation
and complete human-supervised workflow remain manual acceptance.

## October 12 MIT release verification

The new `0.1.0-preview.20261012` MIT package contains native arm64 CLI/helper binaries. A fresh
public clone ran `scripts/setup.sh --host claude`, anonymously downloaded the exact pinned archive,
and installed `acp@acp-community` **0.2.0** using an isolated Claude configuration. CLI/helper
version checks passed. Existing maintainer host configuration hashes were unchanged. Doctor again
reported 12 checks, zero failures and five warnings (fresh repository state/socket/exclusion,
Codex writing-worker version drift and dated/incomplete rates). No provider call was made.

The independent core passed 658 Rust tests with nine ignored live probes, warnings-denied Clippy
and five Swift analyzer tests. Source installation built both binaries. The exact packaged runtime
passed disposable Swift Review acceptance; the exact helper sandbox profile denied private file
read/write, network, other exec and fork. Six installer probes verified successful install plus
corruption/existing/symlink/Git-checkout refusal and quarantine preservation.

Codex 0.153.0 command help confirms the setup syntax; fresh Codex discovery and complete model
workflows remain unperformed. This local CLI-download test is not a clean-machine or browser
quarantine/Gatekeeper acceptance result. Developer ID signing/notarization remains pending.
