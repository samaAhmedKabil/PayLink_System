from decimal import Decimal
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.application.services.fee_service import FeeService
from app.infrastructure.database.models import Base, FeeConfiguration


def make_session():
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)()


def test_fixed_electricity_fee():
    db = make_session()
    db.add(FeeConfiguration(service_type="electricity", fee_type="fixed", fixed_amount=Decimal("2.50")))
    db.commit()
    assert FeeService(db).calculate("electricity", Decimal("350.00"), "ELECTROCO") == Decimal("2.50")
    db.close()


def test_mobile_percentage_fee_uses_minimum():
    db = make_session()
    db.add(FeeConfiguration(
        service_type="mobile", fee_type="percentage",
        percentage_rate=Decimal("0.01500"), minimum_fee=Decimal("1.00"),
    ))
    db.commit()
    assert FeeService(db).calculate("mobile", Decimal("10.00"), "TOPUPNET") == Decimal("1.00")
    db.close()


def test_internet_tiered_fee_boundary():
    db = make_session()
    db.add(FeeConfiguration(
        service_type="internet", fee_type="tiered", tier_threshold=Decimal("200.00"),
        low_tier_fee=Decimal("2.00"), high_tier_fee=Decimal("4.00"),
    ))
    db.commit()
    service = FeeService(db)
    assert service.calculate("internet", Decimal("200.00"), "NETCO") == Decimal("2.00")
    assert service.calculate("internet", Decimal("200.01"), "NETCO") == Decimal("4.00")
    db.close()
