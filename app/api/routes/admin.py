from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.api.dependencies import get_adapters
from app.api.schemas.billers import BillerCreate, BillerResponse, BillerUpdate
from app.core.database import get_db
from app.application.services.biller_catalog_service import BillerCatalogService
from app.api.schemas.configuration import ConfigurationUpdate
from app.application.services.configuration_service import ConfigurationService
from app.core.security import require_admin

router = APIRouter(prefix="/admin", tags=["Administration"], dependencies=[Depends(require_admin)])


@router.post("/billers", response_model=BillerResponse, status_code=201)
def create_biller(
    payload: BillerCreate, db: Session = Depends(get_db), adapters: dict = Depends(get_adapters)
):
    return BillerCatalogService(db, adapters).create_biller(
        payload.code, payload.name, payload.service_type, payload.protocol, payload.required_input
    )


@router.patch("/billers/{biller_code}/active", response_model=BillerResponse)
def set_biller_active(
    biller_code: str, active: bool,
    db: Session = Depends(get_db), adapters: dict = Depends(get_adapters),
):
    return BillerCatalogService(db, adapters).set_active(biller_code, active)


@router.post("/notifications/retry-undelivered")
def retry_undelivered_notifications():
    from app.application.services.notification_service import NotificationService
    from app.core.database import SessionLocal
    from app.infrastructure.database.models import AuditLog
    result = NotificationService(SessionLocal).retry_undelivered()
    db = SessionLocal()
    try:
        db.add(AuditLog(
            actor_type="admin", actor_id=None, action="notifications.retry_requested",
            entity_type="notifications", entity_id="undelivered",
            reason=f"Admin requested retry of undelivered notifications: {result}",
        ))
        db.commit()
    finally:
        db.close()
    return result


@router.patch("/billers/{biller_code}", response_model=BillerResponse)
def update_biller(biller_code: str, payload: BillerUpdate, db: Session = Depends(get_db), adapters: dict = Depends(get_adapters)):
    return BillerCatalogService(db, adapters).update_biller(biller_code, payload.model_dump(exclude_unset=True))


@router.get("/configuration")
def list_configuration(db: Session = Depends(get_db)):
    return ConfigurationService(db).list()


@router.patch("/configuration/{key}")
def update_configuration(key: str, payload: ConfigurationUpdate, db: Session = Depends(get_db)):
    return ConfigurationService(db).update(key, payload.value)
