"""
Illustrative PlaceMux <-> partner ATS dataset generator
------------------------------------------------------------
No production data access is available for this task, so this is a
small, clearly-labeled illustrative dataset used only to demonstrate the
data-contract / reconciliation / partner-reporting pipeline end-to-end.
Numbers are placeholders, not a claim about any real PlaceMux partner
integration.

Simulates PlaceMux's own event log (source of truth) and a partner ATS's
independently-stored mirror of the same events, received via webhook.
The partner copy is deliberately NOT a perfect match - it has the kinds
of discrepancies a real webhook integration actually produces:
  - delivery lag (partner records arrive/timestamp a bit later)
  - a small dropped-event rate (webhook delivery isn't 100% reliable)
  - a handful of duplicate deliveries (at-least-once delivery semantics)
  - one events where the partner's "hire" definition differs from ours
    (they count offer_accepted, we count start_date confirmed)
This is exactly the kind of gap Stage C has to explain, not paper over.
"""

import pandas as pd
import numpy as np

np.random.seed(17)

N_EVENTS = 400

event_types = ["application_submitted", "candidate_shortlisted", "offer_extended",
               "offer_accepted", "hire_start_confirmed"]

rows = []
base_time = pd.Timestamp("2026-07-01")
for i in range(N_EVENTS):
    job_id = f"J{np.random.randint(0, 60):03d}"
    candidate_id = f"C{np.random.randint(0, 400):04d}"
    etype = np.random.choice(event_types, p=[0.4, 0.3, 0.15, 0.1, 0.05])
    occurred_at = base_time + pd.Timedelta(hours=int(np.random.randint(0, 24 * 30)))
    rows.append({
        "event_id": f"E{i:05d}", "job_id": job_id, "candidate_id": candidate_id,
        "event_type": etype, "occurred_at": occurred_at,
    })

placemux_events = pd.DataFrame(rows).sort_values("occurred_at").reset_index(drop=True)
placemux_events.to_csv("placemux_events.csv", index=False)

# --- build the partner's mirror, with realistic delivery imperfections ---
partner_rows = []
for _, ev in placemux_events.iterrows():
    # 1. dropped events: ~3% never arrive at the partner at all
    if np.random.rand() < 0.03:
        continue

    # 2. delivery lag: partner's recorded_at is a bit after PlaceMux's occurred_at
    lag_minutes = max(1, np.random.exponential(20))
    recorded_at = ev.occurred_at + pd.Timedelta(minutes=lag_minutes)

    # 3. partner's "hire" definition differs: they log offer_accepted AS a
    #    hire in their own system, not hire_start_confirmed - this is a
    #    genuine definitional gap, not a data-quality bug, and needs to be
    #    handled as one in the data contract
    partner_event_type = "hire" if ev.event_type == "offer_accepted" else ev.event_type
    if ev.event_type == "hire_start_confirmed":
        continue  # partner has no concept of this stage at all

    partner_rows.append({
        "partner_event_id": f"P{len(partner_rows):05d}", "job_id": ev.job_id,
        "candidate_id": ev.candidate_id, "event_type": partner_event_type,
        "recorded_at": recorded_at, "source_event_id": ev.event_id,
    })

    # 4. duplicate delivery: ~4% of delivered events arrive twice (at-least-once
    #    webhook semantics) - partner system must dedupe, and our reconciliation
    #    has to detect if they didn't
    if np.random.rand() < 0.04:
        dup_lag = lag_minutes + np.random.uniform(0.5, 5)
        partner_rows.append({
            "partner_event_id": f"P{len(partner_rows):05d}", "job_id": ev.job_id,
            "candidate_id": ev.candidate_id, "event_type": partner_event_type,
            "recorded_at": ev.occurred_at + pd.Timedelta(minutes=dup_lag),
            "source_event_id": ev.event_id,
        })

partner_events = pd.DataFrame(partner_rows)
partner_events.to_csv("partner_events.csv", index=False)

print("Illustrative dataset generated (not production data).")
print(f"PlaceMux events: {len(placemux_events)}")
print(f"Partner events (post drop/dup/definition mapping): {len(partner_events)}")
print(f"\nPlaceMux event type counts:\n{placemux_events.event_type.value_counts()}")
print(f"\nPartner event type counts:\n{partner_events.event_type.value_counts()}")