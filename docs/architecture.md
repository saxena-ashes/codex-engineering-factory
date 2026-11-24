# Factory architecture

## System architecture

```mermaid
flowchart LR
    Operator["Local operator"] -->|"Feature request and optional --publish"| Runner["Factory runner<br/>Local Python CLI"]
    Policy["Target factory-target.json<br/>Base, verification, path policy, retries, CI checks"] --> Runner
    Factory["Role files, delivery skill, report schema"] --> Runner
    Base["Target repository<br/>Committed base branch"] -->|"Clone base"| Delivery["Disposable delivery checkout"]
    Runner -->|"Owns Git state and runs verification"| Delivery

    subgraph Codex["Independent Codex CLI sessions"]
        Planning["Product Manager, Architect, Project Manager<br/>Read-only"]
        Engineer["Software Engineer<br/>Workspace-write"]
        Principal["Principal Engineer<br/>Read-only"]
        QA["QA Engineer<br/>Workspace-write"]
    end

    Runner -->|"Prompts and structured reports"| Codex
    Planning --> Delivery
    Engineer --> Delivery
    Principal --> Delivery
    Delivery -->|"Clone and confirm candidate SHA"| QACopy["Separate QA checkout"]
    QA --> QACopy
    Runner --> Evidence["Local run evidence"]
    Runner -->|"Optional exact-SHA push, PR and check polling"| GitHub["Private GitHub repo and Actions"]
    GitHub -->|"Open PR for review and merge"| Human["Human reviewer"]
```

**Runner** means the local Python orchestrator in [`factory/run.py`](../factory/run.py#L293).
`main()` creates the evidence directory and disposable checkout, pins the
committed base, then constructs [`runner = Run(...)`](../factory/run.py#L327).
That object owns the session handoffs, candidate commits, verification, retries
and optional GitHub publication. Each role, including the Project Manager, is
a separate top-level `codex exec` subprocess launched by
[`Run.start_agent()`](../factory/run.py#L55). The runner supplies the role,
delivery skill, request and stage context, selects the sandbox, and requires
structured output. It checks for one thread ID and a completed turn, then
[`Run.record()`](../factory/run.py#L114) rejects any ID already used in that run.
The factory runs as a CLI without an agent service, database or UI.

## Feature execution sequence

```mermaid
sequenceDiagram
    participant R as Runner
    participant PM as Product Manager
    participant A as Architect
    participant PjM as Project Manager
    participant E as Software Engineer
    participant Q as QA Engineer
    participant PE as Principal Engineer

    R->>R: Verify the committed base in the delivery checkout
    R->>PM: Request and base context
    PM-->>R: Acceptance criteria
    R->>A: Context and acceptance criteria
    A-->>R: Proposed design
    R->>PjM: Context, criteria and design
    PjM-->>R: Readiness decision and scoped delivery plan
    R->>R: Create delivery branch
    loop Initial attempt and any allowed remediation
        R->>E: Planning handoff, writable paths and prior gate feedback if retrying
        E-->>R: Checkout edits and implementation report
        R->>R: Check Git state, clean ignored files, enforce path policy and commit
        R->>R: Clone candidate into separate QA checkout and confirm SHA
        par Independent QA
            R->>Q: Candidate SHA, base, criteria, design and verification command
            Q-->>R: QA verdict from writable copy
        and Independent review
            R->>PE: Same candidate SHA and review inputs
            PE-->>R: Review verdict from read-only delivery checkout
        end
        R->>R: Check QA tracked files and HEAD, verify delivery checkout, check its status and HEAD
        alt Both reviews and deterministic verification pass
            Note over R: Return the verified candidate
        else A review or deterministic verification fails and budget remains
            Note over R: Start a fresh engineer session with both reports and verification output tail
        else Remediation budget exhausted
            Note over R: Stop the run
        end
    end
```

[`Run.deliver()`](../factory/run.py#L165) sends both reviewers the request and
the same review context. The implementation report and the peer verdict are
withheld from each reviewer. QA can create scratch files in its copy. Its
post-review guard checks tracked changes and HEAD. The runner executes the
configured verification command in the delivery checkout after the reviews.
The Principal Engineer's read-only session may be unable to run tests that
need temporary files.

[`Run.snapshot()`](../factory/run.py#L134) checks the expected branch and parent
commit, then evaluates staged changes against the original base. It enforces
writable paths, protects existing baseline files, and checks file types and
diff whitespace. A candidate must differ from its parent. A planning or
implementation report must pass. A review can return `fail` for remediation,
while any escalation stops the run. Session errors and integrity failures
also stop the run. The reference target allows two remediation attempts after
the initial attempt.

## Execution lifecycle

```mermaid
flowchart TD
    Start(["Start request"]) --> Setup["Read target config and clone committed base<br/>Check private visibility and auth if publishing"]
    Setup --> Baseline{"Baseline verification passes?"}
    Baseline -->|No| Stop(["Stop with failing exit status"])
    Baseline -->|Yes| Plan["Requirements, design and delivery plan"]
    Plan --> Attempt["Fresh implementation session and candidate commit"]
    Attempt --> Review["Parallel independent reviews<br/>then deterministic verification"]
    Review --> Gates{"Both reviews and verification pass?"}
    Gates -->|No| Budget{"Remediation attempts remain?"}
    Budget -->|Yes| Attempt
    Budget -->|No| Stop
    Gates -->|Yes| Publish{"Publishing requested?"}
    Publish -->|No| Local(["Success<br/>Verified candidate retained locally"])
    Publish -->|Yes| Remote["Recheck private visibility and remote base SHA"]
    Remote --> PR["Push exact candidate SHA to unique branch<br/>Open pull request"]
    PR --> CI["Poll configured Actions check names<br/>Confirm PR head matches candidate on each poll"]
    CI -->|Missing or pending checks before timeout| CI
    CI -->|All configured checks pass| Done(["Success<br/>PR stays open for human review"])
    CI -->|Check fails, head changes or timeout| Open(["Failing exit status<br/>PR stays open, unverified by the runner"])
    Setup -.->|Setup error| Stop
    Plan -.->|Role failure or escalation| Stop
    Attempt -.->|Role, session or snapshot error| Stop
    Review -.->|Escalation, session or integrity error| Stop
    Remote -.->|Visibility or base check fails| Stop
    PR -.->|Push or PR creation error| Stop
```

[`Run.publish()`](../factory/run.py#L228) checks that the remote base still
matches the pinned baseline before pushing. Successful verification covers a
specific candidate and base. GitHub's required checks and up-to-date branch
rules can enforce freshness after handoff.

## Evidence and limits

- Each run retains its request, delivery checkout, QA copies created during
  reviews, timestamped progress, role reports, Codex JSONL and stderr, and
  verification output under `.factory-runs/<run-id>/`. Published runs save
  GitHub check snapshots when the CLI returns check data. Keep evidence local
  because raw logs can contain source and test data.
- Use trusted target repositories and verification scripts. The runner
  executes verification as the local operator. Codex sandboxing and path
  checks complement that trust requirement.
- Failed runs retain any checkout created so far. After a process crash,
  failure or escalation, address the cause and start a new run from the
  current base.
- Under the reference target policy, baseline test edits, dependency changes
  and CI changes require a separately reviewed baseline change.
