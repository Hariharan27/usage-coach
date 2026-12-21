when ever you write a code it should be production grade with tests

## Current work: tightening the 38 metrics (C2, C6, X4, X5 and M3 retired)

Follow [docs/metric-tightening-plan.md](docs/metric-tightening-plan.md).
- One metric at a time: discuss → agree the spec (source, method, rule or rubric, bands, evidence) → write it into the plan → implement with tests → verify on real logs → commit → next.
- Build nothing for a metric until its spec is agreed and written in the plan.
- Keep the status table in the plan up to date.
