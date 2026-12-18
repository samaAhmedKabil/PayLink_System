from decimal import Decimal
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.infrastructure.database.models import Biller, BillerService, FeeConfiguration, SystemConfiguration


DEFAULT_BILLERS = [
    ("ELECTROCO", "ElectroCo", "electricity", "REST/JSON", "meter_number"),
    ("AQUACO", "AquaCo", "water", "SOAP/XML over HTTP", "account_number"),
    ("TOPUPNET", "TopUpNet", "mobile", "REST/JSON asynchronous", "phone_number"),
    ("NETCO", "NetCo", "internet", "Daily CSV batch", "account_number"),
]

DEFAULT_FEES = [
    dict(service_type="electricity", fee_type="fixed", fixed_amount=Decimal("2.50")),
    dict(service_type="water", fee_type="fixed", fixed_amount=Decimal("2.50")),
    dict(service_type="mobile", fee_type="percentage", percentage_rate=Decimal("0.01500"), minimum_fee=Decimal("1.00")),
    dict(service_type="internet", fee_type="tiered", tier_threshold=Decimal("200.00"), low_tier_fee=Decimal("2.00"), high_tier_fee=Decimal("4.00")),
]


def seed_defaults(db: Session) -> None:
    for code, name, service_type, protocol, required_input in DEFAULT_BILLERS:
        biller = db.scalar(select(Biller).where(Biller.code == code))
        if not biller:
            biller = Biller(code=code, name=name, service_type=service_type, protocol=protocol, active=(code != "NETCO"))
            db.add(biller)
            db.flush()
        elif code == "NETCO":
            # The optional batch-only provider is kept inactive until its batch adapter is implemented.
            biller.active = False
        service = db.scalar(select(BillerService).where(BillerService.biller_id == biller.id))
        if not service:
            db.add(BillerService(
                biller_id=biller.id, code=f"{code}_DEFAULT", name=name,
                required_input=required_input,
            ))
    for data in DEFAULT_FEES:
        existing = db.scalar(select(FeeConfiguration).where(FeeConfiguration.service_type == data["service_type"]))
        if not existing:
            db.add(FeeConfiguration(**data, commission_rate=Decimal("0.40000")))
    default_configs = {
        "basic_daily_limit": ("5000.00", "Maximum daily total for basic customers in EGP"),
        "verified_daily_limit": ("30000.00", "Maximum daily total for verified customers in EGP"),
        "min_payment_amount": ("5.00", "Minimum single payment amount in EGP"),
        "max_payment_amount": ("10000.00", "Maximum single payment amount in EGP"),
        "velocity_payment_count": ("5", "Maximum payment attempts within the velocity window before blocking"),
        "velocity_window_seconds": ("60", "Velocity rule window in seconds"),
        "velocity_block_minutes": ("10", "Velocity block duration in minutes"),
    }
    for key, (value, description) in default_configs.items():
        if not db.get(SystemConfiguration, key):
            db.add(SystemConfiguration(key=key, value=value, description=description))
    db.commit()
