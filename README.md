# Actions Nurse

**Find the first useful error in a failed GitHub Actions run before you retry it.**

Give Actions Nurse a public run URL or a sanitized excerpt. It identifies the failing step, quotes the relevant log line and suggests one safe check. For example, a final exit code of 2 tells you little. An earlier TypeScript error can name the missing export and the file that imports it. You decide whether to edit or rerun anything.

[Trace a sample failure](https://mangeshraut712.github.io/mangeshs-merge-guide/actions-nurse/#field-tests) · [Setup](https://mangeshraut712.github.io/mangeshs-merge-guide/actions-nurse/#install) · [Compare all three skills](https://mangeshraut712.github.io/mangeshs-merge-guide/#compare)

## What the benchmark measured

Both chats used local Rules on the same sanitized TypeScript log, identified two missing exports and suggested comparing the imports with the modules that define them. This test excluded live log retrieval, repairs and reruns.

| Tokens per fresh chat | v0.1.2 | v0.1.3 | Change |
| --- | ---: | ---: | ---: |
| Startup input | 9,187 | 9,187 | Unchanged |
| **Uncached input + output** | 10,982 | 10,321 | 6.02% fewer |
| Cached input | 19,723 | 19,087 | 3.22% fewer |
| Total including cache | 30,705 | 29,408 | 4.22% fewer |

One chat per version on the same task. Uncached input includes startup. The shared weekly meter stayed at 79% in both chats. Its rounded display cannot show exact usage per chat. **v0.1.5 is a documentation update** and was not benchmarked separately.

[Full comparison](https://mangeshraut712.github.io/mangeshs-merge-guide/actions-nurse/#benchmark) · [Per-call data](https://mangeshraut712.github.io/mangeshs-merge-guide/published-calls.csv)

## Install or upgrade

[GitHub release](https://github.com/mangeshraut712/actions-nurse/releases/tag/v0.1.5) · [npm package](https://www.npmjs.com/package/@mangeshraut712/actions-nurse) · [Offline examples](#try-it-offline) · [Fixtures](fixtures) · [CLI](cli) · [Docs](docs/README.md)

With Node.js 20+ and Python 3.12 (`python3`), preview the skill installation or try the demo. The initial npm download requires network access.

```bash
npx --yes @mangeshraut712/actions-nurse@latest demo
npx --yes @mangeshraut712/actions-nurse@latest install --target codex --dry-run
npx --yes @mangeshraut712/actions-nurse@latest install --target codex
```

Run the last command after checking the destination. Replace `codex` with `claude` or `cursor` for those agents. Start a fresh session and ask `$actions-nurse replay the offline examples`.

### Upgrade an existing copy

The installer refuses existing directories. Preview the original destination using the same target and scope, then move the existing skill folder to a backup **outside** the agent’s skills directory. Run the install command above and compare any local edits with the backup before restoring them. For project installs, add `--scope project` in the original repository.

To inspect the update separately, choose a new folder. This command leaves the active skill in place.

```sh
npx --yes @mangeshraut712/actions-nurse@latest install --dest ./actions-nurse-preview
```

For offline setup, download [actions-nurse.zip](https://github.com/mangeshraut712/actions-nurse/releases/download/v0.1.5/actions-nurse.zip), verify [SHA256SUMS](https://github.com/mangeshraut712/actions-nurse/releases/download/v0.1.5/SHA256SUMS) and copy the complete folder into the empty destination.

### First diagnosis

For a short answer, ask `$actions-nurse summary <public run URL>`. You get the
failed step, a cited diagnostic and one next check. Omit `summary` for the
five-field report. Public runs can include source links pinned to the failing
commit and verified matrix labels. For offline triage, paste only a sanitized
step and its first error with one surrounding line on each side.

Rules recognize npm lockfile drift, Python import failures, TypeScript module
resolution and assignment errors, equality mismatches and missing Pages
artifacts. A recognized symptom does not establish its underlying cause.

This is the Open Agent Hackathon 2026 Wildcard [Tinkerer] build. It keeps the useful part of a CI assistant deliberately narrow: bring it a failed run, get a reviewable diagnosis, see the related evidence, and carry forward what the team learned from the last similar incident.

[![CI](https://github.com/mangeshraut712/actions-nurse/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/mangeshraut712/actions-nurse/actions/workflows/ci.yml)
![MIT](https://img.shields.io/badge/license-MIT-0071E3)
![Gemma 4](https://img.shields.io/badge/model-Gemma%204-0071E3)

> **Open Agent Hackathon:** submitted 28 Oct 2026 4:30 AM IST ([submission hub](https://hackathon.genai.works/submissions?hackathon_id=019fd164-82b9-7382-a536-d9093c576ed2)). See [docs/OPEN-AGENT-SUBMISSION.md](docs/OPEN-AGENT-SUBMISSION.md).

> [!IMPORTANT]
> **Privacy boundary.** Treat a failed CI log and screenshot as untrusted and
> potentially sensitive. Actions Nurse records only a fingerprint and safe
> execution metadata in its activity trace—not raw logs, prompts, API keys, or
> authorization headers. Do not paste secrets or private incident data into a
> hosted-model run unless that is appropriate for your environment.

## What changed in 0.1.3

Invoke `$actions-nurse` explicitly. Offline excerpts go directly to local Rules. Only public run URLs need the [GitHub evidence checklist](skills/actions-nurse/references/public-run.md). Include that file when distributing the skill. Read-only limits and the evidence standard apply in both modes.

To try the source version in a separate directory, run `python3 scripts/package_skill.py ../actions-nurse-preview` from this checkout, then `python3 -I ../actions-nurse-preview/scripts/replay_ci_case.py`. The pinned npm commands use the released version.

## Optional compact CLI run

Use a sanitized file and the complete installed bundle. Keep the workspace read-only. This mode excludes public URLs, pasted logs that need temporary files and any reruns.

For a fresh Codex CLI chat, save your task in `task.txt` with the explicit path to the local skill. Run from the trusted task directory. These flags apply to this process only.

```sh
codex exec -c 'personality="none"' --verbosity low --effort low \
  --no-read-memories --no-subagents --disable apps --disable plugins \
  --web-search disabled --sandbox read-only - < task.txt
```

The [source preview measurements](https://mangeshraut712.github.io/mangeshs-merge-guide/#compact) include startup and use additional CLI instrumentation. The published npm version has its own results. Check CLI flag support before use.

## Check a sanitized excerpt

With Node.js 20+ and Python 3.12, run this from a trusted checkout.

```sh
npx --yes @mangeshraut712/actions-nurse@latest triage < fixtures/npm-typecheck.txt
```

Replace the fixture with a short, sanitized text file from one failed step.
This mode runs locally and prints the first matching line number, the inferred
category and one read-only check. It does not print the input, write a report
or use model credentials. An unmatched excerpt returns an unknown diagnosis.
The command accepts up to one million characters.

In Codex, try `$actions-nurse https://github.com/mangeshraut712/mangeshraut712.github.io/actions/runs/50062560098`.
The [failed job](https://github.com/mangeshraut712/mangeshraut712.github.io/actions/runs/50062560098/job/154336863674)
has a generic exit code and specific Playwright annotations. Compare the
expected and received element counts before deciding whether the test or
the rendered page needs attention. Public logs may expire.

## Try it offline

From the repository root with Python 3.12, run the Action CLI on two bundled
examples. No package install, network, keys or Docker required.

```bash
python3 scripts/replay_ci_case.py
```

- **Historic Docker smoke step** — curl could not connect (exit 7). The cause
  stays **unknown**. Check service startup logs before the probe. The later
  green run is timeline context only and cannot prove a fix.
- **Synthetic typecheck** — TS2305 names two missing exports. Compare
  `ActiveBurnStreakSummary` with the exports of `./types` and
  `estimateRouteBurn` with those of `./scoring` at the failing revision.

The replay discards its temporary reports. To keep a Markdown report,
[triage a sanitized saved log](#triage-a-saved-log-without-a-server).

### Install the Actions Nurse skill

[All skills](https://mangeshraut712.github.io/mangeshs-merge-guide/) · [Example answers and privacy](skills/actions-nurse/references/examples.md) · [Historic CI evidence](docs/historic-ci-case-study.md)

Use **Actions Nurse** to investigate one red run. Use [Merge Guide](https://github.com/mangeshraut712/mangeshs-merge-guide) for the contribution workflow or [Codex Insights](https://github.com/mangeshraut712/codex-insights) to review recurring friction across sessions.

From this trusted checkout with Node.js 20+ and Python 3.12, try the demo and
preview the install. Neither command requires a registry or GitHub account.

```bash
node cli/actions-nurse.mjs demo
node cli/actions-nurse.mjs install --target codex --dry-run
```

To install for your user, run `node cli/actions-nurse.mjs install --target codex`.
Replace `codex` with `claude` or `cursor` for their skill directories.
Add `--scope project` for the current project or use `install --dest PATH`
for a new folder. Existing destinations are never overwritten.
For a manual installation, unzip the release ZIP and copy the complete `actions-nurse` folder into a new skill directory.

Start a fresh Codex session and try:

> $actions-nurse replay the offline examples. Which failure has a supported diagnosis?

For a real case, provide a sanitized excerpt or a public GitHub Actions run URL.
The skill asks for the smallest missing excerpt when anonymous lookup fails.
It never reruns a job. Remove secrets before sending anything to an assistant.

For a Python-only export, run `python3 scripts/package_skill.py ./dist/actions-nurse`.
Keep the entire generated directory together. Copying SKILL.md alone omits
the Rules CLI and fixtures.

## Hackathon prize / track evidence

The table is deliberately a map to reproducible repository evidence, not a
claim that an optional cloud service was contacted during an offline demo.

| Prize / track | What a judge can verify | Evidence in this repository |
|---|---|---|
| **Wildcard [Tinkerer]** | A failed GitHub Actions log becomes a reviewable diagnosis, then an enriched result with prior-memory recall, read-only evidence, and an activity ID. Rules-only mode remains usable without a Gemini key. | [Triage and sponsor orchestration](nurse.py), [white result panel](web/index.html), [offline smoke path](scripts/smoke_agentathon.sh), [90-second route](docs/demo-script.md) |
| **Meterless H-MEM** | The app recalls prior incidents before the optional model branch, remembers the completed diagnosis through named H-MEM services, and exposes Trust Ledger history. The smoke path asserts the installed engine source is `vendor/hmem`. | [H-MEM bridge](meterless/nurse-memory.ts), [install command](meterless/package.json), [service notes](docs/meterless.md), [smoke assertions](scripts/smoke_agentathon.sh) |
| **Zetaris** | Triage attaches read-only Lightning SQL evidence. The contract is explicit: a configured tenant can return `live`; the reproducible path returns a labeled `fixture`, never a simulated live result. | [read-only client](integrations/zetaris/client.py), [recorded fixtures](integrations/zetaris/fixtures), [integration guide](docs/zetaris.md), [fixture-mode smoke assertions](scripts/smoke_agentathon.sh) |

The paste-ready [Agentathon submission pack](docs/AGENTATHON-SUBMISSION.md)
matches this evidence map. Portal timing is recorded separately in
[docs/OPEN-AGENT-SUBMISSION.md](docs/OPEN-AGENT-SUBMISSION.md).

## Why

A red GitHub Actions run normally starts with a developer scrolling through thousands of lines of output. The first error is often familiar, but it is easy to miss, and the last time the team fixed the same kind of failure is usually harder to find than it should be.

Actions Nurse is a first-response tool, not an autonomous repair bot. It identifies a likely failing step, explains the evidence behind the diagnosis, suggests a human-reviewable next move, looks up relevant historic failures, and leaves an append-only trace of what it did. It never runs a proposed command or changes a repository.

## What it does

- Reads a failed Actions log, with an optional screenshot in the web UI.
- Keeps the original Gemma-first diagnosis path: Gemma 4 may propose a diagnosis; deterministic Rules independently classify known signatures and override a conflicting category.
- Works without a Gemini key. Rules-only mode is intentionally deterministic and drives the complete fixture demo.
- Uses **Meterless H-MEM** to remember prior triages and retrieve similar failures with provenance across runs; recalled IDs do not validate a repair or prove improved accuracy.
- Uses **Zetaris Lightning SQL** as an optional, read-only evidence source. With no credentials it returns clearly labeled local fixtures, so the demo remains reproducible and never pretends it contacted a cloud account.
- Writes safe execution metadata, not raw logs or credentials, to `demo/activity/trace.jsonl`.

The supported fixture set covers checkout authentication, disk full, TypeScript typecheck, Node OOM, and pytest assertion failures.

### Inspectable historic CI context

The [historic repository CI case study](docs/historic-ci-case-study.md) records
one public Docker Compose smoke failure, the same-commit Rules abstention, and a
later green CI result through immutable run and commit links. It is metadata
only: distinct from interactive fixture evidence and from the local Zetaris
synthetic-reference-row demo. It does not establish root cause or claim an
automatic change.

## Architecture at a glance

```mermaid
flowchart TD
    input[Failed Actions log / optional screenshot] --> rules[Rules baseline]
    rules --> recall[H-MEM recall<br/>when the engine is ready]
    recall --> gemma{Gemma enabled?}
    gemma -->|yes| proposal[Optional Gemma proposal]
    gemma -->|no| rulesResult[Rules result]
    proposal --> final[Final reviewable diagnosis<br/>Rules checks known categories]
    rulesResult --> final
    final --> remember[H-MEM remember<br/>when the engine is ready]
    remember --> zetaris[Zetaris read-only evidence<br/>live or labeled fixture]
    zetaris --> activity[Append-only safe activity trace]
    activity --> response[Enriched triage response]
```

Rules validate a known failure category only; they do not prove every sentence in a model explanation. If Gemma is enabled, it receives at most 12,000 log characters and an optional image up to 5 MiB. Sponsor availability states are returned as evidence, never promoted into a root cause.

## How to run

### Prerequisites

Use Python 3.12, Node.js 22 with npm, Git, and curl. Initial installation needs internet access for Python/npm dependencies and the Meterless H-MEM reference engine. The Rules + H-MEM + Zetaris-fixture demo runs without cloud API keys after setup.

## Prior work and event-specific additions

Actions Nurse was first committed on 25 October 2026 for Hack Day Pune. This Open Agent Hackathon entry reuses that earlier entry's FastAPI app, Rules/Gemma text and screenshot triage, category validator, web interface, composite GitHub Action, Docker baseline, and five CI-log fixtures. It is not an entirely new project built solely for this event.

The Open Agent Hackathon additions landed on 26 October 2026: the Zetaris read-only REST evidence client and explicitly labeled fixtures; the Meterless H-MEM bridge for mining, retrieval, provenance and preview-only maintenance; sanitized activity traces and recorded demo I/O; the sponsor smoke test; and refreshed demo documentation and interface styling. Compare the prior-entry baseline `7773b290352839110b2ac899c444da83376b56e1` with the sponsor integration commit `ffdb4c5ab91c5e43ba16d0568270b90897ddd5d3`.

The current source does not implement an NVIDIA-specific integration. Gemma is a Google model accessed through the Gemini API; it is not evidence of NVIDIA technology use. Development-tool usage, including Cursor if used, must be confirmed by the author before submission.

## Local installation

### 1. Python app

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
```

### 2. Install the real H-MEM engine

The engine is intentionally vendored at setup time, rather than committed. This gives a fresh clone the same repeatable installation path judges use.

```bash
cd meterless
npm ci
npm run setup
npm run memory -- seed
cd ..
```

`npm run setup` vendors Meterless H-MEM under `vendor/hmem/`; it is gitignored. The memory CLI prints `engine source: vendor/hmem` (or the same value in its JSON output) when the real engine has loaded. See [the Meterless integration notes](docs/meterless.md).

To demonstrate a clean provenance chain rather than a pre-seeded recall, run:

```bash
bash scripts/demo_hmem_two_pass.sh
```

It uses a temporary H-MEM store: pass one records a Rules-only triage and pass two must recall the same ID. It reports `setup_required` without simulating a result when the local vendor source has not been installed.

### 3. Optional Zetaris credentials

The default is fixture mode. To use a real Zetaris Cloud/Hackathon organization, copy `.env.example` to the ignored `.env.local` and fill only these values:

```dotenv
ZETARIS_REST_URL=https://your-tenant/api/v1.0
ZETARIS_ORG_ID=your-org-id
ZETARIS_API_KEY=your-api-key
```

The client only issues read-only verification/evidence queries (`SELECT 1`, `SHOW LIGHTNING DATABASES`, and the configured evidence query). Direct remote REST requires HTTPS; loopback local evaluation may use HTTP. It falls back to labeled fixture responses if credentials are absent or an authentication request fails. Details and troubleshooting are in [docs/zetaris.md](docs/zetaris.md).

For an already-running local Zetaris evaluation stack, no new API token is
needed. Seed the clearly labeled synthetic demo corpus once, then launch the
loopback-only app runner without copying platform credentials into this repo:

```bash
ZETARIS_PLATFORM_DIR=/path/to/zetaris-platform \
  bash scripts/seed_local_zetaris_demo.sh --apply
ZETARIS_PLATFORM_DIR=/path/to/zetaris-platform \
  NURSE_RULES_ONLY=true bash scripts/run_local_zetaris_demo.sh
```

This uses real local Zetaris queries, but the four demo rows are newly authored
synthetic data and responses explicitly report `provenance: synthetic-local-demo`.
The seed tool owns only its uniquely named demo schema/table, verifies the
canonical four-row corpus before labelling it synthetic, and refuses to replace
mismatched local data.

For the fixture/offline Docker Compose path, no local environment file is
needed. The default published app port is loopback-only:

```bash
docker compose up --build
```

After copying and filling `.env.local` for an optional direct-REST Zetaris or
Gemini configuration, pass it explicitly so only declared runtime values are
interpolated into the container:

```bash
docker compose --env-file .env.local up --build
```

### 4. Start it

For the guaranteed offline path:

```bash
ZETARIS_FIXTURE_MODE=1 NURSE_RULES_ONLY=true uvicorn nurse:app --host 127.0.0.1 --port 8787
```

For the optional Gemma path, set `GEMINI_API_KEY` (or `GOOGLE_API_KEY`) and leave Rules-only mode off:

```bash
GEMINI_API_KEY=your-key NURSE_RULES_ONLY=false uvicorn nurse:app --host 127.0.0.1 --port 8787
```

Open <http://127.0.0.1:8787>. The browser includes the five fixtures and a bundled red-Action screenshot. The core endpoints remain `/api/health`, `/api/triage`, `/api/triage-image`, `/api/compare`, and `/api/compare-image`; sponsor integration endpoints expose memory, Zetaris preflight, and the latest activity trace without changing the original routes.

- `GET /api/zetaris/preflight` runs direct-REST `SELECT 1` plus `SHOW LIGHTNING DATABASES`; local-session mode uses two `SELECT` probes because its UI proxy accepts `SELECT` only.
- `POST /api/memory/seed`, `/api/memory/ask`, and `/api/memory/remember` expose the real H-MEM bridge; `GET /api/memory/audit/{id}` returns its Trust Ledger history.
- `GET /api/activity/latest` returns the recent sanitized JSONL events.

## Run the green demo path

After the H-MEM setup, run the Agentathon smoke path from the repository root:

```bash
ZETARIS_FIXTURE_MODE=1 NURSE_RULES_ONLY=true bash scripts/smoke_agentathon.sh
```

With no argument, the script starts an isolated Rules-only server on port `8791`; pass an existing base URL as its first argument to reuse another local server. It triages `fixtures/npm-typecheck.txt` end to end, checks the real H-MEM seed/ask path, runs a Zetaris preflight (explicit fixture mode is a passing outcome), and verifies that the append-only activity trace grew. The script does not require a Gemini key or Zetaris credentials.

When the smoke path starts its own server, it writes the activity trace into
temporary state rather than modifying the committed sanitized example at
`demo/activity/trace.jsonl`. When given an existing base URL, it verifies the
HTTP response but intentionally does not inspect that server's local trace.

## Verify a checkout

From the repository root, the fast local checks are:

```bash
python3 -m unittest discover -s tests -v
node --check web/app.js
docker compose config --quiet
ZETARIS_FIXTURE_MODE=1 NURSE_RULES_ONLY=true bash scripts/smoke_agentathon.sh
```

The sponsor smoke command requires the documented Meterless setup, starts only
a temporary loopback server when no base URL is supplied, and leaves tracked
demo artifacts unchanged.

CI goes further: it builds the Docker Compose deployment and, against the
container on port `8787`, runs `bash scripts/smoke.sh` (the original routes,
including `/api/compare-image`), then `bash scripts/smoke_agentathon.sh
http://127.0.0.1:8787` in reuse mode, then direct `/api/memory/seed` and
`/api/memory/ask` checks. To reproduce that locally, start Compose in Rules-only mode:

```bash
NURSE_RULES_ONLY=true docker compose up -d --build
bash scripts/smoke.sh
bash scripts/smoke_agentathon.sh http://127.0.0.1:8787
```

`npm run memory -- seed` in the install steps is an optional check that the vendored
engine loads. The smoke path doesn't need it, because `scripts/smoke_agentathon.sh`
seeds its own temporary store (`NURSE_HMEM_DIR`).

Committed, sanitized examples live in:

- [`demo/io/`](demo/io/) — input descriptor, enriched triage response, and memory recall.
- [`demo/activity/trace.jsonl`](demo/activity/trace.jsonl) — an append-only sample trace with hashes and modes only.

## 90-second demo

The complete presenter script is in [docs/demo-script.md](docs/demo-script.md). The short version:

1. Show the failed TypeScript fixture and run Rules-only triage.
2. Point out the likely root cause and the Zetaris evidence field; in an offline demo it is honestly labeled `fixture`.
3. Run the fresh-store two-pass H-MEM proof and show the linked prior-triage provenance IDs.
4. Open the activity trace to show the received-input hash, Rules hit, sponsor modes, and final engine.

That sequence is reliable without cloud credentials. If valid credentials are available, repeat the preflight to show `live` Zetaris mode; the application does not change its read-only contract.

## Sponsor technology

### Meterless H-MEM

This is a real H-MEM wiring, not a memory-shaped JSON stub. The `meterless/` bridge uses the named services judges expect:

- `MemoryMiningService` through `hmem.mine()` when a nurse triage is remembered;
- `MemoryRetrievalService` through `hmem.query()` before the diagnosis is returned;
- `TrustLedgerService` through `hmem.ledger.history()` for provenance/audit; and
- `SleepCycleService` through `hmem.sleep.preview()` for safe, preview-first maintenance.

H-MEM persists local state under the ignored memory directory. It records and retrieves prior triages; the IDs are provenance rather than proof that a repair worked. The running app degrades safely if the engine has not been installed, and explains that state rather than manufacturing a recall.

### Zetaris

The small Python client reads `.env` followed by `.env.local`, then sends read-only Lightning SQL over Zetaris REST with a request ID. Direct remote REST requires HTTPS and ignores ambient proxy settings; a separate local-session provider is restricted to loopback and obtains a short-lived UI session per query without creating an API token. `preflight()` runs `SELECT 1` and `SHOW LIGHTNING DATABASES` through direct REST, or two validated `SELECT` probes through local UI, and returns no raw upstream rows. Triage attaches a narrowly scoped evidence query. Fixture mode has the identical response shape and carries `mode: "fixture"` so a judge can distinguish a fixture from real local or cloud data. The local demo reports `provenance: synthetic-local-demo` only for its owned, validated corpus rather than claiming synthetic rows are CI history.

### Gemma 4 and Rules

Gemma remains the core explanatory layer when a key is configured. Rules remain the safety and reproducibility layer: they classify familiar CI signatures locally, offer bounded commands for human review, and retain the final say when a known category conflicts with the model proposal.

## GitHub Action

The reusable composite Action in [`action/action.yml`](action/action.yml) can consume a local failed-log file or retrieve failed-job output for a `workflow_run`, then write a Markdown report and GitHub job summary. It reports a diagnosis only; it does not retry workflows, execute suggested fixes, or modify a repository. Its original Rules/Gemma behavior is intentionally preserved for use in CI.

### Triage a saved log without a server

From a fresh checkout, try the same CLI the GitHub Action uses. This example
requires only Python 3.12; no model key, Docker, or dependency install is needed.

```bash
report="$(mktemp -d)/nurse-report.md"
NURSE_RULES_ONLY=1 NURSE_LOG_PATH=fixtures/npm-typecheck.txt NURSE_OUTPUT="$report" \
  python3 action/nurse_cli.py
cat "$report"
```

Expect a Markdown report with the `rules` engine and a TypeScript typecheck
diagnosis. Replace `fixtures/npm-typecheck.txt` with a saved local log to
diagnose your own run. Suggested commands are printed for review, not executed.

## Privacy and operational boundaries

- No Zetaris or Gemini secret belongs in git. `.env.local` is ignored.
- The activity trace records safe metadata such as hashes, timestamps, modes, and memory IDs; it does not record raw input logs, API keys, or authorization headers.
- A failed live Zetaris authentication request becomes an explicit fixture-mode result so the app stays useful offline.
- Suggested commands are display-only. Review them before running anything.

## Project map

```text
nurse.py                 FastAPI app, Rules, Gemma validation, enrichment hooks
integrations/zetaris/    read-only REST client and reproducible response fixtures
meterless/               H-MEM CLI bridge, seed data, and setup script
demo/activity/           append-only execution traces
demo/io/                 recorded fixture input/output for the demo
demo/real-ci/            sanitized historic repository CI metadata
docs/zetaris.md          Zetaris credential and fixture-mode guide
docs/meterless.md        Meterless H-MEM setup and provenance boundaries
docs/local-live-capture.md  Optional local Zetaris live-proof route
docs/demo-script.md      90-second judge route
docs/AGENTATHON-SUBMISSION.md  Paste-ready Wildcard / sponsor blurbs
docs/OPEN-AGENT-SUBMISSION.md  HackOS submission stamp
docs/historic-ci-case-study.md  Historic CI evidence boundary and timeline
docs/README.md           Current and historical documentation map
```

MIT licensed. Built for the Open Agent Hackathon 2026 Wildcard [Tinkerer] track.

[Repository guide](https://github.com/mangeshraut712/actions-nurse/blob/main/REPOSITORY_GUIDE.md) · [Contributing](CONTRIBUTING.md) · [Agent instructions](https://github.com/mangeshraut712/actions-nurse/blob/main/AGENTS.md)
