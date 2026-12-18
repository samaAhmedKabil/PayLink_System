from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.api.dependencies import get_adapters, get_event_bus
from app.api.schemas.payments import PaymentResponse, TopUpNetCallback
from app.core.database import get_db
from app.core.security import require_callback_secret
from app.application.services.payment_service import PaymentService

router = APIRouter(tags=["Biller callbacks"])


@router.post("/callbacks/topupnet", response_model=PaymentResponse, dependencies=[Depends(require_callback_secret)])
def topupnet_callback(
    payload: TopUpNetCallback, db: Session = Depends(get_db),
    adapters: dict = Depends(get_adapters), event_bus=Depends(get_event_bus),
):
    return PaymentService(db, adapters, event_bus).process_topupnet_callback(
        payload.payment_reference, payload.result, payload.external_reference, payload.callback_id
    )
