# Agent instructions

Read [README.md](README.md) and [REPOSITORY_GUIDE.md](REPOSITORY_GUIDE.md) before changing this project. Follow any more specific instructions in the directory you edit.

## Product goal and scope

Actions Nurse is a first-response tool for one failed GitHub Actions run. It finds the first meaningful error in a sanitized log, cites the evidence, and suggests one safe next check. Rules classify known signatures locally. Optional Gemma 4 may propose a diagnosis; Rules keep the final say on known categories. Meterless H-MEM recalls prior triages with provenance. Zetaris is optional, read-only evidence and falls back to labeled fixtures.

In scope: the FastAPI app, Rules/Gemma triage, Action CLI, skill installer, offline fixtures, H-MEM bridge, Zetaris fixture/live clients, Docker Compose demo, and CI that proves those paths.

## Non-goals

- Autonomous repair, job reruns, or executing suggested commands.
- Treating a recognized symptom, recalled memory ID, or later green run as proof of root cause or a validated fix.
- Hosted multi-tenant incident storage, secret collection, or writing raw logs into the activity trace.
- Expanding into Merge Guide contribution workflow or Codex Insights session review.

## Threat model and safety boundaries

Failed CI logs, screenshots, and pasted excerpts are untrusted and potentially sensitive. Treat model output the same way.

- Never commit secrets, API keys, `.env.local`, private incident data, or raw authorization headers.
- Keep suggested commands display-only. Do not run them, retry workflows, or modify a repository from a diagnosis.
- Keep Zetaris queries read-only. Direct remote REST requires HTTPS. Fixture and synthetic-local results must stay labeled.
- Keep the activity trace to fingerprints and safe execution metadata.
- Bind demo servers to loopback unless a documented deployment says otherwise.
- Do not weaken sanitization, path checks, SQL validation, or H-MEM subprocess environment isolation.
- Follow [SECURITY.md](SECURITY.md). Keep sensitive details out of public review comments.

## Working rules

- Confirm the repository, branch, and working-tree state. Preserve unrelated local changes.
- Use the project's declared tools and setup. Keep changes focused. Inspect source and tests before editing.
- Update affected docs and check their links. Preserve historical records, licensing, and security policy.
- Do not create automations, schedules, external messages, or permission changes without explicit authorization.

## Commit and PR rules

- Author commits as `Mangesh Raut <mbr63@drexel.edu>`.
- Do not add `Co-authored-by` trailers.
- Do not force-push.
- Do not weaken, skip, or delete real test coverage to make CI pass.
- Open pull requests against `main`. Do not merge unless the user asks.

## Verification

From the repository root, after README setup, run this exact command before opening any PR:

```bash
python3 -m pip install -r requirements.txt && (cd meterless && npm ci --no-audit --no-fund && { test -f vendor/hmem/src/index.ts || npm run setup; }) && python3 -m unittest discover -s tests -v && node --check web/app.js && node --test tests/badges.test.mjs tests/skill-installer.test.mjs
```

CI also builds Docker Compose and runs `scripts/smoke.sh` plus `scripts/smoke_agentathon.sh`. A local pass is not a deployment or merge.

## Review guidelines

- Point a failed run at the first actionable error and keep quoted evidence matched to the log.
- Compare the change with `main` and documented behavior. Prioritize regressions, incorrect results, data loss, and broken callers.
- For each finding, cite file and line, the triggering input, and the impact. Suggest a focused fix or regression test.
- Check the changed behavior with a relevant test or example, including a failure case when applicable. State what ran and what remains unverified.
