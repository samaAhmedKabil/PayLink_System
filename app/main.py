from contextlib import asynccontextmanager
import asyncio
import logging
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.core.config import settings
from app.core.database import SessionLocal, engine
from app.core.exceptions import (
    ConflictError, InsufficientFundsError, InvalidTransitionError,
    NotFoundError, PayLinkError, ValidationError,
)
from app.domain.entities import PaymentEvent
from app.infrastructure.database.models import Base
from app.infrastructure.billers.factory import BillerAdapterFactory
from app.infrastructure.event_bus.outbox import dispatch_outbox_once
from app.application.services.retry_worker import process_due_payment_retries
from app.infrastructure.event_bus.in_memory import InMemoryEventBus
from app.application.services.seed_service import seed_defaults
from app.application.services.notification_service import NotificationService
from app.application.services.reconciliation_service import ReconciliationEventConsumer
from app.api.routes import (
    admin, billers, callbacks, customers, fees, health, payments,
    reconciliation, reports, support, wallets,
)


logger = logging.getLogger(__name__)


async def _background_worker(app: FastAPI):
    while True:
        try:
            await asyncio.to_thread(
                dispatch_outbox_once, SessionLocal, app.state.event_bus, settings.outbox_batch_size
            )
            await asyncio.to_thread(
                process_due_payment_retries, SessionLocal, app.state.biller_adapters, app.state.event_bus
            )
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Background payment/outbox worker failed")
        await asyncio.sleep(settings.worker_poll_seconds)


@asynccontextmanager
async def lifespan(app: FastAPI):
    if settings.create_schema_on_startup:
        Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_defaults(db)
    finally:
        db.close()

    app.state.biller_adapters = BillerAdapterFactory.create()
    app.state.event_bus = InMemoryEventBus()
    notification_service = NotificationService(SessionLocal)
    reconciliation_consumer = ReconciliationEventConsumer(SessionLocal)
    app.state.event_bus.subscribe(PaymentEvent, notification_service.handle_payment_event)
    app.state.event_bus.subscribe(PaymentEvent, reconciliation_consumer.handle_payment_event)
    app.state.background_worker = asyncio.create_task(_background_worker(app))
    yield
    app.state.background_worker.cancel()
    try:
        await app.state.background_worker
    except asyncio.CancelledError:
        pass
    engine.dispose()

app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="PayLink wallet and bill-payment backend (course project starter).",
    lifespan=lifespan,
)

origins = [item.strip() for item in settings.allowed_origins.split(",") if item.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(PayLinkError)
async def paylink_error_handler(request: Request, exc: PayLinkError):
    if isinstance(exc, NotFoundError):
        status_code = 404
    elif isinstance(exc, ConflictError):
        status_code = 409
    elif isinstance(exc, InsufficientFundsError):
        status_code = 422
    elif isinstance(exc, (ValidationError, InvalidTransitionError)):
        status_code = 422
    else:
        status_code = 400
    return JSONResponse(status_code=status_code, content={"detail": str(exc)})


for router in [
    health.router, customers.router, wallets.router, billers.router,
    payments.router, callbacks.router, admin.router, fees.router, support.router,
    reconciliation.router, reports.router,
]:
    app.include_router(router, prefix=settings.api_prefix)


@app.get("/", tags=["Health"])
def root():
    return {"service": settings.app_name, "docs": "/docs", "health": f"{settings.api_prefix}/health"}
