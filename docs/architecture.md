# Factory architecture

The runner owns state transitions. The Product Manager defines acceptance
criteria, the Architect proposes a design, and the Project Manager decides
whether the work is ready and hands off a scoped plan. The Software
Engineer can edit the delivery checkout. QA gets a separate writable copy
so tests can create temporary data. The Principal Engineer reviews the
delivery checkout read-only. Both reviewers see the same commit in parallel.
Neither receives the implementation report or the other's verdict. Review
failures and deterministic test output go back to a fresh implementation
session within the configured budget.

The runner commits the candidate after checking changed paths and file types.
It checks baseline health, protects existing tests, records a candidate SHA
and requires two passing reviews and a successful deterministic verification.
With publishing enabled, it checks private visibility and remote base
alignment, pushes the exact candidate SHA to a unique branch, creates a PR
and watches explicitly named Actions checks. The PR stays open for a human.

Every stage uses a native Codex CLI session with a JSON-schema contract.
Native subagents are available in Codex, but this MVP starts top-level
sessions so the runner can set the sandbox per role and independently
require a completed, distinct thread ID for each gate. The role definitions
and standard-format delivery skill live under `factory/` and are passed as
prompt inputs. There is no agent service, database, or UI in the factory.

Each run retains the request, checkout, timestamped progress, Codex JSONL
events, role reports, local verification output, and GitHub check snapshots
if published. Keep evidence local. Raw logs can contain source and test data.

## Limits

- Run against trusted application repositories with trusted verification
  scripts. Those scripts run as the local operator. Codex sandboxing and
  path checks are complementary and do not make untrusted scripts safe.
- The Principal Engineer's read-only session may be unable to run tests
  that need temporary files. QA can run those tests independently in its
  copy. The runner also executes the deterministic gate in the delivery checkout.
- CI failures or timeouts leave an open, unverified PR and return a failing
  exit code. Local failures retain the attempted checkout. There is no
  automatic retry across process crashes. Start a new run against the
  current base after addressing failures or clarifying an escalation.
- A clean run verifies a specific candidate and base. Use GitHub's required
  checks and up-to-date branch rules for continuous enforcement after handoff.
- New baseline test edits, dependency changes and CI changes require a
  separately reviewed baseline change under the reference target policy.
