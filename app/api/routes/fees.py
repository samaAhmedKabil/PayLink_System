from datetime import datetime, timezone
from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.api.schemas.fees import FeeConfigurationUpdate
from app.core.database import get_db
from app.core.exceptions import NotFoundError, ValidationError
from app.infrastructure.database.models import FeeConfiguration, AuditLog
from app.core.security import require_admin

router = APIRouter(prefix="/admin/fees", tags=["Fees and configuration"], dependencies=[Depends(require_admin)])


@router.get("")
def list_fee_configurations(db: Session = Depends(get_db)):
    return list(db.scalars(select(FeeConfiguration).order_by(FeeConfiguration.service_type)).all())


@router.patch("/{service_type}")
def update_fee_configuration(
    service_type: str, payload: FeeConfigurationUpdate, db: Session = Depends(get_db)
):
    config = db.scalar(select(FeeConfiguration).where(FeeConfiguration.service_type == service_type))
    if not config:
        raise NotFoundError("Fee configuration not found")
    values = payload.model_dump(exclude_unset=True)
    for date_field in ("promotion_start", "promotion_end"):
        if values.get(date_field):
            parsed = datetime.fromisoformat(values[date_field].replace("Z", "+00:00"))
            # Treat an explicitly timezone-naive admin value as UTC; persist aware values.
            values[date_field] = parsed.replace(tzinfo=timezone.utc) if parsed.tzinfo is None else parsed.astimezone(timezone.utc)
    effective_start = values.get("promotion_start", config.promotion_start)
    effective_end = values.get("promotion_end", config.promotion_end)
    effective_biller = values.get("promotion_biller_code", config.promotion_biller_code)
    if (effective_start is None) != (effective_end is None):
        raise ValidationError("Promotion start and end must be configured together")
    if effective_start and effective_end:
        start_utc = effective_start.replace(tzinfo=timezone.utc) if effective_start.tzinfo is None else effective_start.astimezone(timezone.utc)
        end_utc = effective_end.replace(tzinfo=timezone.utc) if effective_end.tzinfo is None else effective_end.astimezone(timezone.utc)
        if start_utc >= end_utc:
            raise ValidationError("Promotion start must be earlier than promotion end")
        if not effective_biller:
            raise ValidationError("Promotion biller code is required when a promotion period is configured")
    for key, value in values.items():
        setattr(config, key, value)
    db.add(AuditLog(
        actor_type="admin", actor_id=None, action="fee_configuration.updated",
        entity_type="fee_configuration", entity_id=service_type,
        reason=f"Updated fee configuration fields: {', '.join(values.keys())}",
    ))
    db.commit()
    db.refresh(config)
    return config
