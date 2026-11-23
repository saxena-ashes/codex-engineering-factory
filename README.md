# Codex engineering factory

Turn a feature request into a checked pull request on a private GitHub repository.
The factory is a Python CLI and the URL shortener is a separate reference app.

## Install

Use Python 3.9 or later, Git, GitHub CLI, and Codex CLI with `exec --json`
and `--output-schema`. The reference CI uses Python 3.12. Run `codex login`
using your ChatGPT account and `gh auth login` using your GitHub account.
Set your Git author name and email (a GitHub noreply address works).

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r reference/requirements.txt
./reference/verify
cd reference
python -m uvicorn shortener.app:app
```

Open http://127.0.0.1:8000 in a browser. Set `SHORTENER_DB` to choose the SQLite
file. The app creates links through `POST /api/links` and serves redirects
through `GET /r/{code}`.

## Run a request

From the factory root with the environment active and a committed `main`:

```sh
python factory/run.py "Return a plain-text Not Found response for unknown short codes."
```

Add `--publish OWNER/REPO` after bootstrapping a private GitHub repository
with the same committed base and enabling GitHub Actions. A successful
published run prints its PR URL and waits for the configured checks. Merge
through GitHub after human review. A local run keeps its branch in the
disposable checkout under the printed evidence directory.

## Reuse it

Keep the factory in a trusted checkout. Invoke its `factory/run.py` with
`--repo /path/to/application` and provide a `factory-target.json` in that
repository, following the example here. Commit the config and the target's
`AGENTS.md`, deterministic verification script, and GitHub Actions workflow
to its configured base. Install target dependencies outside the disposable
checkout and make their executables available on PATH. For the reference
script, `PYTHON` may name an absolute Python executable.

The config supplies the local base branch, verification command as an argv
array, writable paths, existing paths protected against any edits, required
GitHub check names, and number of remediation attempts after implementation
(0–5). A trailing slash selects a directory prefix. Keep test runners,
fixtures, dependency locks and CI declarations outside writable paths, and
protect existing test files. Add `.factory-runs/` to the target's Git ignore
file. The work starts from the committed base, regardless of local changes.

See [architecture and limits](docs/architecture.md), [progress](docs/progress.md)
and [mobile approvals](docs/mobile-approvals.md).
