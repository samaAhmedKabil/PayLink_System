# ADR-003: Data Ownership in PayLink

- **Status:** Proposed ownership map — confirm against the final ER diagram and implemented tables
- **Date:** 2026-12-18
- **Decision owners:** All team members
- **Database:** PostgreSQL
- **Related ADRs:** ADR-001, ADR-002, ADR-004

## 1. Context

PayLink stores customer and agent accounts, wallets, ledger entries, billers, payments, fee records, notifications, and reconciliation data in PostgreSQL. Several components participate in a payment, but unrestricted shared table access can bypass business rules and make ownership unclear.

The project requires at least 10 relational tables, schema migrations, ledger-based recording of money movement, and audit records. A single PostgreSQL database is appropriate for the selected Layered Monolith, provided that logical ownership is clear and respected in the application code.

## 2. Decision drivers

- Every business entity and table should have one authoritative owner.
- Wallet and ledger data must preserve financial correctness and auditability.
- Other components must not bypass the owner's business rules by writing its tables directly.
- Cross-component access should use application services or approved read-only queries/read models.
- PostgreSQL transactions must protect related updates, especially holds, charges, releases, refunds, and audit records.
- Notifications and Reconciliation should retain ownership of their own processing records as they consume events.

## 3. Considered options

### Option A: Shared PostgreSQL database with unrestricted table access

All components can read and write all tables.

**Advantages**
- Simple initial implementation.
- Cross-entity queries are easy to write.
- Few ownership rules need to be agreed up front.

**Disadvantages / trade-offs**
- Components can bypass one another's business rules.
- Changes can have hidden side effects.
- Financial updates may become inconsistent.
- Ownership and test boundaries become unclear.

### Option B: One PostgreSQL database with logical ownership per component — selected

The application uses one PostgreSQL database, but each component owns specific entities and is the only component allowed to create/update those records through its application/persistence boundary.

**Advantages**
- One database is simple to run, migrate, back up, and test locally.
- Logical ownership clarifies responsibility without requiring distributed transactions.
- PostgreSQL transactions can protect related financial writes.
- The structure can support later extraction if a component needs its own service/database.

**Disadvantages / trade-offs**
- Ownership is primarily a code/design rule unless stronger database schema or permission boundaries are added.
- Cross-component reporting needs approved read models or carefully designed queries.
- A shared database remains a shared infrastructure and failure boundary.

### Option C: Separate database for each component

Each capability owns an independent database.

**Advantages**
- Strong database isolation and independent schema evolution.
- Can support independently deployed services.

**Disadvantages / trade-offs**
- More infrastructure, backups, migrations, and monitoring.
- Cross-component workflows require distributed consistency or eventual consistency.
- Not justified for the current single-application architecture and project scope.

## 4. Decision

Use **one PostgreSQL database with logical ownership per component**. The ownership map below is the proposed baseline for the ER diagram and repository. The final table names may differ, but each table must have one declared owner.

| Component / module | Data it owns (logical entities) |
|---|---|
| Accounts and Wallet | Customer accounts, agent accounts, verification level, account status, wallets, ledger entries, wallet holds, top-ups, releases, and refunds |
| Biller Catalog | Biller definitions, services, required input-field definitions, and active/disabled configuration |
| Payment Processing | Payment records, payment lifecycle/state history, idempotency records, and payment orchestration metadata |
| Biller Integration | Provider request/response references, callback receipt/deduplication records, and integration-attempt metadata |
| Fees and Commissions | Fee rules/configuration, promotions, calculated fee records, and agent commission records |
| Fraud Checks | Fraud-rule configuration, velocity-check records, fraud decisions, and temporary velocity/risk blocks |
| Notifications | Notification messages, templates, delivery attempts, retry counts, and delivery outcomes |
| Reconciliation | Imported settlement records, reconciliation runs, mismatches, and reconciliation reports |
| Audit component | Audit records for money movements and administrative actions, written through a shared audit interface |
| Event infrastructure | Outbox/event records and dispatch status used to recover event publication; it does not own payment business state |

### Financial data rule

Accounts and Wallet is the authoritative owner of wallet and ledger records. Balances must be derived from ledger entries or maintained only as transactionally consistent projections of those entries. Components must not directly overwrite available or held balances. Holds, charges, releases, refunds, and top-ups must create the required ledger records. The corresponding audit record must be written as part of the same logical operation and transaction where the implementation permits.

### Account-blocking distinction

Accounts and Wallet owns the customer's account status and support-driven block/unblock state. Fraud Checks owns fraud evaluations and temporary rule-based/velocity lockout records. The system must define how a fraud lock affects payment eligibility without making two components authoritative for the same account-status field.

### Cross-component access rule

A component that needs data owned by another component must call the owner's application interface or use an explicitly approved read-only query/read model. It must not directly update the owner's rows or call its private repository.

## 5. Rationale

One PostgreSQL database keeps deployment and transaction management manageable for a Layered Monolith. Logical ownership maintains a clear source of truth and protects financial rules without adding the operational complexity of a database per service.

## 6. Consequences

### Positive consequences

- Clear ownership for the main business entities.
- Wallet accounting rules are centralized.
- PostgreSQL transactions can protect financial updates and audit records.
- Components can be tested against explicit data contracts.
- One database is practical for local Docker Compose deployment.

### Negative consequences / trade-offs

- Logical ownership needs enforcement through code review, tests, and possibly schema/permission conventions.
- Shared reporting queries need governance to avoid bypassing ownership.
- A shared database remains a common availability and scaling dependency.
- Outbox processing adds event-infrastructure records and cleanup/retention responsibilities.

## 7. Impact on PayLink

- The ER diagram and migrations should identify the owning component for every table.
- PostgreSQL models and repositories should be grouped by owner.
- Payment Processing requests wallet holds/releases through Accounts and Wallet application services.
- Reconciliation obtains payment facts through an approved Payment Processing read interface or event-fed reconciliation records.
- Notifications owns delivery status, not payment status.
- The Audit component exposes a shared write interface; it must not make other components directly manipulate audit rows.
- The event outbox stores publication metadata only; Payment Processing remains authoritative for payment lifecycle state.

## 8. Validation criteria

1. Every table in the final ER diagram has exactly one declared owner.
2. No component directly updates another component's owned tables.
3. Every hold, charge, release, refund, and top-up is represented in the ledger.
4. Audit records exist for all money movements and required administrative actions.
5. Integration tests verify that wallet and payment transactions remain consistent under failure and concurrency.
6. Event outbox records can be correlated with the domain operation that produced them.

## 9. Items to verify before submission

- Match this ownership map to the actual PostgreSQL schema and final ER diagram.
- Confirm whether the Audit component is implemented as a separate package or a shared infrastructure service.
- Confirm the exact tables used for fraud lockouts and account status.
- Confirm the mechanism used by Reconciliation to obtain payment information.
