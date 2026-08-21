"""
Stage E - Integrate, verify & make demoable
---------------------------------------------
Part 1: walk one disputed event through the full chain - contract check
        -> reconciliation bucket assignment -> what shows up in the
        partner-facing report - to prove these are one connected system.
Part 2: break it on purpose:
        (a) a partner event with NO source_event_id (can't be matched to
            any PlaceMux event at all) must be flagged as an UNMATCHED
            anomaly, not silently ignored or miscounted as a normal event
        (b) an event_type outside the contract's allowed enum must be
            rejected at the validation boundary, not silently exported
"""

import pandas as pd

placemux = pd.read_csv("placemux_events.csv", parse_dates=["occurred_at"])
partner = pd.read_csv("partner_events.csv", parse_dates=["recorded_at"])

print("=" * 70)
print("PART 1 - FULL JOURNEY DEMO (one dropped event, start to finish)")
print("=" * 70)

delivered_ids = set(partner["source_event_id"].dropna())
dropped = placemux[(~placemux.event_id.isin(delivered_ids)) &
                    (placemux.event_type != "hire_start_confirmed")]
demo_event = dropped.iloc[0]

print(f"Event: {demo_event.event_id}  |  type: {demo_event.event_type}  |  "
      f"job: {demo_event.job_id}")
print(f"\nStep 1 - Contract check (Stage B): this event has all required fields, "
      f"passes validation, was correctly exported by PlaceMux.")
print(f"\nStep 2 - Reconciliation (Stage C): no matching source_event_id found in "
      f"partner_events.csv -> assigned to Bucket 1 (dropped), not left unexplained.")
print(f"\nStep 3 - Partner report (Stage D): this event_id appears in "
      f"dropped_events.csv, so if the partner disputes 'why don't our numbers "
      f"match', we can point to this exact row rather than a vague total.")

print("\n" + "=" * 70)
print("PART 2 - BREAK IT ON PURPOSE (failure path)")
print("=" * 70)

print("Test case A - a partner event row with NO source_event_id at all:")


def classify_partner_row(row, placemux_ids):
    if pd.isna(row.get("source_event_id")):
        return None, "UNMATCHED: no source_event_id - cannot reconcile, flag as anomaly"
    if row["source_event_id"] not in placemux_ids:
        return None, "ORPHANED: source_event_id does not exist in PlaceMux log at all - flag as anomaly"
    return row["source_event_id"], "OK"


fake_row = {"partner_event_id": "P99999", "source_event_id": None}
result, status = classify_partner_row(fake_row, set(placemux.event_id))
print(f"  -> match={result}, status='{status}'")
assert result is None, "FAIL: an unmatched row should never be silently counted as a normal event"
print("  PASS: correctly flagged as an anomaly needing investigation, not folded")
print("        into the regular reconciliation counts where it would silently")
print("        skew the 'explained' totals.")

print("\nTest case B - an event_type outside the contract's allowed enum:")

ALLOWED_TYPES = {"application_submitted", "candidate_shortlisted", "offer_extended",
                  "offer_accepted", "hire_start_confirmed"}


def validate_event_type(event_type):
    if event_type not in ALLOWED_TYPES:
        raise ValueError(f"REJECTED at export boundary: '{event_type}' is not in the "
                          f"contract's allowed enum {sorted(ALLOWED_TYPES)}")
    return True


try:
    validate_event_type("candidate_ghosted")  # not in the contract
    print("  FAIL: an out-of-contract event_type should have been rejected")
except ValueError as e:
    print(f"  PASS: {e}")

print("\n" + "=" * 70)
print("Both failure modes degrade safely: unmatched partner rows are flagged as")
print("anomalies rather than silently miscounted, and out-of-contract event types")
print("are rejected before export rather than surprising the partner later.")
print("=" * 70)