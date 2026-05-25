# Loops

Recurring procedures that read StepProof's audit log, compare against
the last turn, and propose a delta. Deltas do not mutate anything
automatically — they're written as hypothesis candidates and promoted
(or killed) only after Lighthouse has trial evidence.

## The trinity

| | Role | Artifact |
|---|---|---|
| **StepProof** | What happened — auditable ground truth | `.stepproof/events.jsonl` (hash-chained) |
| **Loops**     | Are we trending right — cadence + delta proposal | `loops/<name>/history/*.md` |
| **Lighthouse**| Is this pattern real enough to promote | hypothesis → trial → keep/kill |

The invariant: **no loop can mutate a runbook, verifier, or policy
without Lighthouse promotion.** That prevents loops from becoming
ritual that silently rewrites the process.

## Shape of a loop

```
loops/<loop-name>/
  README.md                  # what signal this loop watches
  history/                   # append-only; one file per turn
    2026-04-21T1342Z.md
    latest.json              # machine-readable last-turn snapshot
  deltas/                    # proposed mutations, awaiting Lighthouse
    2026-04-21-raise-deny-threshold.md
```

## Running a turn

```bash
uv run python scripts/loop-turn.py off-rails-review
```

The script:
1. Reads current StepProof metrics (`stepproof_runtime.metrics.compute`).
2. Diffs against `history/latest.json`.
3. Writes a turn log to `history/<ISO>.md` — human readable.
4. Updates `history/latest.json` — machine readable for the next turn.
5. If the delta meets the loop's threshold, writes a candidate to
   `deltas/<slug>.md` and prints the `mcp__lighthouse__lighthouse_hypothesize`
   call the operator should run to register it.

Every turn produces at least a turn log. A turn with no proposed delta
still counts — the log says "null delta, still watching." A loop that
goes 3 consecutive turns with null delta is flagged as stale in the
next meta-loop review.

## Current loops

- [`off-rails-review`](off-rails-review/) — weekly; watches
  `off_rails_rate` and the Q1–Q5 quintile.

Planned (not yet built):

- `waiver-review` — triggered by `action_type=step.waiver`; catches
  runbooks that keep needing exceptions (the runbook is the bug).
- `verifier-drift` — weekly; tracks `inconclusive` verdicts per
  verifier to detect upstream tool format changes.
- `meta-loops` — monthly; reviews all loops, prunes stale ones,
  promotes lessons across loops.

## Design principle

Loops are StepProof's second-order feedback surface. StepProof tells
you whether one run honored its plan. Loops tell you whether the
*plans themselves* are drifting — and Lighthouse keeps you from
reacting to noise.
