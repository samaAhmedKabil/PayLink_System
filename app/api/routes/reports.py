from datetime import datetime, timezone
from decimal import Decimal
from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.infrastructure.database.models import Commission, Payment

from app.core.security import require_admin

router = APIRouter(prefix="/reports", tags=["Reports"], dependencies=[Depends(require_admin)])


@router.get("/daily-totals")
def daily_totals(db: Session = Depends(get_db)):
    now = datetime.now(timezone.utc)
    start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    payments = list(db.scalars(select(Payment).where(Payment.created_at >= start)).all())
    successful = [p for p in payments if p.status == "Completed"]
    failures = {}
    from app.infrastructure.database.models import Biller
    billers = {row.id: row.code for row in db.scalars(select(Biller)).all()}
    for payment in payments:
        if payment.status in {"Failed", "Refunded", "Rejected"}:
            code = billers.get(payment.biller_id, "UNKNOWN")
            failures[code] = failures.get(code, 0) + 1
    fees = sum((Decimal(p.fee) for p in successful), Decimal("0.00"))
    commission_total = db.scalar(
        select(func.coalesce(func.sum(Commission.amount), 0)).where(Commission.created_at >= start)
    ) or Decimal("0.00")
    return {
        "date": start.date().isoformat(),
        "total_payments": len(payments),
        "completed_payments": len(successful),
        "fees_earned_egp": fees,
        "commissions_paid_egp": Decimal(commission_total),
        "failures_by_biller": failures,
    }
