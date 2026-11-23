---
name: delivery
description: Deliver a scoped change through independent acceptance checks and engineering review.
---

Use the supplied baseline SHA and candidate diff as the source of truth.
Report pass when your own assigned stage succeeds. Later stages are the
runner's responsibility. Awaiting a later stage is a routine handoff.
The runner requires both independent reviews and deterministic verification
on the same candidate before publishing. It feeds blocking findings to the
next implementation attempt and stops on escalation or exhausted remediation.
Keep the PR open for human review and merge.
