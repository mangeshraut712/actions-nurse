# Two examples from the offline replay

Try `$actions-nurse replay the two offline examples and explain what we can verify.`

## A compiler error with a specific check

- **Run and step** — Synthetic fixture, `npm run typecheck`.
- **Observed failure** — TypeScript could not resolve two named exports.
- **Evidence** — `fixtures/npm-typecheck.txt` lines 5–6 report TS2305 for `ActiveBurnStreakSummary` and `estimateRouteBurn`. Line 7 records exit code 2.
- **Diagnosis** — Supported for missing exports. The log does not establish which change introduced the mismatch.
- **Next check** — The change author should compare both imports with the named exports of `./types` and `./scoring` at the failing revision.

## A connection failure with an unknown cause

- **Run and step** — [40328653045](https://github.com/mangeshraut712/actions-nurse/actions/runs/40328653045), commit `8616b672`, Docker Compose smoke step in `verify`.
- **Observed failure** — The health probe could not connect.
- **Evidence** — The saved record `demo/real-ci/historic-docker-smoke-incident.json` contains `curl: (7) Failed to connect`. The [job annotation](https://github.com/mangeshraut712/actions-nurse/actions/runs/40328653045/job/121591898621) reports exit code 7.
- **Diagnosis** — Unknown. The later green run cannot explain the failure.
- **Next check** — The run owner should inspect the service startup log immediately before the probe.

For a URL-only request, cite only what anonymous access actually returned. If the logs are unavailable, ask for the sanitized step heading and first error with one line on either side.

## Privacy

The bundled Python demo runs locally without credentials. Text supplied to a coding assistant is subject to that assistant's data settings. Remove tokens, customer data and private URLs before sharing anything. Use a public run link only when you want a GitHub lookup.
