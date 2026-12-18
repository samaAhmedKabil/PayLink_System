# PayLink Design Pattern Catalogue

The source package implements six patterns. Five are required by the brief; Observer is an additional pattern used to decouple payment events from notification/reconciliation handlers. This catalogue describes the current implementation and provides the required evidence structure. The exact historical pre-pattern code and commit SHAs must come from the team's Git history; they are not reconstructed or fabricated here.

## 1. Pattern-to-folder mapping

| Pattern | PayLink problem | Current implementation | Main files | Relevant tests |
|---|---|---|---|---|
| Adapter | External providers use different protocols, field names, authentication and callback models. | Provider-specific adapters translate a common internal biller contract. | `app/domain/interfaces.py`; `app/infrastructure/billers/adapters.py`; `app/infrastructure/billers/http_adapters.py` | `tests/unit/test_external_biller_adapters.py`; `tests/unit/test_electroco_v2.py` |
| Factory | Payment processing must not construct provider implementations or branch on every provider. | Factory selects in-process or HTTP adapter implementations using configuration. | `app/infrastructure/billers/factory.py`; `app/main.py` | Adapter/factory tests in `tests/unit/` |
| Strategy | Electricity/water, mobile and internet fee formulas differ. | Fixed, percentage and tiered strategies implement a common calculation interface. | `app/domain/fee_strategies.py`; `app/application/services/fee_service.py` | Fee strategy and promotion tests in `tests/unit/` and `tests/hard_cases/` |
| State | Payment transitions are constrained; terminal and Unknown states require special handling. | One class per state declares legal transitions and blocks invalid transitions. | `app/domain/state_machine.py`; `app/domain/entities.py` | `tests/unit/test_payment_state_machine.py`; hard-case tests |
| Chain of Responsibility | Fraud checks must run as a set of independent ordered rules. | Blocked-account, daily-limit and velocity checks are linked in a chain. | `app/application/services/fraud_service.py` | `tests/unit/test_fraud_chain.py`; hard-case tests |
| Observer | Notifications and reconciliation should react to payment changes without payment processing knowing their implementation. | Payment events are dispatched to subscribed handlers through the in-process event bus; the PostgreSQL outbox stores pending work. | `app/infrastructure/event_bus/in_memory.py`; `app/infrastructure/event_bus/outbox.py`; notification/reconciliation services | Event bus, outbox and notification tests |

The Event Bus is process-local. PostgreSQL outbox persistence supports recovery/at-least-once dispatch; it is not a shared RabbitMQ/Kafka broker. See ADR-004.

## 2. Pattern evidence requirements

For **each** pattern, the brief requests: the problem, code before, AI refactoring prompt and answer, team critique, and final code. Use the following structure. Paste the actual pre-pattern code from a real prior commit and provide its real SHA/link. If the team did not create a pre-pattern commit, state that honestly and explain the limitation to the instructor; do not create a fictional old version.

### Adapter

- **Problem:** ElectroCo uses REST/JSON and its own v2 field names/signing; AquaCo uses SOAP-style XML; TopUpNet returns an asynchronous accepted response and later callback. Core payment logic needs one provider-neutral contract.
- **Before-code evidence:** `[Paste actual pre-adapter payment/provider branching and commit SHA. Do not reconstruct.]`
- **AI refactoring prompt:** `Act as a software architect. Refactor the supplied PayLink biller-specific communication so Payment Processing depends on one stable provider-neutral interface. Keep REST/JSON, SOAP-style XML and asynchronous callbacks inside adapters. Preserve Decimal amounts and normalized confirmed/failed/unknown results. Do not change business rules. Return a class/interface diagram, proposed adapter methods, a migration plan and tests.`
- **AI answer summary:** `[Paste/summarize the actual response received by the team.]`
- **Team critique:** Check that response formats, errors, timeout behavior and callback behavior are normalized; reject any solution that leaks provider fields into PaymentService.
- **Final code:** `app/domain/interfaces.py`, `app/infrastructure/billers/adapters.py`, `app/infrastructure/billers/http_adapters.py`.
- **Validation:** Adapter tests in `tests/unit/test_biller_adapters.py` and `tests/unit/test_external_biller_adapters.py`, ElectroCo v2 contract tests, and the TopUpNet callback hard-case test.

### Factory

- **Problem:** The application chooses between in-process adapters for tests and HTTP adapters for deployed mock billers. Construction should not be repeated inside payment business logic.
- **Before-code evidence:** `[Paste actual previous adapter construction/selection code and commit SHA.]`
- **AI refactoring prompt:** `Act as a Python architect. Review the supplied adapter construction code and propose a Factory that selects the configured biller adapter set from BILLER_MODE. Keep provider construction out of PaymentService, validate unknown modes clearly, and include tests for both modes and the configured biller mapping.`
- **AI answer summary:** `[Actual AI response summary.]`
- **Team critique:** Confirm that the Factory does not become a business-rule dispatcher and that configuration errors fail clearly.
- **Final code:** `app/infrastructure/billers/factory.py`, called from `app/main.py`.
- **Validation:** `tests/unit/test_design_pattern_factories.py` and `tests/unit/test_external_biller_adapters.py`; HTTP mock integration smoke.

### Strategy

- **Problem:** The required fee formulas differ by service type and promotions may override standard fees.
- **Before-code evidence:** `[Paste real earlier fee conditional code and commit SHA.]`
- **AI refactoring prompt:** `Act as a Python design-pattern reviewer. Refactor the supplied PayLink fee calculation into Strategy classes for fixed electricity/water, percentage mobile (minimum fee), and tiered internet. Use Decimal only, retain promotion precedence and configuration-driven values, and propose tests for boundaries and rounding. Do not change the stated business rules.`
- **AI answer summary:** `[Actual AI response summary.]`
- **Team critique:** Verify the mobile minimum, internet boundary at 200 EGP, promotion start/end boundaries and Decimal quantization; reject floats or hard-coded configuration scattered through services.
- **Final code:** `app/domain/fee_strategies.py`, `app/application/services/fee_service.py`.
- **Validation:** Fixed/percentage/tiered fee and promotion tests.

### State

- **Problem:** The payment lifecycle allows only transitions specified in section 2.5; Unknown must retain the hold; Completed, Rejected and Refunded are final.
- **Before-code evidence:** `[Paste real previous status-field if/else/switch implementation and commit SHA.]`
- **AI refactoring prompt:** `Act as a software designer. Review the supplied PayLink Payment State implementation against the allowed lifecycle. Use one class per state, block illegal transitions without changing the current state, keep Unknown funds held, and make Completed, Rejected and Refunded terminal. Provide tests for all legal and illegal transitions.`
- **AI answer summary:** `[Actual AI response summary.]`
- **Team critique:** Reject transitions not specified in the brief; verify Failed→Refunded only after hold release and do not allow automatic Unknown refunds.
- **Final code:** `app/domain/state_machine.py`, `app/domain/entities.py`.
- **Validation:** `tests/unit/test_payment_state_machine.py` and `tests/hard_cases/test_required_hard_cases.py`.

### Chain of Responsibility

- **Problem:** A payment must pass blocked-account, daily-limit and velocity checks. Each rule should be independently testable and the first failure should stop processing with a clear reason.
- **Before-code evidence:** `[Paste actual earlier combined fraud conditional and commit SHA.]`
- **AI refactoring prompt:** `Act as a Python developer. Refactor the supplied PayLink fraud validation into a Chain of Responsibility with separate handlers for blocked account, daily amount limit, and velocity. Use configured thresholds, return a clear rejection reason, and include boundary tests (exactly five vs more than five attempts, and basic vs verified daily limits).`
- **AI answer summary:** `[Actual AI response summary.]`
- **Team critique:** Verify rule order, window boundaries, block expiry and correct basic/verified limits. Ensure failed fraud checks do not hold funds.
- **Final code:** `app/application/services/fraud_service.py`.
- **Validation:** Fraud service unit tests and payment rejection hard cases.

### Observer

- **Problem:** Notifications and Reconciliation should respond to payment events without Payment Processing directly depending on their delivery or processing code.
- **Before-code evidence:** `[Paste actual direct notification/reconciliation calls before event publication and commit SHA.]`
- **AI refactoring prompt:** `Act as a distributed-systems engineer. Refactor the supplied payment-completion side effects into an Observer/Event Bus design. Persist an outbox event in the same database transaction, dispatch to idempotent consumers, retry failures, and ensure notification outages never reverse a completed payment. Explain the limitations of a process-local bus and include tests for duplicate dispatch and restart recovery.`
- **AI answer summary:** `[Actual AI response summary.]`
- **Team critique:** Verify the outbox transaction boundary, replay behavior, consumer idempotency and single-process limitation. A process-local bus is not a multi-instance broker.
- **Final code:** `app/infrastructure/event_bus/in_memory.py`, `app/infrastructure/event_bus/outbox.py`, `app/application/services/notification_service.py`, `app/application/services/reconciliation_service.py`.
- **Validation:** Event bus/outbox tests, notification retry test, reconciliation event tests.

## 3. Pattern-to-folder summary

| Pattern | Layer | Main package |
|---|---|---|
| Adapter | Infrastructure | `app/infrastructure/billers/` |
| Factory | Infrastructure | `app/infrastructure/billers/factory.py` |
| Strategy | Domain + Application | `app/domain/fee_strategies.py`, `app/application/services/fee_service.py` |
| State | Domain | `app/domain/state_machine.py` |
| Chain of Responsibility | Application | `app/application/services/fraud_service.py` |
| Observer | Infrastructure + Application | `app/infrastructure/event_bus/`, event consumers |

## 4. Team sign-off fields

- Team member who verified Adapter/Factory: `[name]`
- Team member who verified Strategy/State: `[name]`
- Team member who verified Chain/Observer: `[name]`
- Pull request links: `[actual links]`
- Before-pattern commit SHAs: `[actual SHAs]`
- Final implementation commit SHA/tag: `[actual SHA/tag]`
