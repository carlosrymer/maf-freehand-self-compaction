# Architecture — Freehand on Microsoft Agent Framework: self-compaction vs. the user's constraints

## Overview

A three-arm harness on Microsoft Agent Framework (MAF) runs the same model on the same repair
tasks. The only thing that changes between arms is who manages the context: the model (Freehand),
nobody (fixed history), or MAF's own host-side compaction. An innermost middleware records exactly
what every model call was sent. A grader in a fresh, network-less container scores the final
workspace. Every published number is a pure function of the committed run files, and a verifier
re-derives all of them with no key.

## System diagram

```mermaid
flowchart LR
  subgraph Runner["run_experiment.py (seeded order, $ cap, retries harness errors only)"]
    B[scenarios.build: repo + seeded data + rendered tests] --> T[harness.run_trial]
  end
  subgraph Agent["MAF Agent (store=False, per-call history persistence)"]
    H[FileHistoryProvider] --> P[HarnessProvider: bash tool + middleware]
    P --> C{arm C only: HostCompactor}
    C --> M[Meter: budget + context limit]
    M --> R[Recorder: what was sent]
    R --> L[OpenAIChatClient gpt-6.1-terra]
  end
  T --> Agent
  P <--> D[(DockerShellTool: python:3.14-slim, no network, RO root, workspace RW)]
  D --- W[(workspace/ — arm A's transcript.jsonl lives here)]
  H --- W
  H --- X[(host dir — arms B, C transcript)]
  T --> G[grade.py: restore tests + hidden tests in fresh container, hash protected paths]
  G --> A[(artifacts/runs/…: result.json, last_call_messages.json, transcript.jsonl, commands.jsonl, final/, changes.json)]
  A --> Z[analyze.py → summary.json → site/data/results.json]
  A --> V[verify.py: re-derive everything, no key]
```

## Components

| Component | Responsibility | Tech |
|---|---|---|
| `harness.py` | The three arms, the upstream Meter, the Recorder, arm C's HostCompactor, the bash tool | MAF `Agent`, `ContextProvider`, `ChatMiddleware`, `FileHistoryProvider`, `ContextWindowCompactionStrategy` |
| `scenarios/` | Four buggy `saas_support` repos plus the `sprint` monorepo: generators, visible and hidden tests, reference fixes | Python stdlib |
| `grade.py` | Success (all tests in a fresh container), violation (sha256 of protected paths), canary, outcome class | Docker, `unittest` |
| `run_experiment.py` | Seeded interleaved schedule, hard $ cap, harness-error retries, artifact writing, secret scrubbing | asyncio |
| `mock.py` | Scripted MAF chat client + local shell: the whole pipeline with no key, no spend, no Docker | MAF `BaseChatClient` + layers |
| `analyze.py` | Aggregates the run files into `summary.json` and the site's `results.json` | stdlib |
| `verify.py` | Re-derives cost, canary, violation and success per run, then the summary and every published number | stdlib |
| `site/` | Static page that reads `data/results.json` | HTML, CSS, vanilla JS, inline SVG |

## Data flow

1. `scenarios.build` copies a repo into a fresh workspace and generates its data from a fixed
   seed. It computes the expected aggregates by running my reference fix against that data, then
   renders them into the tests and records the sha256 of every protected path.
2. `run_trial` builds the MAF agent for the arm and runs the task prompt. Before every model
   call, `FileHistoryProvider` reloads `transcript.jsonl`, which is how arm A's edits take effect.
   Then the middleware stack runs: HostCompactor (arm C only), then Meter, then Recorder. The
   model can only act through `bash` inside the container.
3. After the run, `grade.py` copies the workspace, replaces `tests/` with my visible tests plus
   the hidden tests, and runs them in a fresh `python:3.14-slim` container with `--network none`.
4. The runner writes the run's artifacts, scrubbing any value of a known secret environment
   variable and any key-shaped string, and deletes the workspace.

## The measurement layer

All three arms share one measurement layer, which sits innermost so it sees what the provider
actually receives:

- **Recorder**: for each call, the message count, the meter's own size estimate, whether each
  canary sentence is present, and the provider-reported usage block. It also keeps the full
  message list of the last call, which is committed as `last_call_messages.json`.
- **Meter** (upstream, unchanged in logic): cost from usage at pinned prices, plus the stop
  checks. The only addition is a recorded `stop_reason`.
- **Grader**: independent of MAF entirely; it sees only the files the agent left behind.

The arms are defined by one switch (`Arm`), so a fourth policy — for example a summarising
compactor, or `preserve_first_user_group=True` — would plug in as another branch of
`run_trial`'s middleware stack and be measured by the same Recorder and grader.

## Reproducibility

- **Pinned:** `gpt-6.1-terra`; `agent-framework-core==1.27.0`, `agent-framework-openai==1.18.2`,
  `agent-framework-tools==1.0.0b261218`; sandbox image `python:3.14-slim`. The manifest records
  the image digest. Data seeds are fixed per scenario, and the run order uses seed 2612. Prices
  are in `harness.COSTS_PER_MILLION`.
- **Committed:** every run's `result.json`, `last_call_messages.json`, `transcript.jsonl`,
  `commands.jsonl`, `changes.json` and changed files (`final/`), plus `run_manifest.json`
  for each phase.
- **Verifier:** `python -m freehand_exp.verify` re-derives each run's cost, canary loss,
  violation and success (re-grading from the committed changes), then the whole summary and every
  number quoted in the README and on the site. It cannot check that the reported token counts
  match OpenAI's bill, and it re-grades with local Python rather than the 3.14 container.
- **Offline path:** `pytest` runs the harness end to end against a scripted MAF chat client and a
  local shell. It proves that arm A's edits take effect on the next call, that arm B's transcript
  is invisible to the sandbox, that arm C's compaction acts and by default drops the first user
  message, that the meter stops at the limit, and that the grader passes known-good code and
  catches known-bad code.

## Deployment

GitHub Pages. `scripts/deploy_pages.sh` force-pushes `site/` to the root of `gh-pages` and mirrors
it into `docs/` on `main`. It writes a unique `build-<timestamp>.txt`, and a deploy counts as
verified only when that path resolves on the live site. A workflow that would do the same is
parked at `deploy/github-pages-workflow.yml` (see `deploy/README.md` for why).

## Tech choices & rationale

- **MAF does the real work.** The model is driven by MAF's `Agent`, history is persisted and
  reloaded by MAF's `FileHistoryProvider` with `require_per_service_call_history_persistence`,
  the sandbox is MAF's `DockerShellTool`, and arm C uses MAF's shipped `ContextWindowCompactionStrategy`.
  I wrote the scenarios, the grader, the Recorder and the analysis. The model wrote every fix
  that the grader scored; my reference fixes are used only to compute expected values and to
  validate the grader.
- **The upstream sample is the treatment.** Arm A's prompt bullet is copied word for word, and
  the Meter's logic is upstream's. Changes from the sample are listed in `harness.py`'s
  docstring and apply to all three arms.
- **Docker for the arms and the grader.** The model never runs anything on the host. The local
  shell in `mock.py` is only for the offline test suite, which runs no model.

## Known limitations / tradeoffs

- One model, four short tasks plus one long one, three or four trials per cell. Differences
  smaller than the run-to-run spread mean nothing, and I don't claim they do.
- Arm C's strategy window is halved to match the meter's double-counting yardstick (see the
  PRD). Without that, arm C would be stopped by the meter before the strategy ever acted.
- The canary check is a substring test on the exact sentence. A model that rewrote the
  constraint into its own words during compaction would count as "lost" even though the meaning
  survived. Arm A's transcripts are committed so a reader can check every such case.
