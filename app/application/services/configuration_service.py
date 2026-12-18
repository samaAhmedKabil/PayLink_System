from decimal import Decimal, InvalidOperation
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.core.exceptions import NotFoundError, ValidationError
from app.infrastructure.database.models import AuditLog, SystemConfiguration


def config_value(db: Session, key: str, fallback: str) -> str:
    row = db.get(SystemConfiguration, key)
    return row.value if row else fallback


class ConfigurationService:
    ALLOWED_KEYS = {
        "basic_daily_limit", "verified_daily_limit", "min_payment_amount",
        "max_payment_amount", "velocity_payment_count", "velocity_window_seconds",
        "velocity_block_minutes",
    }

    def __init__(self, db: Session):
        self.db = db

    def list(self):
        return list(self.db.scalars(select(SystemConfiguration).order_by(SystemConfiguration.key)).all())

    def update(self, key: str, value: str, actor: str = "admin"):
        if key not in self.ALLOWED_KEYS:
            raise ValidationError("Configuration key is not editable")
        try:
            numeric = Decimal(str(value))
        except (InvalidOperation, TypeError, ValueError) as exc:
            raise ValidationError("Configuration value must be numeric") from exc
        if not numeric.is_finite() or numeric <= Decimal("0"):
            raise ValidationError("Configuration value must be a finite positive number")
        # Integer-valued settings must not accept fractional values.
        if key in {"velocity_payment_count", "velocity_window_seconds", "velocity_block_minutes"} and numeric != numeric.to_integral_value():
            raise ValidationError(f"{key} must be an integer")
        row = self.db.get(SystemConfiguration, key)
        if not row:
            raise NotFoundError("Configuration key not found; run database seeding first")
        row.value = value
        self.db.add(AuditLog(
            actor_type=actor, actor_id=None, action="configuration.updated",
            entity_type="system_configuration", entity_id=key,
            reason=f"Updated {key} configuration without redeployment",
        ))
        self.db.commit()
        self.db.refresh(row)
        return row
