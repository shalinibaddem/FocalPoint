# Changelog

## 2026-12-27 — Starr Health M7 policy-year rules

- **Changed:** Added a rule version selected by admission date, effective 2027-01-01. Day-care classification uses an explicit “day care”/“day-care” discharge-summary marker or same-day admission and discharge. Day-care claims bypass room-rent caps and associated proportionate deductions while retaining non-payables, waiting periods, cataract sub-limits, and co-pay. Non-network claims receive an additional 15% co-pay after other bill adjustments; age and network co-pays stack with a 30% total ceiling.
- **Fixed:** Restored ISO date parsing in the rules engine so the effective-date cutoff and existing waiting-period, room-cap, and age-at-admission calculations receive actual dates.
- **Why:** Starr Health approved the day-care benefit and non-network co-pay for its new policy year. Claims admitted before the effective date must continue under today's rules to avoid changing claims already in the queue.
- **Rollout:** Date-gated the new rules rather than migrating queued claim data. Added claim type to the existing evaluation result without changing its other fields; the workbench can accept network status on upload or record an officer's audited confirmation for unknown status before reprocessing.
- **Validation:** Added unit tests for the cutoff, both day-care indicators, exclusions that remain in force, network status unknown, age/network stacking and cap. Five authored M7 evaluations match expected post-change outputs (5/5); see `evals/m7_rule_evaluation.md`.
