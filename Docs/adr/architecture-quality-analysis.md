# PayLink Architecture Quality Analysis

- **Status:** Draft — insert measurements from the implemented system before submission
- **Date:** 2026-12-18
- **Architecture:** Layered Monolith
- **Backend:** Python FastAPI
- **Database:** PostgreSQL
- **Event mechanism:** In-process Event Bus with durable event records in PostgreSQL (as designed in ADR-004)
- **Related ADRs:** ADR-001, ADR-002, ADR-003, ADR-004

This document analyzes the expected effects of the team's selected architecture. Statements about measured performance, coverage, and resilience must be replaced or supported with actual test and CI results before the final report is submitted.

## 1. Performance

A Layered Monolith allows application services to call one another in-process rather than using a network request for every internal operation. This avoids unnecessary internal HTTP latency. FastAPI handles the HTTP/API boundary, while PostgreSQL stores wallet, ledger, payment, fee, notification, and reconciliation records.

PostgreSQL transaction design is important because wallet holds, payment state changes, ledger entries, idempotency records, audit records, and outbox events may need to be committed consistently. Database locks, indexes, connection-pool sizing, and query efficiency may become bottlenecks under concurrent payment load.

Biller response times are outside PayLink's direct control. ElectroCo is expected to respond quickly, AquaCo can take several seconds, and TopUpNet responds asynchronously. Provider-specific timeouts and error handling must prevent a slow biller from blocking unrelated billers. The in-process Event Bus allows Notifications and Reconciliation handlers to run after the primary payment decision, while the PostgreSQL outbox provides a persisted recovery point for events.

**Evidence to collect:** Run the required load test of 100 payments per second for one minute against mock billers. Record throughput, latency percentiles, error rate, PostgreSQL connection/pool behavior, CPU, memory, and container resource use. Do not claim the target is achieved until the test output demonstrates it.

## 2. Availability and resilience

The Layered Monolith is straightforward to deploy, but the FastAPI application is a shared runtime boundary. A process-level failure can affect several capabilities at once. The application must handle biller-specific timeouts and failures so that an outage in one biller does not prevent requests to other billers.

The in-process Event Bus reduces coupling between payment completion and secondary work, but it is not independently available and its in-memory queue is not durable. The proposed PostgreSQL outbox is therefore important: a committed event remains recorded if the application stops before the handler finishes, and the dispatcher can process it after restart. Event consumers must be idempotent because pending events may be dispatched again.

Notification-provider failure must not reverse a completed payment. The notification process should retry according to the required policy and ultimately mark the message undelivered. Unknown biller outcomes require special care: money remains held until PayLink determines whether the biller accepted the payment. An Unknown payment must not be refunded automatically.

**Evidence to collect:** Demonstrate that payments to an available biller continue during another biller's outage; simulate notification-provider failure and retries; stop/restart the FastAPI container with a pending outbox event and verify recovery; verify duplicate event handling; and test timeout/Unknown-state behavior.

## 3. Modifiability

The layered structure separates HTTP handling, application workflows, business rules, and infrastructure. This makes it clearer where changes belong: request validation and response mapping in the API layer, orchestration in application services, business invariants in the domain layer, and PostgreSQL/provider-specific code in infrastructure.

The Biller Integration boundary should isolate provider protocols. ElectroCo API v2 field mapping, piaster conversion, signing, and response translation should be contained in the ElectroCo adapter so that core payment, wallet, and fee logic do not need provider-specific changes.

The in-process Event Bus gives Notifications and Reconciliation event contracts rather than direct dependencies on the internal implementation of Payment Processing. The trade-off is that event contracts and handler idempotency need to be maintained carefully. The Layered Monolith remains one deployment; the event bus does not provide independent deployment or scaling for consumers.

**Evidence to collect:** Add a mock/new biller and record which files change. For ElectroCo v2, record the exact Git diff and demonstrate that non-integration business modules remain unchanged. Record the files/modules affected by a representative fee-rule or notification-channel change.

## 4. Overall assessment

The selected FastAPI Layered Monolith with PostgreSQL is a practical architecture for the team's project scope. It keeps deployment and internal communication simple while establishing clear responsibility across application layers. The in-process Event Bus supports the required event-driven handling of Notifications and Reconciliation without an external broker, while PostgreSQL event/outbox records are needed to recover pending work after a process restart.

The main trade-offs are a shared runtime for all capabilities, limited independent scaling, and the need to enforce layer boundaries through code review and tests. The architecture should be considered successful only when test evidence demonstrates the required financial correctness, performance, resilience, auditability, and modifiability.

## 5. Required measurements to insert before submission

| Quality | Required target / evidence | Actual result |
|---|---|---|
| Correctness | Zero double charges and zero negative balances in duplicate/concurrency tests | TO BE FILLED FROM TEST OUTPUT |
| Performance | 100 payments/second sustained for one minute | TO BE FILLED FROM LOAD TEST |
| Resilience | One biller outage does not stop payments to other billers | TO BE FILLED FROM FAILURE TEST |
| Modifiability | Adding a biller changes only integration and configuration | TO BE FILLED FROM GIT DIFF |
| Auditability | 100% of money movements have an audit record with who, when, and why | TO BE FILLED FROM AUDIT TEST |
| Testability | At least 70% line coverage on domain logic | TO BE FILLED FROM CI COVERAGE REPORT |

## 6. Risks and follow-up

- Confirm the FastAPI deployment worker count. A process-local Event Bus is not shared between multiple worker processes; the outbox dispatcher must be designed to avoid missed or unsafe duplicate work.
- Measure PostgreSQL transaction contention under the concurrency tests.
- Verify that the outbox and event handler retries cannot create duplicate notifications or reconciliation results.
- Revisit an external broker or separate consumer process only if the current event mechanism fails the team's measured reliability or scaling needs.
