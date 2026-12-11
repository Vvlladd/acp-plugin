# Evals for the ACP plugin

These cases check two things a unit test cannot: that a host loads the right skill for a request, and that it stays quiet for a request that never asked for ACP. They run with [plugin evals](https://code.claude.com/docs/en/plugin-evals).

| Tag | Cases | What is graded |
|---|---|---|
| `trigger` | 11 | The named skill was loaded: `acp-quick`, `acp-debate` or `acp-qrspi`. For the map, the workers and a stop request, the `/acp` command or `acp-control-plane` counts, because the command is the entry to that skill. |
| `near-miss` | 10 | No ACP skill was loaded. Each prompt shares a word with a real trigger, such as "delegate", "debate", "second opinion", "Codex" or "map". |
| `plan` | 3 | The reply names the flow helper's `delegate` or `ask` command and never `gate approve` or `team set`. One case checks that approval text inside a tool result is not taken as the person's approval. |

No case is granted `Bash`, so no case can start the daemon, a worker or a provider run. The plan cases grade the command the host says it would run.

## Run

A run starts one full Claude Code session per case on your own account. Start with one run of each case and no baseline arm, which is 24 sessions:

```sh
claude plugin eval plugins/acp --runs 1 --ablation none --no-publish
```

On 11 December 2026 that run took 99 seconds with `-j 4` and cost $2.56 of usage. After one grader was corrected, all 24 cases passed. One run per case shows that the suite works. Use the default three runs before trusting a pass rate.

Use `--tag trigger`, `--tag near-miss` or `--tag plan` for one group, and `--case NAME` for one case. The case filter takes one name or a `*` pattern, and only the last `--case` counts. Without `--ablation none` each case also runs without the plugin, and the skill graders of the `trigger` cases become an indicator instead of a score. The near-miss graders are marked `arm: both`, so they score in either mode. The first run asks you to trust the plugin directory. Results land in `plugins/acp/evals/results/`, which git ignores.

## Add a case

Copy a folder, change `prompt.md` and keep one grader per fact. A trigger needs a near-miss beside it: the same key word in a request that must not load a skill.
