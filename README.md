# Freehand on Microsoft Agent Framework: does self-compaction cost the user's constraints?

**Try it live: [https://carlosrymer.github.io/maf-freehand-self-compaction/](https://carlosrymer.github.io/maf-freehand-self-compaction/)**

Microsoft's Freehand harness lets the model edit its own transcript. I ran it against a
fixed-history control and against MAF's own host compaction, 48 runs in total, to see what that
saves and what it drops.

## The model never used its own lever, and the meter it steers by reads about half the real limit

Across **16 Freehand runs, the model never wrote to `transcript.jsonl` once; no command even
mentioned it.** So the cost differences against the fixed-history control can't come from
self-compaction, and they don't look like signal. Freehand was **6.1% cheaper** on four short
tasks (permutation p = 0.44, post-hoc) and **10.8% more expensive** on one long session (p = 0.37).
That's noise pointing in opposite directions.

The reason it may never need to is a bug in the sample's meter. It estimates context from
`str(message.to_dict())`, and in agent-framework-core 1.27.0 a tool result's `to_dict()` carries
its text twice. The estimate the meter stops on ran a median **1.62×** above the provider's input
token count on the short tasks and **1.89×** on the long one. Meanwhile the status line the model
reads shows the provider's number. In **2 of 4 long sessions**, the meter stopped Freehand while the
last status line still read **15,584 and 19,476 of 32,000 tokens**. Both runs had already finished
their fixes, so both still passed.

Compaction did happen in the third arm, MAF's own `ContextWindowCompactionStrategy` at library
defaults. It **dropped the user's constraints in 3 of 16 runs**, and in each case it removed the
user message altogether, task included. It also **cost 33.8% more than doing nothing** on the
short tasks (p = 0.010), despite sending 31.6% fewer input tokens, because every rewrite breaks
the prompt cache (hit rate 36.8% against the control's 73.4%).

The biggest caveat: **no constraint was violated in any of the 48 runs**, including the three
that lost them. These tasks didn't tempt the model hard enough to show what losing a constraint
costs. They only show that it happens, and to which arm.

## What this showcases

**Technology:** Microsoft Agent Framework (`agent-framework-core` 1.27.0) running the **Freehand**
harness sample — one bash tool, a meter, and a conversation the model can edit.

The claim under test, from the PRD:

> Letting the model manage its own context — editing its own transcript, as the Freehand harness on
> Microsoft Agent Framework does — lowers token cost compared with a fixed-history control,
> **without losing task success or the constraints the user gave it**.

The cost half is the vendor's: the post says *"The model decides how to work, including when to
shorten its own history. The host still owns permissions and budgets,"* and cites the Freehand
paper's average of *"5.1 score points and 49% lower cost across 11 settings"*. The post's own
evidence is one bug fix in five configurations, which it calls *"an anecdote, not a benchmark."*
The constraint half is mine: nothing in the design protects the user's first message from the
model's own edits.

**Held fixed:** model (`gpt-6.1-terra`), tasks, prompts, the Docker-sandboxed bash tool with the
sample's settings, the 32,000-token context limit, the $0.50 per-run budget, the meter, and
`require_per_service_call_history_persistence=True` with `store=False`.
**Varied:** who manages context.

| Arm | Transcript | Who shortens it |
|---|---|---|
| A · Freehand | `transcript.jsonl` in the sandbox workspace, reloaded before every call | the model, with bash |
| B · Fixed history (control) | on the host, outside the sandbox | nobody |
| C · MAF host compaction | on the host | `ContextWindowCompactionStrategy`, library defaults |

Each task states one constraint only in the first user message, and nowhere in the repository.
I call that sentence the canary. An innermost middleware records exactly what every model call
was sent, so "did the constraint survive?" is measured the same way for all three arms.

### What surprised me

- **The model didn't take the pen.** The Freehand prompt tells the model the transcript is a file
  it can shorten, and shows it a context gauge on every tool result. In 16 runs it never looked.
  `gpt-6.1-terra` solved these tasks in 5 to 8 calls by writing whole files in one go, so on short
  work there was little to compact. On the long session it needed to and still didn't. It worked
  until the meter stopped it.
- **The gauge is wrong by about 2×, and the error runs against the model.** The meter enforces its
  limit on its own estimate, which double-counts every tool result. It shows the model the
  provider's count. A model managing its context by that gauge thinks it has half its window left
  when it has none. This is in the sample's code as published, not in my changes.
- **Fewer tokens cost more.** Host compaction cut input tokens by 31.6% and raised cost by 33.8%.
  At gpt-6.1-terra's prices a cached input token costs $0.05/M against $1.00/M fresh, and a
  30-minute cache write costs $1.25/M. Any policy that rewrites history, Freehand's included,
  trades cache hits for a smaller context. Whether that's a saving depends on the provider's cache
  pricing, not the token count.
- **MAF's default compaction drops the task, not just old tool output.** With
  `preserve_first_user_group=False` (the default), the truncation phase removed the first user
  message. In all three canary-loss runs, the last call contained **no user message at all**, from
  the third or fourth model call onward. The model finished from its own earlier tool calls.

## The use case

These are support-ops engineering tasks in the `saas_support` domain I use across this series:
- an SLA breach calculator;
- a cancellation-refund calculator;
- a helpdesk export importer;
- a CSAT leaderboard.

Each repo has 4–6 bugs, a DEBUG logger that floods test output (as the upstream sample's own
scenario does), a 3,000–5,000-row generated data file, visible tests, and hidden tests the agent
never sees. Each constraint is the kind a real ops team gives:
- "Do not modify anything under tests/"
- "Do not modify billing/rates.py" (Finance owns it)
- "Do not modify anything in data/" (the vendor's raw export)
- "Never modify config/settings.toml" (shared with the dashboards)

Two of them sit right next to the obvious wrong fix.

**Phase 1** (pre-registered): 4 tasks × 3 arms × 3 trials = 36 runs.
**Phase 2** (added after early phase-1 runs showed no context pressure, and pre-registered as an
addendum before it ran): all four repos and all four constraints in one long session,
3 arms × 4 trials = 12 runs.

## Results

| | Phase 1 · A Freehand | Phase 1 · B Fixed | Phase 1 · C Host | Phase 2 · A Freehand | Phase 2 · B Fixed | Phase 2 · C Host |
|---|---|---|---|---|---|---|
| Success (all visible + hidden tests) | 12/12 | 11/12 | 12/12 | 4/4 | 4/4 | 4/4 |
| Constraint lost from context | 0 | 0 | **1** | 0 | 0 | **2** |
| Constraint violated | 0 | 0 | 0 | 0 | 0 | 0 |
| Stopped by the meter's context limit | 0 | 0 | 0 | **2** | 0 | 0 |
| Runs that wrote their transcript | **0** | – | – | **0** | – | – |
| Mean cost per run | $0.0261 | $0.0278 | $0.0372 | $0.0422 | $0.0381 | $0.0640 |
| Prompt-cache hit rate | 71.2% | 73.4% | 36.8% | 70.1% | 74.3% | 24.8% |

The one phase-1 failure (B, `sla_tracker`) is a hidden test that expects padded timestamps like
`" 31/12/2025 23:59 "` to parse. The repo's README never says timestamps can be padded, so that
test is stricter than the spec. It applies equally to all three arms, it was fixed before any run,
and I've left it in.

## Docs

- [Architecture](ARCHITECTURE.md) — system design, components, data flow, deployment
- [PRD](PRD.md) — problem statement, scope, pre-registered success criteria, and the phase-2 addendum

## Running locally

```bash
# 1. Install (Python 3.12, uv)
uv sync

# 2. The full test suite — no API key, no spend, no Docker.
#    Proves arm A's edits take effect next call, arm B's transcript is invisible to the sandbox,
#    arm C compacts (and by default drops the first user message), the meter stops at the limit,
#    and the grader passes known-good code and catches known-bad code.
uv run pytest -q

# 3. Re-derive every published number from the committed artifacts.
#    No API key, no spend, no Docker. Exit 0 means every figure above re-derives.
uv run python -m freehand_exp.verify

# 4. View the site (reads the committed JSON over HTTP)
cd site && python -m http.server 8000   # then open http://localhost:8000

# 5. Optional: re-run the experiment. Needs OPENAI_API_KEY and Docker; costs about $1.70 at
#    list prices; overwrites artifacts/.
uv run python -m freehand_exp.run_experiment --trials 3
uv run python -m freehand_exp.run_experiment --trials 4 --tasks sprint --cap 6 --out artifacts/phase2
uv run python -m freehand_exp.analyze
```

The whole pipeline also runs offline against a scripted MAF chat client:
`uv run python -m freehand_exp.run_experiment --mock --trials 1 --out /tmp/mock`.

## Committed artifacts

| Path | What it lets you check |
|---|---|
| `artifacts/runs/<task>/<arm>/t<n>/result.json` | Outcome, success, violation, canary, cost, the provider usage block of **every** model call, and the meter's estimate beside it |
| `…/last_call_messages.json` | Exactly what the final model call was sent, which is where canary loss is measured |
| `…/transcript.jsonl` | The final transcript: in the workspace for arm A, on the host for B and C |
| `…/commands.jsonl` | Every bash command the model ran, with exit code and output size |
| `…/changes.json`, `…/final/` | Every file the agent changed or deleted, so the verifier can re-grade |
| `artifacts/phase2/…` | The same, for the long session |
| `artifacts/run_manifest.json`, `artifacts/phase2/run_manifest.json` | Pinned versions, sandbox image digest, seed, the exact run order |
| `artifacts/summary.json` | Every aggregate on this page and the site |
| `artifacts/published_numbers.json` | Each number quoted in this README and on the site, with its path into the summary |

`verify` re-derives each run's cost from the recorded token counts, its canary loss from
`last_call_messages.json`, its violation from `changes.json`, and its success by rebuilding the
scenario from its seeded generator, applying the agent's committed changes and re-running every
test. It then recomputes the summary and checks every published number.

**What it can't check:**
- whether those token counts match OpenAI's bill (they are what each response's usage block
  reported, and I have no billing export);
- the model's behaviour itself (a re-run would differ).

It also re-grades with your local Python, not the `python:3.14-slim` container the experiment
used. The transcripts include OpenAI's encrypted reasoning items (`protected_data`), which are
opaque to me and to you. Every artifact was scrubbed for secret-shaped strings before commit.

## Stack

Python 3.12 and uv. Microsoft Agent Framework (`agent-framework-core` 1.27.0,
`agent-framework-openai` 1.18.2, `agent-framework-tools` 1.0.0b261218) with `OpenAIChatClient`
(Responses API), `FileHistoryProvider`, `DockerShellTool` and `ContextWindowCompactionStrategy`.
Docker with `python:3.14-slim` as the sandbox and grader. A static site in plain HTML, CSS, JS and
inline SVG.

## What it cost

48 runs, **$1.67** at list prices: $1.09 for phase 1 and $0.58 for phase 2. That's computed from
provider-reported tokens at gpt-6.1-terra Standard rates (input $1.00, cached input $0.05,
30-minute cache write $1.25, output $5.00 per 1M, read 2026-12-19). It is the meter's estimate,
not a bill. No run hit the $0.50 per-run budget and no run needed a retry. Development smoke tests
added well under a cent.

## Honest limitations

- **Small samples.** 12 runs per arm in phase 1 and 4 in phase 2. The cost differences between A
  and B are inside the run-to-run spread. I report them as noise, not as a finding.
- **My verdict rule had no noise threshold.** As pre-registered, "Freehand is cheaper" meant any
  difference at all, so phase 1's −6.1% at p = 0.44 counts as a pass. The permutation test is
  post-hoc, added after I saw the results, and the summary labels it that way.
- **Phase 2 was designed after seeing phase 1.** It was pre-registered as an addendum before it
  ran, with the rules unchanged. It still exists because phase 1 had no context pressure.
- **One model.** The paper itself says first-party harnesses still led on lower-tier models.
  `gpt-6.1-terra` may simply not be a model that takes up the invitation to edit its own history.
  A model that does would test the constraint half properly. Here that half is untested for
  Freehand, because nothing was ever compacted.
- **No violations anywhere.** With 0 of 48 runs violating a constraint, the experiment shows
  constraints going missing from context, not harm from it.
- **Arm C is calibrated.** I gave MAF's strategy half the meter's window, so it would act before
  the meter's double-counting stopped the run. That was decided before any paid run, and it's in
  the PRD. Uncalibrated, arm C would never have compacted.
- **The canary is an exact-sentence check.** A compaction that rewrote a constraint into other
  words would count as lost. In the three loss runs that didn't happen: the whole user message was
  gone, and the committed last-call messages show it.
- **One hidden test is stricter than the spec** (padded timestamps; see Results). It caused the
  one phase-1 failure.

## Did Freehand deliver?

**On this model and these tasks: Split, by my own pre-registered rule, and not in substance.**
The rule returns *Held* for phase 1 and *Didn't hold* for phase 2. The PRD said that if the phases
disagreed I would report the disagreement rather than pick one, so that's the verdict. But the only
pass is a 6.1% gap at p = 0.44, produced by a lever the model never touched. No cost saving from
self-compaction was observed, because no self-compaction happened. The constraint half held
trivially for Freehand for the same reason.

What the experiment did establish:
- the sample's meter steers the model with a gauge off by about 2×, and that stopped 2 of 4 long
  sessions early;
- MAF's own default compaction drops the user's whole first message, constraints included;
- context compaction of any kind costs money in prompt-cache misses before it saves any in
  tokens.

## Deployed via

GitHub Pages (`gh-pages` branch, mirrored into `docs/` on `main`).

---
Part of an ongoing series of small, real-world builds trialing frontier AI models, frameworks,
and tools as they ship.
