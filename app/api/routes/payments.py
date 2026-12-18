from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.api.dependencies import get_adapters, get_event_bus
from app.api.schemas.payments import PaymentCreate, PaymentResponse
from app.core.database import get_db
from app.application.services.payment_service import PaymentService

router = APIRouter(tags=["Payments"])


@router.post("/payments", response_model=PaymentResponse, status_code=201)
def make_payment(
    payload: PaymentCreate,
    db: Session = Depends(get_db),
    adapters: dict = Depends(get_adapters),
    event_bus=Depends(get_event_bus),
):
    return PaymentService(db, adapters, event_bus).create_payment(
        customer_id=payload.customer_id,
        biller_code=payload.biller_code,
        customer_identifier=payload.customer_identifier,
        amount=payload.amount,
        idempotency_key=payload.idempotency_key,
        agent_id=payload.agent_id,
    )


@router.get("/payments/{payment_id}", response_model=PaymentResponse)
def get_payment(
    payment_id: int, db: Session = Depends(get_db),
    adapters: dict = Depends(get_adapters), event_bus=Depends(get_event_bus),
):
    return PaymentService(db, adapters, event_bus).get_payment(payment_id)


@router.get("/customers/{customer_id}/payments", response_model=list[PaymentResponse])
def customer_payment_history(
    customer_id: int, limit: int = 50, db: Session = Depends(get_db),
    adapters: dict = Depends(get_adapters), event_bus=Depends(get_event_bus),
):
    return PaymentService(db, adapters, event_bus).list_customer_payments(customer_id, limit)
