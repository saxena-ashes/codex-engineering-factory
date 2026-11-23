---
name: delivery
description: Deliver a scoped change through independent acceptance checks and engineering review.
---

Use the supplied baseline SHA and candidate diff as the source of truth.
Pass implementation only after both independent reviewers and deterministic
verification pass on the same candidate. Feed blocking findings to the next
implementation attempt. Stop on escalation, repeated failure or exhausted
time and report the evidence. Keep the PR open for human review and merge.
