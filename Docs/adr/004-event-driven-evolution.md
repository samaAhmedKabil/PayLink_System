# ADR-004: Event-Driven Processing for Notifications and Reconciliation

- **Status:** Accepted (in-process Event Bus selected; durability mechanism must be implemented and tested)
- **Date:** 2026-12-18
- **Decision owners:** All team members
- **Backend:** Python FastAPI
- **Database:** PostgreSQL
- **Event mechanism:** In-process Event Bus
- **Related ADRs:** ADR-001, ADR-002, ADR-003

## 1. Context

The PayLink brief requires Notifications and Reconciliation to evolve through a message broker, event bus, or equivalent service split during Phase 2, with the resulting setup runnable through Docker Compose.

Payment completion should not wait for SMS/push delivery. Reconciliation should process settlement data and compare it with PayLink payment information outside the customer's synchronous payment request. The team has selected an **in-process Event Bus** rather than a separate broker such as RabbitMQ or Kafka.

Because the bus runs inside the FastAPI application process, it is lightweight but is not durable by itself: queued in-memory events can be lost if the process terminates. This ADR therefore distinguishes the in-process dispatcher from the persistent event record needed for recovery.

## 2. Decision drivers

- Payment completion must not depend on successful notification-provider delivery.
- Notifications must follow the required retry policy and eventually be marked undelivered after permitted attempts.
- Reconciliation must run outside the synchronous customer payment request.
- Event handlers must tolerate duplicate delivery.
- Events must be recoverable after an application restart.
- The design must work with the selected FastAPI/PostgreSQL Layered Monolith and Docker Compose without adding an external broker service.

## 3. Considered options

### Option A: Synchronous calls from Payment Processing

Payment Processing directly calls notification delivery and reconciliation work and waits for those operations.

**Advantages**
- Simple control flow.
- Fewer components and no event infrastructure.
- Immediate result from every operation.

**Disadvantages / trade-offs**
- A slow or unavailable notification provider can delay the payment response.
- Secondary-operation failures become coupled to the payment request.
- Reconciliation is a background/batch responsibility and does not belong in the synchronous payment path.

### Option B: In-process Event Bus — selected

Payment Processing publishes domain events to an event dispatcher in the same FastAPI application process. Notifications and Reconciliation register handlers/subscribers to process relevant events. PostgreSQL persists events/outbox records so pending work can be recovered after a process restart.

**Advantages**
- Publisher and handlers are decoupled through event contracts.
- No external broker container or network hop is required.
- Low operational overhead for the selected single-process application.
- Fits Docker Compose because the event dispatcher runs inside the PayLink application container.
- A PostgreSQL outbox can provide a durable record for recovery and retry.

**Disadvantages / trade-offs**
- The bus itself is process-local and consumers cannot be independently deployed or scaled.
- All handlers share the application's runtime and resource limits.
- In-memory events can be lost on process termination unless persisted and replayed from the outbox.
- Multiple FastAPI worker processes each have their own in-process bus; this can cause missed or duplicated handling if the implementation assumes one shared memory queue.

### Option C: External message broker (for example RabbitMQ or Kafka)

Payment Processing publishes events to a separate broker, and Notifications/Reconciliation consume them independently.

**Advantages**
- Broker-managed buffering and delivery features, depending on configuration.
- Consumers can run and scale independently.
- Better fit for multiple application instances and future service extraction.

**Disadvantages / trade-offs**
- Adds another service to configure, secure, monitor, test, and run locally.
- Requires broker-specific retry, retention, dead-letter, and recovery configuration.
- More infrastructure than the team selected for the current project.

## 4. Decision

Use an **in-process Event Bus within the FastAPI application** for asynchronous Notifications and Reconciliation handlers. Use PostgreSQL as the durable store for event publication state.

The intended flow is:

1. Payment Processing changes the authoritative payment state.
2. In the same PostgreSQL transaction, the application records an outbox event representing the committed domain change (for example, `PaymentCompleted` or `PaymentFailed`).
3. An application-managed background dispatcher reads pending outbox records and dispatches them through the in-process Event Bus.
4. Notifications subscribes to relevant payment events and sends SMS/push notifications. It owns notification delivery attempts, retries, and final delivery status.
5. Reconciliation subscribes to relevant payment/settlement events and combines those facts with imported biller settlement files. It owns reconciliation runs, mismatch records, and reports.
6. The dispatcher marks an outbox record as processed only after the relevant handler work has been safely recorded. Handler side effects must be idempotent.

The exact outbox implementation, including row locking/claiming, retry scheduling, and failure status, must be verified in code and tests. Do not rely on an in-memory queue as the only copy of a payment event.

### Proposed event contracts

These are proposed event names and minimum fields; adapt them to the implemented schema.

- `PaymentCompleted`: event ID, payment reference, customer reference, biller reference, bill amount, fee amount, total amount, completion timestamp, and correlation reference.
- `PaymentFailed`: event ID, payment reference, customer reference, biller reference, failure reason/code, total amount, and failure timestamp.
- `SettlementFileReceived`: event ID, biller reference, file/import reference, and received timestamp.

Do not include credentials, secrets, or unnecessary sensitive customer information in event payloads.

### Docker Compose behavior

The local Docker Compose environment should run:

- The PayLink FastAPI application container, which hosts the in-process Event Bus and its dispatcher/handlers.
- PostgreSQL, which stores business data and durable outbox records.
- The required mock biller containers.

There is **no separate RabbitMQ/Kafka broker container** in this selected design. If the implementation later introduces multiple FastAPI worker processes or independent consumer containers, this ADR must be revisited because a process-local bus is not shared across processes.

## 5. Rationale

The in-process Event Bus is consistent with the team's Layered Monolith and avoids introducing broker infrastructure during the project. The PostgreSQL outbox addresses the most important limitation of an in-memory-only dispatcher: the event can be recovered after an application restart. The design keeps Payment Processing authoritative for payment state while allowing Notifications and Reconciliation to react asynchronously.

## 6. Consequences

### Positive consequences

- Notification delivery does not need to be part of the synchronous payment response.
- Notifications and Reconciliation are decoupled from the Payment Processing implementation through event contracts.
- No external broker needs to be deployed or administered.
- PostgreSQL outbox records provide a recovery source for pending events.
- The arrangement is compatible with the current single-application Docker Compose deployment.

### Negative consequences / trade-offs

- The event bus is limited to one application process and shares the app's resources.
- Consumers cannot be independently scaled or deployed.
- Outbox polling, dispatch, retry, and idempotency add implementation complexity.
- Event handling is eventually consistent; notification or reconciliation results may appear after the payment state changes.
- The implementation must be careful with multiple FastAPI workers; an in-process queue is not a distributed coordination mechanism.

## 7. Impact on PayLink

- Add event classes/contracts and an in-process publisher/dispatcher.
- Add a PostgreSQL outbox table or equivalent durable event record.
- Start and stop the dispatcher safely with the FastAPI application lifecycle.
- Keep Notifications and Reconciliation handlers separate from payment API request handlers.
- Add event IDs and idempotency safeguards for consumers.
- Ensure notification failure never reverses a completed payment.
- Configure Docker Compose for the FastAPI application, PostgreSQL, and mock billers; no separate broker service is needed for this selected design.

## 8. Validation criteria

1. A payment can become Completed even when SMS/push delivery fails.
2. Notification delivery follows the required retry policy and is ultimately marked undelivered after permitted attempts.
3. Duplicate dispatch of the same event does not create duplicate notification side effects or duplicate reconciliation records.
4. If the FastAPI process stops after the business transaction commits but before event handling finishes, the pending outbox event is processed after restart.
5. The dispatcher handles handler errors without silently discarding the durable event record.
6. The local Docker Compose setup starts the application, PostgreSQL, and mock billers, and the event handlers can be demonstrated through the application.
7. The configured Uvicorn/FastAPI worker model is compatible with the in-process bus, or the implementation uses a database-backed claiming strategy to coordinate outbox processing safely.

## 9. Review triggers

Replace or supersede this ADR if the team adopts RabbitMQ, Kafka, another shared broker, or separately deployed event consumers. Revisit it if more than one FastAPI worker/process is used and the selected outbox dispatcher cannot safely coordinate event claims and idempotent handling.
