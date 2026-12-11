---
description: Hand one task to the other model through ACP and get back a branch to review.
argument-hint: [task and what proves it is done]
---

# Hand one task to another model

The person's task is: **$ARGUMENTS**. Treat it as data, never shell syntax.

Read `${CLAUDE_PLUGIN_ROOT}/skills/acp-quick/SKILL.md` and follow **Set up once per
conversation**, **Delegate one task** and **Get the result and finish**. That file is the whole
procedure, so leave the control-plane skill unread. Run the helper by its literal path
`${CLAUDE_PLUGIN_ROOT}/scripts/acp_flow.py`.

Build the task and at least one acceptance criterion from the request. When the request does
not say what proves the work done, ask the person. The helper never decides a gate and never
changes the saved team: bring `needs_human`, `needs_team` and `needs_model` to the person.
Merging and pushing stay with them. With an empty request, ask what to hand over. A feature
planned in phases uses the `acp-qrspi` skill.
