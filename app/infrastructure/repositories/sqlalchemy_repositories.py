from decimal import Decimal
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from app.domain.entities import WalletBalances
from app.infrastructure.database.models import (
    Agent, Biller, Customer, LedgerEntry, Payment, Wallet,
)


class AccountRepository:
    def __init__(self, db: Session):
        self.db = db

    def customer(self, customer_id: int) -> Customer | None:
        return self.db.get(Customer, customer_id)

    def agent(self, agent_id: int) -> Agent | None:
        return self.db.get(Agent, agent_id)

    def wallet(self, owner_type: str, owner_id: int, lock: bool = False) -> Wallet | None:
        stmt = select(Wallet).where(Wallet.owner_type == owner_type, Wallet.owner_id == owner_id)
        if lock:
            stmt = stmt.with_for_update()
        return self.db.scalar(stmt)

    def create_wallet(self, owner_type: str, owner_id: int) -> Wallet:
        wallet = Wallet(owner_type=owner_type, owner_id=owner_id)
        self.db.add(wallet)
        self.db.flush()
        return wallet

    def balances(self, wallet_id: int) -> WalletBalances:
        row = self.db.execute(
            select(
                func.coalesce(func.sum(LedgerEntry.available_delta), 0),
                func.coalesce(func.sum(LedgerEntry.held_delta), 0),
            ).where(LedgerEntry.wallet_id == wallet_id)
        ).one()
        return WalletBalances(available=Decimal(row[0]), held=Decimal(row[1]))

    def append_ledger(
        self, wallet_id: int, transaction_type: str, available_delta: Decimal,
        held_delta: Decimal, reference: str, description: str,
    ) -> LedgerEntry:
        entry = LedgerEntry(
            wallet_id=wallet_id, transaction_type=transaction_type,
            available_delta=available_delta, held_delta=held_delta,
            reference=reference, description=description,
        )
        self.db.add(entry)
        self.db.flush()
        return entry


class PaymentRepository:
    def __init__(self, db: Session):
        self.db = db

    def by_id(self, payment_id: int) -> Payment | None:
        return self.db.get(Payment, payment_id)

    def by_reference(self, reference: str) -> Payment | None:
        return self.db.scalar(select(Payment).where(Payment.reference == reference))

    def by_idempotency(self, customer_id: int, key: str) -> Payment | None:
        return self.db.scalar(select(Payment).where(
            Payment.customer_id == customer_id, Payment.idempotency_key == key
        ))


class BillerRepository:
    def __init__(self, db: Session):
        self.db = db

    def by_code(self, code: str) -> Biller | None:
        return self.db.scalar(select(Biller).where(Biller.code == code))

    def active_billers(self) -> list[Biller]:
        return list(self.db.scalars(select(Biller).where(Biller.active.is_(True))).all())
