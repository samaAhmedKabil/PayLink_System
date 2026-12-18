# ADR-006: Period-Bounded Settlement Reconciliation

- **Status:** Accepted in the implementation; PostgreSQL integration verification remains required
- **Date:** 2026-12-18
- **Decision owners:** Payment Processing and Reconciliation owners (enter actual names in the final report)
- **Related ADRs:** ADR-003, ADR-004, ADR-005
- **Related brief sections:** 2.5, 2.7, 3.1

## 1. Context

The brief states that an `Unknown` payment must not be refunded automatically. A later callback, retry, or settlement file may confirm the result. Treating any uploaded settlement file as complete for every unknown payment is unsafe: a file for one date could omit an unresolved payment from another date.

## 2. Considered options

### Option A: Treat every uploaded file as a complete global snapshot

Advantages: simplest implementation. Disadvantages: may refund an Unknown payment merely because it belongs to a different settlement period or the uploaded file is partial. This is unsafe and was rejected.

### Option B: Require an explicit completeness flag and bounded period — selected

The reconciliation request supplies `period_start` inclusive, `period_end` exclusive, and `complete`. An unlisted Unknown payment can be failed/refunded only when the file is declared complete and the payment timestamp is inside that exact period. Incomplete files never imply absence. Unknown payments outside the period remain held.

Advantages: scopes absence decisions to the evidence supplied; supports partial files; makes the refund decision auditable. Disadvantages: callers must know and provide the exact period and whether the settlement is complete.

## 3. Decision

Use Option B. The service requires both bounds together, requires `period_end > period_start`, and requires both bounds when `complete=true`. It records mismatches and only resolves absent Unknown payments within a complete declared period.

## 4. Implementation

- `app/application/services/reconciliation_service.py` — period-bounded query and resolution logic.
- `app/api/schemas/payments.py` — request fields for period bounds and completeness.
- `app/api/routes/reconciliation.py` — JSON and CSV endpoint parameters.
- `tests/hard_cases/test_required_hard_cases.py` — tests incomplete file, complete period, out-of-period Unknown, and required bounds.

## 5. Consequences

- A partial/incomplete file cannot trigger a refund based on absence.
- An Unknown payment outside the declared period remains held.
- Complete settlement evidence can resolve in-period Unknown records to Completed or Failed/Refunded.
- Operators must identify period boundaries and settlement completeness accurately; these values should be recorded in the reconciliation audit trail.

## 6. Validation

The package-preparation unit suite includes tests for the bounded behavior. Run the tests against PostgreSQL and include the CI link before final delivery. Confirm that the production operator workflow cannot set `complete=true` without an authoritative completion signal from the biller.
