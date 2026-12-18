# `app/` package

This is the PayLink FastAPI Layered Monolith application. See [`../docs/APP_CODE_MAP.md`](../docs/APP_CODE_MAP.md) for a detailed explanation of every application layer, service, route group, integration, and design pattern.

- `api/` receives and validates HTTP requests.
- `application/` coordinates business use cases.
- `domain/` contains payment lifecycle states, fee strategies, value objects, and interfaces.
- `infrastructure/` implements PostgreSQL persistence, biller adapters, the factory, notification provider, and event bus/outbox.
- `core/` contains configuration, database setup, shared exceptions, and API-key checks.
