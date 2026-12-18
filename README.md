# PayLink — Phase 2 Backend

PayLink is a coursework bill-payment and wallet backend. Customers can inquire about and pay electricity, water, and mobile services from a digital wallet. The application is implemented with **Python 3.12, FastAPI, PostgreSQL, SQLAlchemy, Alembic, Docker Compose, and an in-process Event Bus** using a **Layered Monolith** architecture.

> **Submission honesty:** This repository contains an implemented coursework solution and automated test suite, but the local environment used to assemble it did not have Docker or the PostgreSQL driver available. SQLite migrations and tests were run locally; the PostgreSQL concurrency test is intentionally skipped unless `TEST_DATABASE_URL` points to a dedicated disposable PostgreSQL test database. Run the Docker/Compose and GitHub Actions checks in your own environment and attach their actual results before submission. Do not report the load target or PostgreSQL integration as passed until you have measured them.

## 1. Implemented scope

- Accounts and wallet registration, top-ups, verification level, ledger-based balances, funds holds/captures/releases, and support-approved refunds.
- Biller catalog management and bill inquiry that returns bill amount, fee, and total.
- Payment lifecycle enforcement: `Initiated`, `FundsHeld`, `SentToBiller`, `Completed`, `Failed`, `Unknown`, `Rejected`, and `Refunded`.
- Idempotency by customer and request key.
- Fee rules: fixed electricity/water fee, percentage mobile fee with minimum, tiered internet fee, and configured promotions.
- Agent commission at the configured rate (default 40% of service fee).
- Fraud validation chain: blocked account, daily limit, and velocity checks.
- Three separately configured mock biller services: ElectroCo REST/JSON v2, AquaCo SOAP-style XML over HTTP, and TopUpNet REST with asynchronous callback. NetCo batch service is optional and is represented as a catalog placeholder.
- Biller status re-query schedule for Unknown payments: first check after 1 minute, then 5 and 15 minutes; unresolved payments wait for reconciliation and remain held.
- SMS/email/push notification simulation with an initial delivery attempt and three retries per channel; failed records are marked undelivered.
- In-process Observer/Event Bus with PostgreSQL outbox persistence and replay of pending events after restart.
- CSV settlement reconciliation and daily totals report. Unknown payments can be resolved from explicit authoritative rows; unlisted Unknown payments are failed/refunded only when the caller marks a settlement complete and provides an explicit UTC period (`period_start` inclusive, `period_end` exclusive). Incomplete files never imply absence, and payments outside the declared period remain untouched.
- Administration/support API-key guards, callback shared-secret validation, and audit records for money movements and administrative actions.
- ElectroCo API v2 conversion from EGP to piasters and HMAC request signing isolated in the ElectroCo adapter.
- More than 20 REST API operations documented automatically by FastAPI OpenAPI.

## 2. Quick start with Docker Compose

### Prerequisites

- Docker Desktop (or Docker Engine) with the Compose plugin.
- Git.

### Start the complete local stack

1. Copy `.env.example` to `.env` (PowerShell: `Copy-Item .env.example .env`; macOS/Linux: `cp .env.example .env`).
2. For local coursework, the example development keys work. Do not reuse them outside local development. Replace the admin, support, callback, and ElectroCo signing secrets before any shared or deployed environment.
3. From the repository root run:

```bash
docker compose up --build
```

Compose starts PostgreSQL, the FastAPI API, and three separately configured mock biller containers. The API container applies Alembic migrations before starting Uvicorn and seeds billers, fees, and default rule configuration.

Open:

- Swagger UI: <http://localhost:8000/docs>
- ReDoc: <http://localhost:8000/redoc>
- API health: <http://localhost:8000/api/v1/health>
- Database health: <http://localhost:8000/api/v1/health/database>
- ElectroCo mock health: <http://localhost:8101/health>
- AquaCo mock health: <http://localhost:8102/health>
- TopUpNet mock health: <http://localhost:8103/health>

Stop the stack with `Ctrl+C`, then:

```bash
docker compose down
```

To delete the local PostgreSQL volume and all development data:

```bash
docker compose down -v
```

The compose file maps PostgreSQL to host port 5432 by default. Set `POSTGRES_HOST_PORT=5433` if another local PostgreSQL service already uses 5432.

## 3. Run locally without Docker

1. Install Python 3.12 and PostgreSQL.
2. Create and activate a virtual environment:

```bash
python -m venv .venv
```

Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

macOS/Linux:

```bash
source .venv/bin/activate
```

3. Install dependencies and configure `.env`:

```bash
pip install -r requirements.txt
```

4. Set `DATABASE_URL` to your local PostgreSQL database and choose one of:
   - `BILLER_MODE=inprocess` to use test-friendly adapters inside the API process.
   - `BILLER_MODE=http` to call mock services at the URLs configured in the environment.
5. Apply migrations and start the API:

```bash
alembic upgrade head
uvicorn app.main:app --reload
```

For local HTTP-mode adapters, start the three mock services in separate terminals with `BILLER_CODE` set to `ELECTROCO`, `AQUACO`, or `TOPUPNET` and ports 8101, 8102, or 8103 respectively. Docker Compose performs this configuration automatically.

## 4. First end-to-end payment walkthrough

Use Swagger UI at <http://localhost:8000/docs>:

1. Register a customer: `POST /api/v1/customers`.
2. Fund the wallet: `POST /api/v1/wallets/customer/{customer_id}/topups`, body `{"amount":"1000.00"}`.
3. List billers: `GET /api/v1/billers`.
4. Inquire about an electricity bill: `POST /api/v1/billers/ELECTROCO/inquiries`, body `{"customer_identifier":"METER-100"}`. The response includes amount due (350.00 EGP), service fee (2.50 EGP), and total (352.50 EGP).
5. Pay the bill: `POST /api/v1/payments`, body:

```json
{
  "customer_id": 1,
  "biller_code": "ELECTROCO",
  "customer_identifier": "METER-100",
  "amount": "350.00",
  "idempotency_key": "electricity-payment-001"
}
```

6. Retrieve the wallet: `GET /api/v1/wallets/customer/{customer_id}`. With a fresh 1,000.00 EGP wallet, the expected available balance after completion is 647.50 EGP and held balance is 0.00 EGP.

### Mock behavior for test scenarios

- **ElectroCo:** ordinary requests are paid; an identifier containing `FAIL` is refused; one containing `TIMEOUT` (but not `TIMEOUT_UNKNOWN`) responds after 12 seconds so the client times out and a later status query can confirm; `TIMEOUT_UNKNOWN` remains unknown. Every API v2 request (inquiry, payment, and status query) carries `X-Request-Timestamp` and `X-Request-Signature`. The mock contract signs `timestamp + newline + HTTP method + newline + request path + newline + exact request body` using HMAC-SHA256. Payment payloads contain `meter_ref`, `amount_piasters`, and `request_id`; inquiries contain `meter_ref` and a unique `request_id`. The mock rejects missing, invalid, or older-than-five-minutes signatures.
- **AquaCo:** responds with XML and normally waits three seconds (configurable). It returns a 120.00 EGP bill and refuses payment amounts above the bill. An account identifier containing `FAIL` is refused; one containing `TIMEOUT` simulates a delay beyond the API timeout.
- **TopUpNet:** returns HTTP 202 `accepted` and posts a callback after `TOPUPNET_CALLBACK_DELAY_SECONDS` (default 120 seconds). Set this to `5` for a faster demo. Set `TOPUPNET_CALLBACK_TWICE=true` to simulate duplicate callback delivery.
- **NetCo:** batch-only catalog placeholder. The brief describes NetCo as optional; a full daily CSV provider integration is not included in the three required live mock services.

## 5. API access and security notes

- `/api/v1/admin/*`, `/api/v1/admin/fees/*`, `/api/v1/reports/*` require `X-API-Key: <ADMIN_API_KEY>`.
- `/api/v1/support/*` and `/api/v1/reconciliation/*` require `X-API-Key: <SUPPORT_API_KEY>`.
- `/api/v1/callbacks/topupnet` requires `X-Callback-Secret: <CALLBACK_SHARED_SECRET>`.
- `POST /api/v1/reconciliation/run` accepts `period_start`, `period_end`, and `complete`. Use ISO-8601 UTC timestamps (for example `2026-12-18T00:00:00Z`). `period_end` is exclusive. `complete=true` requires both bounds and permits unlisted payments inside that period to be treated as absent. Without `complete=true`, unlisted Unknown payments remain held. The CSV upload endpoint accepts the same period parameters as query arguments.
- The customer endpoints in this coursework backend are demonstration endpoints and do not yet implement a customer password/login/token identity system. Do not expose the service publicly or treat an arbitrary `customer_id` as authenticated identity. Add a real identity provider/authentication mechanism before production use.
- Development secrets in `.env.example` and Compose defaults are placeholders. Use unique random secrets in any shared environment. Never commit `.env`.
- The SMS, email and push providers are console simulations. The notification service interface is designed so real providers or failure-injection test doubles can be added, but no external messaging credentials are included.

## 6. Important business rules and data integrity

- Monetary values use Python `Decimal` and SQL `NUMERIC(14,2)`, not binary floating-point.
- Wallet available and held balances are derived from ledger-entry deltas. The wallet table does not store mutable balance totals.
- Funds are held before contacting a biller. A confirmed result captures held funds. A confirmed failure releases them and records the `Failed` then `Refunded` lifecycle transitions.
- An `Unknown` payment is not automatically refunded. Its money remains held until a later status check, callback, or settlement reconciliation resolves the outcome.
- Payment requests are idempotent per customer and idempotency key.
- The PostgreSQL outbox row is created in the same transaction as payment state changes. The in-process dispatcher retries unhandled events; Notification and Reconciliation consumers must remain idempotent because delivery is at-least-once.
- The retry worker checks Unknown payments after 1, 5, and 15 minutes. After three unresolved checks it moves the retry record to `waiting_reconciliation` without releasing held funds.
- Support-approved refunds for already completed payments are recorded as `RefundRequest` records and credit the wallet ledger. `Completed` remains a final payment state; refund status is tracked separately.

## 7. Design patterns implemented

| Pattern | Implementation location | Purpose |
|---|---|---|
| Adapter | `app/infrastructure/billers/adapters.py`, `http_adapters.py` | Normalizes REST/JSON, SOAP-style XML and asynchronous provider behavior behind a common adapter shape. |
| Factory | `app/infrastructure/billers/factory.py` | Creates configured adapter instances for `inprocess` or `http` mode. |
| Strategy | `app/domain/fee_strategies.py`, `app/application/services/fee_service.py` | Encapsulates fixed, percentage and tiered fee algorithms. |
| State | `app/domain/state_machine.py` | One state class per lifecycle state; each state declares permitted next states. |
| Chain of Responsibility | `app/application/services/fraud_service.py` | Runs blocked-account, daily-limit and velocity checks in sequence. |
| Observer | `app/infrastructure/event_bus/in_memory.py` | Payment events notify Notification and Reconciliation consumers. |

The PostgreSQL outbox complements the in-process Event Bus by persisting events before dispatch. It does not turn the bus into Kafka or RabbitMQ and it does not provide cross-process pub/sub.

## 8. Tests, coverage, and linting

Run the tests:

```bash
pytest -q
```

Run domain coverage:

```bash
coverage run --source=app/domain,app/application/services -m pytest -q
coverage report -m --fail-under=70 --include='app/domain/*,app/application/services/*'
```

Run lint and bytecode compilation:

```bash
ruff check app mock_billers tests scripts --select E4,E7,E9,F
python -m compileall -q app mock_billers tests scripts
```

The suite includes tests for idempotency, timeouts/Unknown holds, biller refusal and release, simultaneous wallet-payment behavior (PostgreSQL-only test), notification provider failure and retries, duplicate callbacks, settlement mismatch, new biller extension, retry schedule, refund approval, dynamic configuration, outbox persistence, API inquiry totals, adapter protocols, fee strategies, state classes, fraud chain, and agent commission.

The PostgreSQL concurrency test is skipped unless `TEST_DATABASE_URL` is set to a dedicated PostgreSQL test database. **It drops and recreates all tables in that database. Never point it at a database containing data you need.** GitHub Actions provides a disposable PostgreSQL service for this test.

Validation performed for the current source package on **2026-12-18**:

- `pytest -q`: **48 passed, 1 skipped**. The skipped test is the PostgreSQL-only concurrent wallet test, which requires `TEST_DATABASE_URL` to point to a disposable PostgreSQL database.
- Coverage across `app/domain` plus `app/application/services`: **79%** using the command above.
- New regression tests cover HMAC signing on ElectroCo inquiry, payment and status requests; rejection of unsigned mock requests; settlement-period boundaries; and an actual payment through a newly registered biller.
- The suite was run with the repository's SQLite test fixture. Docker, a live PostgreSQL server, the PostgreSQL concurrency test, Ruff, GitHub Actions, and the 100-payments/second target were **not executed in this environment**. Treat them as pending external verification, not as passed.

These test results are reproducible package-preparation evidence, not a substitute for the team's clean-clone, PostgreSQL, Docker Compose and GitHub Actions runs. Record those results in `docs/QUALITY_AND_TEST_MATRIX.md` after execution.

### Reconciliation period safety

To reconcile an authoritative complete settlement for a period, pass explicit UTC bounds and set `complete` to `true`:

```json
{
  "biller_code": "ELECTROCO",
  "period_start": "2026-12-18T00:00:00Z",
  "period_end": "2026-12-19T00:00:00Z",
  "complete": true,
  "rows": []
}
```

`period_start` is inclusive and `period_end` is exclusive. Only Unknown and Completed payments created within that period can be resolved/flagged as absent. An incomplete file must use `complete: false` (the default); entries present in the file can still be matched, but an unlisted Unknown payment remains held. The CSV upload endpoint receives `period_start`, `period_end`, and `complete` as query parameters.

## 9. Performance test

The project brief's performance target is 100 payments per second for one minute. Because the configured fraud rule allows no more than five payments from one customer in 60 seconds, use a pool of at least 1,200 test customers for 6,000 requests.

Create disposable test customers and fund them:

```bash
python scripts/prepare_load_test.py --count 1200 --initial-balance 1800.00 --output load-test-customer-ids.txt
```

Then run the load test:

```bash
python scripts/load_test.py --customer-ids-file load-test-customer-ids.txt --rps 100 --seconds 60 --amount 350.00
```

Record the printed throughput, mean latency, p95 latency, and failed request count in `docs/QUALITY_AND_TEST_MATRIX.md`. Do not claim the target is met unless the measured successful throughput is at least 100 payments/second for the full minute. Remove the temporary customer IDs file after the test; consider cleaning up the disposable test records using a database reset.

## 10. Database migrations

Migrations are stored in `alembic/versions/`.

```bash
alembic upgrade head
```

When models change, create a migration, inspect it, and apply it:

```bash
alembic revision --autogenerate -m "describe change"
alembic upgrade head
```

Do not rely on `Base.metadata.create_all` for shared or submitted environments; migrations are the schema source of truth.

## 11. Deployment and CI/CD

- `Dockerfile` builds the API application image.
- `mock_billers/Dockerfile` builds the mock biller image used by the three separately configured biller containers.
- `docker-compose.yml` runs PostgreSQL, API, ElectroCo, AquaCo and TopUpNet.
- `.github/workflows/ci.yml` compiles, lints, tests with a PostgreSQL service, checks domain coverage, migrates the database, builds the images, starts Compose, and runs `scripts/smoke_test.py`.
- The `deploy-local-on-main` job uses a **self-hosted GitHub Actions runner** with Docker installed. Configure that runner on the machine where local deployment is required. Without a configured self-hosted runner, that deployment job cannot run.
- `scripts/deploy-local.sh` deploys and checks health; `scripts/rollback-local.sh` restores the previously recorded image tag.

## 12. Documentation to complete before submitting

- `docs/adr/`: architecture decisions. Confirm that statuses and consequences still match the final code.
- `docs/prompt-log.md`: prepared draft. Replace examples/placeholders with actual prompts, tools, dates, outputs, and genuine accepted/fixed/rejected verdicts. Do not submit illustrative entries as actual history.
- `docs/PATTERN_CATALOGUE.md`: pattern mapping and required evidence for each pattern. Add the real before/after code excerpts and the team's actual AI refactoring prompts and critiques.
- `docs/TDD_EVIDENCE_TEMPLATE.md`: insert real commit SHAs proving failing test -> implementation -> refactor for at least three features. Do not fabricate commit history.
- `docs/QUALITY_AND_TEST_MATRIX.md`: insert actual PostgreSQL, Docker, load, coverage and failure-test evidence from your environment.
- `docs/DEPLOYMENT_COMPARISON.md`: qualitative comparison; insert provider-specific estimates from current quotes if your instructor expects monetary estimates.
- `docs/DEMO_SCRIPT.md`: suggested eight-minute demonstration sequence.

## 13. Scope limitations to state honestly

- Customer registration and wallet/payment routes are coursework demo endpoints; customer identity authentication is not implemented.
- SMS, email and push delivery use a console provider simulation, not live external messaging gateways.
- Mock biller transaction state is held in mock-server process memory; restarting a mock container clears its demo transactions.
- NetCo's daily CSV service is optional in the brief and remains a catalog/batch placeholder rather than a fully runnable external mock service.
- Actual Docker Compose startup, PostgreSQL concurrency, GitHub Actions, self-hosted deployment, and the 100 TPS target must be verified in the team's environment.

For the detailed package map, see `docs/APP_CODE_MAP.md`. Before submission, review `docs/SUBMISSION_READINESS.md` for verified results and outstanding environment/evidence tasks.
