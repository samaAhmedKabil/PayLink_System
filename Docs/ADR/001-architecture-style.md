# ADR-001: Architecture Style for PayLink

- **Status:** Accepted (team-selected architecture; validate against the implementation)
- **Date:** 2026-12-18
- **Decision owners:** All team members
- **Selected backend:** Python with FastAPI
- **Selected database:** PostgreSQL
- **Decision:** Layered Monolith
- **Related requirements:** PayLink Student Brief, sections 3.1, 3.4 and Phase 2 deliverables

## 1. Context

PayLink is a backend system that allows customers and agents to pay electricity, water, mobile top-up, and internet bills from digital wallets. The system contains several business capabilities: Accounts and Wallet, Biller Catalog, Payment Processing, Biller Integration, Fees and Commissions, Notifications, Fraud Checks, and Reconciliation.

The application must preserve financial correctness, prevent duplicate charges and negative balances, handle unavailable or slow billers, and support changes to external biller APIs. It must also be straightforward for a three-member team to develop, test, run locally, and deploy using Docker Compose and GitHub Actions.

The team has selected Python with FastAPI, PostgreSQL as the relational database, and a Layered Monolith as the architecture style. This ADR records that choice and the intended separation of responsibilities.

## 2. Decision drivers

- Clear separation between HTTP/API handling, application workflows, business rules, and infrastructure concerns.
- Safe handling of wallet holds, charges, releases, refunds, and audit records.
- Isolation of external biller protocols and provider-specific changes.
- Testability of business rules without depending on live biller systems.
- A manageable deployment model for the team and project schedule.
- Compatibility with PostgreSQL, Docker Compose, and the required CI/CD pipeline.

## 3. Considered options

### Option A: Layered Monolith — selected

Run one deployable FastAPI application and organize it into layers. A typical dependency direction is API/presentation -> application/services -> domain, with infrastructure components implementing persistence and external integrations used by the application layer through controlled interfaces.

**Advantages**
- Simple to run and deploy as one application.
- Clear separation of HTTP concerns, use cases, business rules, and technical details.
- Lower operational complexity than a distributed system.
- Fits FastAPI and PostgreSQL and is practical for a small team.
- Allows unit tests for business logic and integration tests for database/API behavior.

**Disadvantages / trade-offs**
- The application is deployed as one unit, so independent scaling and deployment of individual capabilities are limited.
- If dependency rules are not enforced, service layers can become tightly coupled or turn into a large collection of business logic.
- A process-level failure can affect multiple capabilities.

### Option B: Hexagonal Modular Monolith

Run one deployable application, but organize each business capability around ports and adapters, with explicit boundaries between modules and external technologies.

**Advantages**
- Strong isolation between business rules and infrastructure.
- Good testability using ports and fake adapters.
- Provider-specific integration changes can be confined to adapters.

**Disadvantages / trade-offs**
- More initial structure and interface design than the selected layered approach.
- The team must consistently enforce module boundaries and dependency rules.
- The application still shares one deployment unless capabilities are extracted later.

### Option C: Microservices

Deploy business capabilities as separate services that communicate over network APIs or messaging infrastructure.

**Advantages**
- Independent deployment and scaling.
- Stronger runtime isolation when correctly operated.

**Disadvantages / trade-offs**
- Adds network failures, distributed tracing, service-to-service security, deployment, and monitoring complexity.
- Financial workflows that span wallet and payment capabilities require careful distributed consistency mechanisms.
- Higher operational overhead than needed for the initial project.

## 4. Decision

Adopt a **Layered Monolith implemented with Python and FastAPI**, using **PostgreSQL** as the relational database.

The application should have the following logical layers. The exact Python package names may be adapted to the repository, but the responsibilities and dependency direction should remain clear.

1. **Presentation / API layer** — FastAPI routers, request/response schemas, HTTP status mapping, authentication/authorization entry points, and input validation at the API boundary. It must not contain payment or wallet business rules.
2. **Application / Service layer** — use-case orchestration, transaction coordination, calls between business capabilities, and application-level workflows such as paying a bill or processing a callback.
3. **Domain layer** — business entities, value objects, lifecycle rules, fee/fraud policies, and core business invariants. It should not depend on FastAPI or database-specific implementation details.
4. **Infrastructure layer** — PostgreSQL persistence/repositories, database session and transaction integration, external biller adapters, notification-provider clients, event-bus implementation, and technical configuration.

The application will be one main deployable backend. Business capabilities should still be identifiable within the relevant layer (for example, payment, wallet, biller catalog, fees, notifications, fraud, and reconciliation). Cross-capability operations should use documented service functions/interfaces rather than reaching into another capability's internal persistence code.

## 5. Rationale

The Layered Monolith matches the team's confirmed choice and provides a practical balance between understandable structure and manageable deployment. FastAPI supplies the HTTP/API layer, while PostgreSQL provides relational persistence and transaction support. The team can test domain and application behavior without introducing the operational complexity of independently deployed services.

The design also supports the required biller integration boundary: provider-specific request formatting, response mapping, and API-version details belong in the integration/infrastructure layer, not in payment business rules.

## 6. Consequences

### Positive consequences

- One application is straightforward to run locally and in Docker Compose.
- Responsibilities are separated between API handling, application workflows, business logic, and technical infrastructure.
- Domain and application tests can use controlled dependencies and mock billers.
- PostgreSQL transactions can protect related wallet, payment, ledger, and audit updates.
- The selected architecture is realistic for the team's scope and schedule.

### Negative consequences / trade-offs

- The backend is a shared deployment and runtime failure boundary.
- Individual capabilities cannot be independently deployed or scaled without later architectural changes.
- Layer boundaries must be maintained through code review and tests; the architecture does not enforce them automatically.
- Infrastructure-heavy application services can become difficult to test if dependencies are not injected cleanly.

## 7. Impact on PayLink

- FastAPI routers should call application services rather than implementing business workflows themselves.
- Domain rules should not import FastAPI request/response objects or directly execute SQL.
- PostgreSQL access should be centralized in infrastructure/repository code and coordinated through explicit application transactions.
- External biller protocol details should stay in the Biller Integration infrastructure boundary.
- Notifications and Reconciliation should consume payment-related events using the in-process event bus described in ADR-004.
- Docker Compose should run the FastAPI application, PostgreSQL, and the required mock billers. No external message-broker container is selected by this ADR set.

## 8. Validation criteria

1. The application starts through the documented Docker Compose command.
2. FastAPI endpoints delegate use cases to application services.
3. Business rules can be tested without starting the HTTP server or contacting real billers.
4. PostgreSQL integration tests verify transaction and persistence behavior.
5. Biller-specific protocol details are isolated from payment-domain rules.
6. The required payment hard-case tests pass and domain-logic coverage exceeds the project threshold.

## 9. Review triggers

Revisit this decision if the application becomes difficult to scale or deploy as one unit, if independent teams need independent releases, or if operational evidence shows that a capability needs runtime isolation. Do not introduce microservices solely for the sake of using them; record the evidence and trade-offs in a superseding ADR if the architecture changes.
