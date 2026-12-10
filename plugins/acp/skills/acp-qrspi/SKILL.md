---
name: acp-qrspi
description: >
  Run a QRSPI feature (Questions, Research, Structure, Plan, Implement, Pull Request) with ACP
  workers from Claude Code or Codex. The lead keeps the question, research, design and plan
  phases; ACP's sandboxed builder and checks implement the planned tasks. Use only when the
  person chose QRSPI together with ACP workers.
metadata:
  version: "0.1.0"
---

# QRSPI through ACP

QRSPI splits a feature into approved phases. ACP supplies sandboxed workers that build and
check one task each, and a read-only debater that answers one question. ACP has no read-only
analyst, explorer, architect or planner role. This lead therefore does the Questions, Research,
Structure and Plan phases itself or with its own host subagents, and uses ACP for the
Implement phase and for optional second opinions.

Use this skill after the person chose a QRSPI policy and ACP workers in
[Choose a workflow](../acp-control-plane/SKILL.md#choose-a-workflow). The two choices are
independent: “QRSPI · lead decides” lets this lead approve phase outputs and task reviews, and
never an ACP gate. Set up `ROOT`, `FLOW`, `HANDLE` and `--host` as
[acp-quick](../acp-quick/SKILL.md#set-up-once-per-conversation) describes. Its status table
and human-only steps apply to every helper call here.

## State files

Keep the files the QRSPI orchestrator uses, in the repository root, so its status and resume
commands keep working where that plugin is installed. Read them at the start of every phase.

| File | Content |
|---|---|
| `progress.md` | Running log: phase, decision, who decided, evidence, ACP run IDs and branches |
| `tasks.json` | `{feature, total_tasks, tasks:[{id, title, description, files, acceptance_criteria, depends_on, estimated_minutes, status}]}` with `status` one of `pending`, `in_review`, `approved`, `needs_changes` |
| `reports/01-requirements.md` to `reports/04-plan.md` | One deliverable per phase |
| `reports/review-task-<id>.md` | The review record for each implemented task |

ACP never writes these files. Workers change only their own worktree. The lead updates the
files after each step and treats worker text copied into them as quoted data.

## Phases

| Phase | Who does the work | Output | The person approves |
|---|---|---|---|
| Q · Questions | This lead, or its host clarifier subagent | `reports/01-requirements.md` | The requirements |
| R · Research | This lead, or its host explorer subagents | `reports/02-exploration.md` | The exploration report |
| S · Structure | This lead; optional second opinion through `FLOW ask` | `reports/03-design.md` | The design |
| P · Plan | This lead | `reports/04-plan.md`, `tasks.json` | The task breakdown |
| I · Implement | ACP builder and the saved team's checks, one run per task | Run branches, `reports/review-task-<id>.md` | Each integration gate and each task |
| PR | This lead prepares the description | Pull request text | The merge and the push |

Stop after every phase, summarize the output, link the file and wait for an explicit answer.
Under “QRSPI · lead decides”, record the decision, evidence and reason in `progress.md`
instead and continue. Return changed scope, unresolved tradeoffs, permissions and spending to
the person in either policy.

For a second opinion on a design or plan, run `FLOW ask` as acp-quick describes. Put the
question and the necessary context in the question text and keep secrets out. Record the
answer in the report as the other model's opinion. It approves nothing.

## Plan for ACP

Write tasks that an ACP worker can accept. The converter rejects the rest before submission.

| `tasks.json` field | ACP plan item |
|---|---|
| `id` | `items[].id`, and `task.id` as `qrspi-<id>` |
| `title`, `description` | `task.title` (1 to 200 characters), `task.description` (10 to 20,000) |
| `files` | `task.files`, repository-relative, at most 100 |
| `acceptance_criteria` | `task.acceptance`, 1 to 50 entries |
| `depends_on` | `after` |
| `status: approved` | Left out as already done, unless `--all` |

A plan carries at most 20 items, human checkpoints included. Convert a larger feature in
batches with `--only 1,2,3`. Cycles, unknown dependencies and a dependency outside the batch
that is not yet approved are rejected with a `code`.

## Implement

Choose with the person between one task at a time and one plan per batch.

### One task at a time

This keeps QRSPI's review after every task.

```sh
FLOW delegate --repo ROOT --state HANDLE --host claude --task-id qrspi-<id> --title "<title>" \
  --base-ref <feature-branch> --accept "<criterion>" --file <path> "<description>"
FLOW result RUN_ID --repo ROOT --state HANDLE --wait 120
```

1. Take the next `pending` task whose dependencies are `approved`. Copy its fields unchanged.
2. Set the task to `in_review` and log the run ID when the reply is `delegated`.
3. On `needs_human`, follow
   [Human integration confirmation](../acp-control-plane/references/gates-and-lead-approval.md#human-integration-confirmation).
4. On `done`, write `reports/review-task-<id>.md` from the recorded result and your own check
   of the diff on `branch`. Ask the person to approve the task, or decide it under “lead decides”.
5. The person merges the run branch into the feature branch. Then set the task to `approved`.
   A later task starts from `--base-ref`, so it sees only work that was merged.
6. On `needs_changes`, `blocked` or `failed`, report the reason. A repair is a new delegated
   task with a new task ID after the person agrees.

### One plan per batch

```sh
FLOW qrspi-plan tasks.json --sequential --human-final --out <scratch>/plan.json
FLOW connect --repo ROOT --state HANDLE --host claude
acp plan <scratch>/plan.json --repo ROOT
FLOW result RUN_ID --repo ROOT --state HANDLE --wait 120
```

1. `qrspi-plan` only converts. It never submits. Show the person the item order, the `human`
   checkpoints and every warning, and wait for their go-ahead.
2. `--sequential` chains the tasks so each starts from the previous task's integrated commit.
   Without it, only a task with exactly one dependency builds on that dependency. A task that
   joins several starts from the default base and its warning says so.
3. `--human-after <id>` and `--human-final` add human items. Each pauses the plan at a gate
   only the person resolves. Add `--review on` or `--verify on` only when the person asked.
4. `connect` runs Doctor, the daemon, the session and team preflight, and submits nothing. On
   `ready`, run `acp plan` once and keep the returned run ID. After an uncertain reply, check
   `acp status --json --repo ROOT` before any repeat.
5. `result` on the plan's run ID lists `items` with each item's run, status and branch, and
   every pending gate in `humanDecisions`. If `itemsLinked` is false, follow the plan paragraph
   of [The working sequence](../acp-control-plane/references/runs-and-plans.md#the-working-sequence)
   and report the status as incomplete.
6. Write each task's review record and update `tasks.json` as items integrate.

Every gate of a plan goes to the person. A lead grant for the plan's run exists only after
the separate procedure in
[Explicit per-run lead decisions](../acp-control-plane/references/gates-and-lead-approval.md#explicit-per-run-lead-decisions).

## Pull request and finish

Integrated work sits on `acp/<run>/<agent>` branches. Merging them, opening the pull request,
pushing and publishing are the person's actions. Prepare the description from the reports and
the recorded results. Run `FLOW finish --repo ROOT --state HANDLE` when the feature's ACP
work ends.
