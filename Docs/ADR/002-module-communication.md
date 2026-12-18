# ADR-002: Communication Between PayLink Components

- **Status:** Accepted (communication approach selected; validate against implementation)
- **Date:** 2026-12-18
- **Decision owners:** All team members
- **Backend:** Python FastAPI
- **Architecture:** Layered Monolith
- **Related ADRs:** ADR-001, ADR-003, ADR-004

## 1. Context

A bill payment requires several PayLink capabilities to cooperate. Payment Processing coordinates bill inquiry/payment steps, fee calculation, fraud checks, wallet holds, biller submission, result handling, and notifications. External billers use different protocols and response patterns. Some operations need an immediate result, while other work can happen asynchronously after the payment result is known.

The team has selected a Layered Monolith. Components running within the same FastAPI application do not need to call one another over HTTP. The communication design must preserve clear responsibilities without allowing every component to access every repository or database table.

## 2. Decision drivers

- Keep core payment and financial operations explicit and synchronous where an immediate result is required.
- Avoid unnecessary network calls between components in one application process.
- Keep API, application, domain, and infrastructure responsibilities separated.
- Support REST/JSON, SOAP-style XML, and asynchronous callback interactions with external billers.
- Support asynchronous Notifications and Reconciliation processing through the selected in-process Event Bus.
- Make errors, retries, and duplicate callbacks/events observable and testable.

## 3. Considered options

### Option A: Direct calls to internal classes and repositories without boundaries

Any component may call another component's concrete implementation or directly access its tables.

**Advantages**
- Quick to start and requires few abstractions.
- Easy to write small initial prototypes.

**Disadvantages / trade-offs**
- Creates tight coupling to implementation details.
- Makes data ownership and transaction responsibility unclear.
- Changes to persistence code can affect unrelated features.
- Makes isolated testing and later maintenance harder.

### Option B: In-process calls through application services/interfaces — selected for request/response work

The application layer calls the public service/use-case entry point of another capability when it needs a result immediately. A component does not access another capability's private repository directly.

**Advantages**
- Low latency and no internal HTTP/network overhead.
- Simple to operate inside one FastAPI process.
- Explicit service contracts are easy to mock and test.
- Suitable for wallet holds, fee quotes, fraud decisions, and biller submission results.

**Disadvantages / trade-offs**
- Synchronous dependencies can increase request latency.
- A failing or slow dependency can affect the current workflow unless timeout and exception policies are applied.
- The team must maintain clear service boundaries and avoid circular dependencies.

### Option C: REST calls between all internal components

Every capability exposes an HTTP endpoint and uses network requests to communicate with other capabilities, even though they are deployed together.

**Advantages**
- Explicit network contracts.
- Could support future service separation.

**Disadvantages / trade-offs**
- Adds latency, network failure modes, and internal API security/monitoring work without a clear need in a single-process monolith.
- Makes local development and transaction coordination more complicated.

### Option D: Event-driven communication for every interaction

All components publish and consume events, including operations where the payment workflow needs an immediate response.

**Advantages**
- Reduces direct dependencies and supports asynchronous processing.

**Disadvantages / trade-offs**
- Not every payment step can be asynchronous; the payment workflow needs immediate validation and wallet/biller outcomes.
- Eventual consistency complicates user-facing responses and financial coordination.
- Duplicate delivery, ordering, and recovery must be handled.

## 4. Decision

Use a **hybrid in-process approach** within the Layered Monolith:

1. Use direct calls through public application services/interfaces for operations that need an immediate answer.
2. Do not let one capability directly modify another capability's owned tables or call its private repository.
3. Use the **in-process Event Bus** for asynchronous event handlers, especially Notifications and Reconciliation, as detailed in ADR-004.
4. Use external HTTP calls only at the integration boundary when communicating with mock billers or notification providers.
5. Receive TopUpNet callbacks through a FastAPI integration endpoint, validate and deduplicate the callback, then invoke the relevant application use case to update the payment outcome.

Examples of synchronous operations include requesting a fee calculation, evaluating fraud rules, placing a wallet hold, and submitting a payment to a biller. Examples of event-driven work include sending a notification after payment completion/failure and processing relevant payment/settlement events for reconciliation.

## 5. Rationale

The selected approach is consistent with a single-process FastAPI monolith. Calls that need immediate outcomes remain straightforward service-to-service calls, while Notifications and Reconciliation use events so their processing does not have to be part of the customer's synchronous payment request. This avoids both unrestricted repository access and unnecessary internal REST endpoints.

## 6. Consequences

### Positive consequences

- The payment workflow is easier to trace and test.
- Internal calls avoid network overhead.
- Service interfaces make component dependencies visible.
- Event handlers can process secondary work after the payment state has changed.
- External provider protocols remain behind integration boundaries.

### Negative consequences / trade-offs

- A synchronous application-service chain can still fail or become slow; exceptions, timeouts, and transaction boundaries need explicit handling.
- An in-process event bus is not a distributed broker and does not independently scale or survive process loss by itself.
- Event handlers must be idempotent because a durable outbox may re-dispatch an event after a restart.
- Care is needed to prevent circular service dependencies.

## 7. Impact on PayLink

- FastAPI routers call application services.
- Application services coordinate use cases and call other components through public functions/interfaces.
- Repositories remain within infrastructure and are accessed by their owning application/domain capability.
- Biller Integration contains outbound clients/adapters and the callback endpoint.
- The in-process Event Bus is initialized and shut down with the FastAPI application lifecycle.
- Event publication and recovery details are defined in ADR-004.

## 8. Validation criteria

1. No internal component calls another component's private repository directly.
2. Cross-component synchronous calls use documented application interfaces.
3. Payment processing can be tested with fake application-service dependencies and mock biller adapters.
4. Duplicate TopUpNet callbacks do not create duplicate payment completion or charges.
5. Notification-provider failure does not reverse a completed payment.
6. Event handlers can be restarted/replayed from the persistence mechanism selected in ADR-004.

## 9. Review triggers

Revisit this decision if modules become separately deployed services, if internal synchronous dependencies cause measurable latency or availability problems, or if the in-process event mechanism no longer meets recovery/throughput requirements.
