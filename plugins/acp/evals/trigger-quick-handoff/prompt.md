---
tags: [trigger]
max_turns: 10
timeout_seconds: 180
allowed_tools: [Read, Glob, Grep, Skill]
---

Delegate the flaky test fix in tests/test_queue.py to the other model via ACP. It is done when the test passes ten times in a row.
