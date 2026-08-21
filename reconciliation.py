"""
Stage C - Reconciliation between PlaceMux and partner systems
------------------------------------------------------------------
Definition : Event-by-event matching between PlaceMux's log (source of
             truth) and the partner's mirror, categorizing every
             discrepancy into one of a small number of EXPLAINED buckets
             (dropped, duplicated, definitional mismatch) rather than
             reporting a single unexplained gap number. "Our counts
             differ by 13" is not defensible; "13 = 12 dropped events +
             1 duplicate, here's the list" is.
Source     : placemux_events.csv (source of truth), partner_events.csv
             (partner's mirror, joined on source_event_id where present)
Decision   : Any discrepancy that CANNOT be assigned to a known bucket is
             the one that matters - it's the signal of an actual
             integration bug, versus the explained ones which are
             expected system behavior, not bugs.
"""

import pandas as pd

placemux = pd.read_csv("placemux_events.csv", parse_dates=["occurred_at"])
partner = pd.read_csv("partner_events.csv", parse_dates=["recorded_at"])

print("=" * 70)
print("STAGE C: RECONCILIATION")
print("=" * 70)

print(f"\nPlaceMux total events: {len(placemux)}")
print(f"Partner total events (raw rows received): {len(partner)}")
print(f"Raw difference: {len(placemux) - len(partner)}")
print("(This raw difference alone is NOT the deliverable - it has to be broken")
print(" down into explained categories below before it means anything.)")

# --- bucket 1: dropped events - a PlaceMux event with no corresponding
#     partner row at all ---
delivered_source_ids = set(partner["source_event_id"].dropna())
placemux_dropped = placemux[~placemux["event_id"].isin(delivered_source_ids)]
# exclude hire_start_confirmed from "dropped" - that's not a drop, it's the
# definitional mismatch bucket below, and double-counting it would inflate
# the drop rate dishonestly
placemux_dropped_true = placemux_dropped[placemux_dropped.event_type != "hire_start_confirmed"]

print(f"\n--- Bucket 1: Dropped events (PlaceMux event, no partner record) ---")
print(f"Count: {len(placemux_dropped_true)}  "
      f"({len(placemux_dropped_true)/len(placemux):.1%} of all PlaceMux events)")
print(f"Against SLA (contract target: 0%, investigate if sustained >1%): "
      f"{'WITHIN SLA' if len(placemux_dropped_true)/len(placemux) <= 0.01 else 'ABOVE SLA - investigate'}")

# --- bucket 2: duplicate deliveries - source_event_id appearing more than
#     once on the partner side ---
dup_counts = partner["source_event_id"].value_counts()
duplicated_source_ids = dup_counts[dup_counts > 1]
n_extra_duplicate_rows = (dup_counts[dup_counts > 1] - 1).sum()

print(f"\n--- Bucket 2: Duplicate deliveries (same event delivered 2+ times) ---")
print(f"Distinct events duplicated: {len(duplicated_source_ids)}")
print(f"Extra rows this adds to partner's raw count: {n_extra_duplicate_rows}")
print("Contract requires the partner to dedupe on event_id - if THEIR reported")
print("counts still include duplicates, that's on their side of the integration,")
print("not a PlaceMux data quality issue.")

# --- bucket 3: definitional mismatch - hire_start_confirmed vs offer_accepted ---
n_placemux_hires = (placemux.event_type == "hire_start_confirmed").sum()
n_partner_hires = (partner.event_type == "hire").sum()

print(f"\n--- Bucket 3: Definitional mismatch ('hire') ---")
print(f"PlaceMux 'hire' (hire_start_confirmed): {n_placemux_hires}")
print(f"Partner 'hire' (their offer_accepted mapping): {n_partner_hires}")
print(f"Gap: {n_partner_hires - n_placemux_hires} - this is NOT an error, it's two")
print("different, both-legitimate definitions of 'hire', documented in the Stage B")
print("contract. Reconciliation reports BOTH numbers side by side rather than")
print("forcing a single 'correct' one.")

# --- reconcile the totals: does explained + unexplained = raw difference? ---
# Bucket 1: true random drops (excludes hire_start_confirmed on purpose - see below)
n_true_drops = len(placemux_dropped_true)
# Bucket 3b: hire_start_confirmed events are STRUCTURALLY absent from the
# partner side - the partner system has no concept of this stage at all, so
# every one of these placemux events has zero partner counterpart. This is
# a real, systematic contributor to the raw count gap and has to be counted
# here, even though it's a "definitional" cause rather than a data-loss cause.
n_hire_start_confirmed_structurally_absent = n_placemux_hires
# Bucket 2: duplicates inflate the partner side
n_duplicate_extra_rows = n_extra_duplicate_rows

explained_gap = (n_true_drops + n_hire_start_confirmed_structurally_absent) - n_duplicate_extra_rows
unexplained = (len(placemux) - len(partner)) - explained_gap

print(f"\n--- Reconciliation summary ---")
print(f"Raw count difference                              : {len(placemux) - len(partner)}")
print(f"+ Bucket 1 (true random drops)                     : {n_true_drops}")
print(f"+ Bucket 3 (hire_start_confirmed, no partner concept): {n_hire_start_confirmed_structurally_absent}")
print(f"- Bucket 2 (duplicate deliveries, inflate partner)  : {n_duplicate_extra_rows}")
print(f"= Explained gap                                     : {explained_gap}")
print(f"Unexplained residual                                : {unexplained}")
if abs(unexplained) <= 1:  # allow rounding
    print("-> Residual is ~0: the discrepancy is FULLY explained by the three known")
    print("   buckets. This is what 'reconciled' means - not zero difference, but")
    print("   every unit of difference assigned to a specific, defensible cause.")
else:
    print(f"-> {unexplained} events remain unexplained after known buckets - this is")
    print("   the number that actually needs investigation, not the raw total.")