"""
Stage B - A data contract for partner-facing metrics and exports
------------------------------------------------------------------------
Definition : An explicit, written agreement on exactly what each exported
             field/metric means, its type, its timezone, and its delivery
             guarantee - not an implicit assumption both sides hope
             matches. This stage produces the CONTRACT ITSELF plus a
             validator that checks real export rows against it, since an
             unenforced contract is just documentation nobody checks.
Source     : placemux_events.csv (what actually gets exported/webhooked)
Decision   : Any exported row that violates the contract is rejected at
             the export boundary before it reaches the partner, not
             discovered later during a reconciliation dispute.
"""

import pandas as pd
from datetime import datetime

print("=" * 70)
print("STAGE B: DATA CONTRACT")
print("=" * 70)

DATA_CONTRACT = {
    "export_name": "placemux_hiring_events_v1",
    "delivery": "webhook, at-least-once (partner MUST dedupe on event_id)",
    "timezone": "UTC, ISO 8601 (e.g. 2026-07-04T14:32:00Z) - never local time",
    "fields": {
        "event_id": {"type": "string", "required": True, "note": "globally unique, use for dedup"},
        "job_id": {"type": "string", "required": True},
        "candidate_id": {"type": "string", "required": True},
        "event_type": {"type": "enum", "required": True,
                        "allowed_values": ["application_submitted", "candidate_shortlisted",
                                            "offer_extended", "offer_accepted", "hire_start_confirmed"]},
        "occurred_at": {"type": "datetime_utc", "required": True,
                         "note": "when the event happened in PlaceMux, NOT when the webhook was sent"},
    },
    "metric_definitions": {
        "hire": {
            "placemux_definition": "hire_start_confirmed event (candidate's first day confirmed)",
            "known_partner_variance": (
                "Partner ATS systems commonly define 'hire' as offer_accepted "
                "instead - this is a REAL, documented definitional gap, not a "
                "data quality bug, and both numbers should be exposed side by "
                "side rather than picking one silently."
            ),
        },
    },
    "sla": {
        "webhook_delivery": "best-effort within 5 minutes of occurred_at",
        "acceptable_loss_rate": "0% target; >1% sustained drop rate triggers investigation",
    },
}

print("\n--- Contract summary ---")
print(f"Export: {DATA_CONTRACT['export_name']}")
print(f"Delivery: {DATA_CONTRACT['delivery']}")
print(f"Timezone: {DATA_CONTRACT['timezone']}")
print(f"\nRequired fields: {list(DATA_CONTRACT['fields'].keys())}")
print(f"\nKnown metric-definition variance (flagged explicitly, not hidden):")
for metric, info in DATA_CONTRACT["metric_definitions"].items():
    print(f"  '{metric}': PlaceMux = {info['placemux_definition']}")
    print(f"    Variance: {info['known_partner_variance']}")


def validate_export_row(row, contract=DATA_CONTRACT):
    """Machine-checkable enforcement of the contract above - this is what
    makes it a contract rather than just a description."""
    errors = []
    for field, spec in contract["fields"].items():
        if spec["required"] and (field not in row or pd.isna(row[field])):
            errors.append(f"missing required field '{field}'")
    if "event_type" in row and row.get("event_type") not in contract["fields"]["event_type"]["allowed_values"]:
        errors.append(f"event_type '{row.get('event_type')}' not in allowed enum")
    return errors


placemux_events = pd.read_csv("placemux_events.csv", parse_dates=["occurred_at"])
print(f"\n--- Validating {len(placemux_events)} real export rows against the contract ---")
violation_count = 0
for _, row in placemux_events.iterrows():
    errs = validate_export_row(row.to_dict())
    if errs:
        violation_count += 1
print(f"Rows with contract violations: {violation_count}/{len(placemux_events)}")
print("DECISION: any row that fails validate_export_row() is blocked from being")
print("exported/webhooked at all - the partner should never receive a row that")
print("doesn't match the contract, since fixing it after delivery is a dispute,")
print("not a data-quality task.")