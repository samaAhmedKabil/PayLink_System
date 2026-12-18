from datetime import datetime
from fastapi import APIRouter, Depends, File, Query, UploadFile
from sqlalchemy.orm import Session
from app.api.dependencies import get_adapters, get_event_bus
from app.api.schemas.payments import ReconciliationRequest
from app.core.database import get_db
from app.core.security import require_support
from app.application.services.reconciliation_service import ReconciliationService

router = APIRouter(prefix="/reconciliation", tags=["Reconciliation"], dependencies=[Depends(require_support)])


@router.post("/run")
def run_reconciliation(
    payload: ReconciliationRequest, db: Session = Depends(get_db),
    adapters: dict = Depends(get_adapters), event_bus=Depends(get_event_bus),
):
    rows = [row.model_dump() for row in payload.rows]
    return ReconciliationService(db, adapters, event_bus).reconcile(
        payload.biller_code, rows,
        period_start=payload.period_start,
        period_end=payload.period_end,
        complete=payload.complete,
    )


@router.post("/upload-csv")
async def upload_settlement_csv(
    biller_code: str,
    file: UploadFile = File(...),
    period_start: datetime | None = Query(default=None),
    period_end: datetime | None = Query(default=None),
    complete: bool = Query(default=False),
    db: Session = Depends(get_db),
    adapters: dict = Depends(get_adapters), event_bus=Depends(get_event_bus),
):
    if not file.filename or not file.filename.lower().endswith(".csv"):
        from app.core.exceptions import ValidationError
        raise ValidationError("Upload a .csv settlement file")
    content = (await file.read()).decode("utf-8-sig")
    return ReconciliationService(db, adapters, event_bus).reconcile_csv(
        biller_code, content, period_start=period_start,
        period_end=period_end, complete=complete,
    )
