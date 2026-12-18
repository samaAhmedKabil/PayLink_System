# PayLink Architecture Decision Records

This folder contains the Architecture Decision Records (ADRs) and the architecture quality analysis for PayLink.

## Confirmed team choices

| Area | Team decision |
|---|---|
| Backend | Python with FastAPI |
| Relational database | PostgreSQL |
| Architecture | Layered Monolith |
| Event communication | In-process Event Bus |

These choices were supplied by the team on 2026-12-18. Each ADR distinguishes the selected direction from details that still need to be validated against the code and mock-provider contracts.

## ADR index

| ID | File | Decision area | Status |
|---|---|---|---|
| ADR-001 | [Architecture style](001-architecture-style.md) | FastAPI Layered Monolith with PostgreSQL | Accepted — selected by team |
| ADR-002 | [Module communication](002-module-communication.md) | In-process application-service calls plus in-process events | Accepted — selected approach |
| ADR-003 | [Data ownership](003-data-ownership.md) | Logical ownership in one PostgreSQL database | Proposed ownership map; verify schema |
| ADR-004 | [Event-driven evolution](004-event-driven-evolution.md) | In-process Event Bus for Notifications and Reconciliation | Accepted — outbox/recovery must be implemented and tested |
| ADR-005 | [ElectroCo API v2 boundary](005-electroco-api-v2-boundary.md) | Keep v2 changes in ElectroCo integration | Proposed until mock contract and code are verified |
| — | [Architecture quality analysis](architecture-quality-analysis.md) | Performance, availability, and modifiability | Draft — actual measurements required |

## Important implementation notes

1. The selected architecture is a **Layered Monolith**, not a hexagonal modular monolith or microservices architecture.
2. FastAPI routers should call application services. Domain rules should not depend on FastAPI or PostgreSQL implementation details.
3. Components communicate synchronously through application services when an immediate result is required. They must not directly update another component's owned tables.
4. Notifications and Reconciliation use the **in-process Event Bus**. There is no separate RabbitMQ/Kafka broker in the selected design.
5. An in-memory event bus is not durable. The ADR set recommends persisting outbox events in PostgreSQL in the same transaction as the business state change, then dispatching pending events through the in-process bus. Confirm and test the exact implementation.
6. The event bus is process-local. Confirm the FastAPI/Uvicorn worker configuration; multiple worker processes do not share one in-memory bus.
7. The data ownership map is a proposed baseline. Match it to the final PostgreSQL schema, ER diagram, and actual repository boundaries.
8. ElectroCo API v2 signing and conversion details must come from the supplied mock API contract. Do not invent algorithm, field, header, or rounding rules.
9. Replace all placeholders in the architecture quality analysis with evidence from tests, load tests, CI coverage, and Git diffs.

## ADR status conventions

- **Proposed:** awaiting team approval or implementation confirmation.
- **Accepted:** the team has selected the decision direction.
- **Rejected:** the team considered and rejected the option.
- **Superseded:** a later ADR replaced the decision.

Update an ADR when implementation materially differs from the decision. Do not mark a proposal as implemented unless the repository and tests support that claim.
