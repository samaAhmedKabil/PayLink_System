from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.api.dependencies import get_adapters, get_event_bus
from app.api.schemas.payments import PaymentResponse
from app.api.schemas.refunds import RefundReview, RefundRequestResponse
from app.application.services.refund_service import RefundService
from app.application.services.payment_service import PaymentService
from app.core.database import get_db
from app.core.exceptions import NotFoundError
from app.infrastructure.database.models import AuditLog, Customer, PaymentAttempt, RefundRequest
from app.core.security import require_support

router = APIRouter(prefix="/support", tags=["Support"], dependencies=[Depends(require_support)])


@router.get("/payments/{reference}", response_model=PaymentResponse)
def search_payment(
    reference: str, db: Session = Depends(get_db),
    adapters: dict = Depends(get_adapters), event_bus=Depends(get_event_bus),
):
    return PaymentService(db, adapters, event_bus).search_by_reference(reference)


@router.post("/customers/{customer_id}/block")
def block_customer(customer_id: int, db: Session = Depends(get_db)):
    customer = db.get(Customer, customer_id)
    if not customer:
        raise NotFoundError("Customer not found")
    customer.is_blocked = True
    db.add(AuditLog(
        actor_type="support", actor_id=None, action="customer.blocked",
        entity_type="customer", entity_id=str(customer_id), reason="Blocked by support employee",
    ))
    db.commit()
    return {"customer_id": customer_id, "is_blocked": True}


@router.post("/customers/{customer_id}/unblock")
def unblock_customer(customer_id: int, db: Session = Depends(get_db)):
    customer = db.get(Customer, customer_id)
    if not customer:
        raise NotFoundError("Customer not found")
    customer.is_blocked = False
    customer.blocked_until = None
    db.add(AuditLog(
        actor_type="support", actor_id=None, action="customer.unblocked",
        entity_type="customer", entity_id=str(customer_id), reason="Unblocked by support employee",
    ))
    db.commit()
    return {"customer_id": customer_id, "is_blocked": False}


@router.get("/payments/{reference}/history")
def payment_history(reference: str, db: Session = Depends(get_db)):
    payment = PaymentService(db, {}, None).search_by_reference(reference)
    attempts = list(db.scalars(select(PaymentAttempt).where(PaymentAttempt.payment_id == payment.id).order_by(PaymentAttempt.created_at)).all())
    audit = list(db.scalars(select(AuditLog).where(AuditLog.entity_type == "payment", AuditLog.entity_id == str(payment.id)).order_by(AuditLog.created_at)).all())
    return {"payment": payment, "attempts": attempts, "audit": audit}


@router.post("/refund-requests/{request_id}/approve", response_model=RefundRequestResponse)
def approve_refund(request_id: int, payload: RefundReview, db: Session = Depends(get_db)):
    return RefundService(db).approve(request_id, payload.reviewer, payload.reason)


@router.post("/refund-requests/{request_id}/reject", response_model=RefundRequestResponse)
def reject_refund(request_id: int, payload: RefundReview, db: Session = Depends(get_db)):
    return RefundService(db).reject(request_id, payload.reviewer, payload.reason)


@router.get("/refund-requests", response_model=list[RefundRequestResponse])
def list_refund_requests(status: str = "pending", db: Session = Depends(get_db)):
    return list(db.scalars(select(RefundRequest).where(RefundRequest.status == status).order_by(RefundRequest.requested_at)).all())
