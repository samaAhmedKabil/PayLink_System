from sqlalchemy import select
from sqlalchemy.orm import Session
from app.core.exceptions import ConflictError, NotFoundError, ValidationError
from app.infrastructure.database.models import AuditLog, Biller, BillerService
from app.infrastructure.billers.adapters import InquiryResult


class BillerCatalogService:
    def __init__(self, db: Session, adapters: dict):
        self.db = db
        self.adapters = adapters

    def list_active(self) -> list[Biller]:
        return list(self.db.scalars(select(Biller).where(Biller.active.is_(True)).order_by(Biller.name)).all())

    def get_by_code(self, code: str) -> Biller:
        biller = self.db.scalar(select(Biller).where(Biller.code == code.upper()))
        if not biller:
            raise NotFoundError("Biller not found")
        if not biller.active:
            raise ValidationError("Biller is currently disabled")
        return biller

    def create_biller(self, code: str, name: str, service_type: str, protocol: str, required_input: str) -> Biller:
        normalized = code.upper()
        if self.db.scalar(select(Biller).where(Biller.code == normalized)):
            raise ConflictError("Biller code already exists")
        biller = Biller(code=normalized, name=name, service_type=service_type, protocol=protocol, active=True)
        biller.services.append(BillerService(
            code=f"{normalized}_SERVICE", name=name, required_input=required_input,
        ))
        self.db.add(biller)
        self.db.flush()
        self.db.add(AuditLog(
            actor_type="admin", actor_id=None, action="biller.created",
            entity_type="biller", entity_id=str(biller.id),
            reason=f"Created biller {normalized} ({protocol})",
        ))
        self.db.commit()
        self.db.refresh(biller)
        return biller

    def set_active(self, code: str, active: bool) -> Biller:
        biller = self.db.scalar(select(Biller).where(Biller.code == code.upper()))
        if not biller:
            raise NotFoundError("Biller not found")
        biller.active = active
        self.db.add(AuditLog(
            actor_type="admin", actor_id=None, action="biller.activated" if active else "biller.disabled",
            entity_type="biller", entity_id=str(biller.id),
            reason=f"Biller {biller.code} active set to {active}",
        ))
        self.db.commit()
        self.db.refresh(biller)
        return biller

    def inquire(self, code: str, customer_identifier: str) -> InquiryResult:
        biller = self.get_by_code(code)
        adapter = self.adapters.get(biller.code)
        if not adapter:
            raise ValidationError("No integration adapter is registered for this biller")
        return adapter.inquire(customer_identifier)

    def update_biller(self, code: str, values: dict) -> Biller:
        biller = self.db.scalar(select(Biller).where(Biller.code == code.upper()))
        if not biller:
            raise NotFoundError("Biller not found")
        allowed = {"name", "service_type", "protocol", "active"}
        for key, value in values.items():
            if key in allowed and value is not None:
                setattr(biller, key, value)
        service = self.db.scalar(select(BillerService).where(BillerService.biller_id == biller.id))
        if service:
            if values.get("required_input") is not None:
                service.required_input = values["required_input"]
            if values.get("min_amount") is not None:
                service.min_amount = values["min_amount"]
            if values.get("max_amount") is not None:
                service.max_amount = values["max_amount"]
            if service.min_amount > service.max_amount:
                raise ValidationError("Biller service minimum amount cannot exceed maximum amount")
        self.db.add(AuditLog(
            actor_type="admin", actor_id=None, action="biller.updated",
            entity_type="biller", entity_id=str(biller.id),
            reason=f"Updated biller fields: {', '.join(sorted(values))}",
        ))
        self.db.commit()
        self.db.refresh(biller)
        return biller
