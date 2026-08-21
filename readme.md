# Task 17 — Public API, Webhooks & ATS Partner Integrations

Data Analyst · PlaceMux · Phase 3, Sprint D

## Where I started

 I built the contract/reconciliation/reporting pipeline against a small
illustrative dataset — PlaceMux's own event log plus a simulated partner
ATS mirror of that log, received via webhook. I deliberately built in the
kinds of imperfections a real webhook integration actually produces
rather than a clean 1:1 match: a small dropped-event rate, some duplicate
deliveries (at-least-once delivery semantics), and a genuine definitional
difference in what counts as a "hire." Without those, there'd be nothing
real for the reconciliation logic to explain.

**What "good" means for this task, in my own words:** when a partner's
numbers don't match mine, I need to be able to say exactly why, with
evidence — not just re-run the query and hope it agrees next time.

## Stage B — the data contract

File: `02_data_contract.py`

I wrote the contract as an actual data structure with a validator
function, not just a description — required fields, an explicit enum
of allowed event types, a stated timezone convention (UTC, ISO 8601),
and a delivery SLA (best-effort within 5 minutes, investigate if drop
rate sustains above 1%). I flagged one specific known variance up front:
partner ATS systems commonly define "hire" as offer_accepted, while
PlaceMux's internal definition is hire_start_confirmed. I treated that
as a documented, expected gap rather than something to paper over or
silently pick a winner on — Stage D exposes both numbers side by side.

## Stage C — reconciliation

File: `03_reconciliation.py`

I refused to stop at "the counts differ by 13" — that number by itself
isn't defensible. I broke it into three buckets: 12 true dropped events
(no partner record at all), 22 duplicate deliveries inflating the
partner's raw count, and 23 hire_start_confirmed events that are
structurally absent from the partner side since their system has no
concept of that stage. When I first ran the math the residual came out
to 23 unexplained, which told me I'd mis-scoped a bucket — I'd excluded
the hire_start_confirmed events from the "dropped" bucket correctly, but
then forgot to count them anywhere else in the reconciliation math.
Fixing that got the residual down to exactly 0: every unit of the raw
13-event gap now traces to one of the three known, defensible causes.
I think that's worth mentioning if asked — catching my own arithmetic
gap and re-deriving it properly is a big part of what "reconciled"
actually means here.

## Stage D — partner-facing reporting

File: `04_partner_report.py`

This stage independently re-derives the reconciliation from the same two
raw tables rather than reusing Stage C's numbers directly — if the two
ever disagreed, that mismatch would itself be a bug worth catching before
a partner ever sees the report. Every summary count in the report is
backed by an actual CSV of event_ids (`dropped_events.csv`,
`duplicate_events.csv`), so if a partner disputes a specific number, I
can point to the exact rows involved instead of re-running an opaque
aggregate and hoping it matches.

## Stage E — wiring it together + breaking it on purpose

File: `05_end_to_end_and_break_test.py`

Walked one dropped event through the full chain — passes the contract
check → gets assigned to the "dropped" bucket in reconciliation → shows
up in the partner-facing traceable list — to confirm this is one
connected system.

Break-tests:
- A partner row with no `source_event_id` at all must be flagged as an
  unmatched anomaly, not silently folded into the normal counts where it
  would quietly skew the "explained" totals.
- An event_type outside the contract's allowed enum must be rejected at
  the export boundary, before it ever reaches the partner, rather than
  becoming a dispute later.

Both pass.

## What I'd change with real data access

1. All numbers here are on illustrative data — the contract, reconciliation
   logic, and reporting format are real, the values are placeholders.
2. The specific drop rate (3%) and duplicate rate (~5.5%) are constructed
   for this mock dataset; a real integration would need its own SLA
   baseline measured from actual delivery logs.
3. The "hire" definitional variance is the one gap I know to expect from
   general knowledge of ATS integrations — a real partner onboarding would
   need a full field-by-field definition review, not just this one metric.

## Files

- `01_generate_partner_data.py` — mock PlaceMux event log + simulated
  partner ATS mirror with realistic delivery imperfections
- `02_data_contract.py` — Stage B: the contract itself + a row validator
- `03_reconciliation.py` — Stage C: bucketed, fully-explained discrepancy
  analysis
- `04_partner_report.py` — Stage D: traceable partner-facing report +
  `dropped_events.csv` / `duplicate_events.csv`
- `05_end_to_end_and_break_test.py` — Stage E: integration + failure-path
  tests