# Free preview verification

## December 24, 2026 · Plugin 0.2.20

Two concurrent Codex builders requested focused tests from separate worktrees
on the same iOS project with ACP 0.1.3. The Mac host ran both reviewed patches
on separate iOS 27.3 simulators with Xcode 27.3. The test actions overlapped
for 21.4 seconds. Both builders received their passing results and reached
human integration gates. This exercise used Codex workers only.

Each complete suite passed four of five tests. The unchanged base passed
three of four. All three runs failed the same existing orientation assertion.
A separate sandbox check without cache seeding confirmed that a failing
test returned a failure to the requester.

The [simulator handoff tests](../tests/test_xcode_simulator.py) use disposable
Git checkouts and simulated Xcode responses. They cover snapshot identity,
stale results, timeouts, destination checks and incomplete or failed tests.

## December 24 runtime and plugin 0.2.19

The [Apple Silicon preview](runtime-release.json) pairs CLI and daemon 0.1.3 with the Swift analyzer.
The release checks on macOS 27.2.1 passed 901 Rust tests (10 ignored), warnings-denied Clippy,
five analyzer tests, the disposable Swift Review walkthrough, its sandbox probe and six
installer checks. Both binaries have ad hoc signatures. Developer ID signing, notarization
and verification on another Mac remain open.

The plugin includes the [opt-in Xcode cache procedure](../plugins/acp/skills/acp-control-plane/references/xcode-cache.md).
The lead creates a seed for each project and build configuration. Workers receive private copies.
The host can run simulator tests when the worker sandbox blocks access to CoreSimulator.

## December 6 runtime and plugin 0.2.10

The [0.1.2 preview](https://github.com/Vvlladd/acp-core/releases/tag/runtime-v0.1.2-preview.20261206)
includes the CLI and Swift analyzer. The [historical installer pin](https://github.com/Vvlladd/acp-plugin/blob/v0.2.10/docs/runtime-release.json)
records the public source revision and archive checksum. Upgrade history readers
before creating v2 audits or debates. See [compatibility](COMPATIBILITY.md).

On Apple Silicon with macOS 27.2.1, the core passed 856 Rust tests with 10 ignored,
warnings-denied Clippy, five Swift tests and the analyzer sandbox probe. The packaged
Swift Review walkthrough passed. All 314 internal checksums and both ad hoc signatures
verified. All six installer checks passed, including quarantine preservation.

The packaged CLI completed a 183-path comparison with four binary images, a one-run
reviewer and an unchanged saved team. A repeated request recovered the same run.
Both debate directions completed a one-round exchange. These tests used fake providers.
They do not establish provider availability or visual accuracy.

The packaged viewer passed 64 tests. Claude validated both manifests with an optional
icon warning. Developer ID signing, notarization and a second Mac remain unverified.

## December 3 runtime and plugin 0.2.9

The [December Apple Silicon release](https://github.com/Vvlladd/acp-core/releases/tag/runtime-v0.1.1-preview.20261203)
contains CLI 0.1.1 and the matching Swift analyzer. The [historical installer pin](https://github.com/Vvlladd/acp-plugin/blob/v0.2.9/docs/runtime-release.json)
identifies that ZIP, SHA-256 and public source revision. On macOS 27.2.1 the
public download passed the installer and all 314 internal checksums. Both ad hoc
signatures verified. The installer suite passed six cases including preservation
of browser quarantine. The packaged advisory Swift Review walkthrough passed.

The core suite passed 831 Rust tests with 10 ignored, Clippy and five Swift tests.
A separately selected macOS test exercised a previously refused Trash receipt,
restored the disposable item and verified its sibling registration. The packaged
viewer passed 60 tests. Host checks covered six approval and 14 retirement cases.
Claude validated both manifests with the optional icon warning.

These checks used local fixtures. Live provider access, writer version parity,
fresh-host journeys, a second Mac and notarization remain unverified.

## December 3 host plugin 0.2.8

The packaged viewer passed 60 Node tests. WebKit at desktop and narrow widths
exercised plan groups, search, attempt selection, archive and restore, draft
comparison and shortened summary details. The host contract checker passed six
approval and 14 retirement cases. Claude validated both manifests with its
optional icon warning. Tests used local fixtures. Fresh paid worker runs and
second-machine acceptance remain open. See [runtime compatibility](COMPATIBILITY.md).

## November 29 host plugin 0.2.7

The packaged viewer passed 46 Node tests. On macOS, the default browser followed the
private launch link and opened an authenticated stream to a disposable managed daemon.
WebKit displayed the first recorded run and recovered from a daemon interruption in the
same tab. A second open request required a newly paired browser before the terminal
reported success. Verification used local fixtures and required no provider calls.

## November 29 host plugin 0.2.6

On an Apple Silicon Mac running macOS 27.2.1, fresh profiles in Claude Code 2.1.330 and
Codex CLI 0.171.0-alpha.13 each installed the viewer inside the plugin cache. From an
unrelated Git project, both installed servers paired over loopback and streamed live
status from the checksum-verified November runtime. With the daemon offline, WebKit
loaded the installed page and clicking **Explore example** rendered the graph. The
checks used Node 24.22.3. They required no provider calls. Second-machine verification is still open. [Launch and update instructions](INSTALLATION.md#open-the-browser-preview)

## November 23 Apple Silicon release

On macOS 27.2.1, the installer downloaded the public November ZIP anonymously, verified its
SHA-256 and installed the CLI and analyzer in a disposable directory. The downloaded daemon
reported `humanSetupVersion: 2` and Doctor completed with zero failures and two warnings about
dated model pricing and the Codex writer sandbox version. The October and November packages
could be selected side by side. Six installer tests covered valid installation, checksum
rejection, existing and symlink destinations, Git checkout refusal and quarantine preservation.
Both executables are ad hoc signed.
[Release and checksums](https://github.com/Vvlladd/acp-core/releases/tag/runtime-v0.1.0-preview.20261123)

## External acceptance checklist

Use these steps to record results on a new machine and in fresh host sessions.

- [ ] On a test Mac, record macOS, architecture, host CLI versions and package hashes.
- [ ] Inspect the MIT license and included dependency notices.
- [ ] Download/extract the exact proposed runtime through the intended distribution path.
      Record macOS’s signing/quarantine result honestly. Do not remove quarantine or disable
      Gatekeeper. A local development build passing does not establish downloaded acceptance.
- [ ] Place the CLI and matching analyzer together outside a customer repository; preserve
      permissions and notices. Verify the release checksum list before execution.
- [ ] Run `acp --version` and `acp doctor --repo /absolute/path/to/disposable/repo`.
      Record unsupported/missing providers explicitly.
- [ ] In a chosen test Claude Code host, install this marketplace and confirm `/acp:acp`
      in a fresh conversation. Check that setup does not start paid work automatically.
- [ ] In a chosen test Codex host, add the local clone’s marketplace and install ACP;
      confirm `acp-control-plane` in a fresh conversation. Keep only one active ACP plugin.
- [ ] In a disposable repository, inspect readiness and confirm an exact supported team.
      Provider work is optional and consumes the user’s provider account; authorize it explicitly.
- [ ] If exercising a build, inspect frozen evidence and personally approve or deny the gate.
      Confirm the agent waits. Never use a real production gate as a test.
- [ ] Confirm the current host remains the lead and task/history views describe the same run.
      Complete chat transfer is not promised.
- [ ] Finish work before changing runtime versions. Test returning to the previous version
      while preserving local history. Do not run two daemon owners for one repository.
- [ ] Record results, limitations and supported platforms. Use these observations for the next accepted release and supported-platform claims.

An official marketplace directory submission is optional and separate from this GitHub catalog.
