from decimal import Decimal
from uuid import uuid4
from sqlalchemy.orm import Session
from app.core.exceptions import InsufficientFundsError, NotFoundError, ValidationError
from app.domain.entities import WalletBalances
from app.infrastructure.repositories.sqlalchemy_repositories import AccountRepository
from app.infrastructure.database.models import AuditLog


class WalletService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = AccountRepository(db)

    def get_balances(self, owner_type: str, owner_id: int) -> WalletBalances:
        wallet = self.repo.wallet(owner_type, owner_id)
        if not wallet:
            raise NotFoundError("Wallet not found")
        return self.repo.balances(wallet.id)

    def ledger_history(self, owner_type: str, owner_id: int, limit: int = 50):
        from sqlalchemy import select
        from app.infrastructure.database.models import LedgerEntry
        wallet = self.repo.wallet(owner_type, owner_id)
        if not wallet:
            raise NotFoundError("Wallet not found")
        return list(self.db.scalars(
            select(LedgerEntry).where(LedgerEntry.wallet_id == wallet.id)
            .order_by(LedgerEntry.created_at.desc()).limit(min(max(limit, 1), 200))
        ).all())

    def top_up(self, owner_type: str, owner_id: int, amount: Decimal, actor_type: str = "customer") -> WalletBalances:
        if amount <= Decimal("0.00"):
            raise ValidationError("Top-up amount must be positive")
        wallet = self.repo.wallet(owner_type, owner_id, lock=True)
        if not wallet:
            raise NotFoundError("Wallet not found")
        reference = f"TOPUP-{uuid4().hex[:16]}"
        self.repo.append_ledger(wallet.id, "top_up", amount, Decimal("0.00"), reference, "Wallet top-up")
        self.db.add(AuditLog(
            actor_type=actor_type, actor_id=owner_id, action="wallet.top_up", entity_type="wallet",
            entity_id=str(wallet.id), reason=f"Top-up {amount} EGP; reference {reference}",
        ))
        self.db.commit()
        return self.repo.balances(wallet.id)

    def hold(self, owner_type: str, owner_id: int, amount: Decimal, reference: str) -> int:
        wallet = self.repo.wallet(owner_type, owner_id, lock=True)
        if not wallet:
            raise NotFoundError("Wallet not found")
        balances = self.repo.balances(wallet.id)
        if balances.available < amount:
            raise InsufficientFundsError("Insufficient available wallet balance")
        self.repo.append_ledger(wallet.id, "hold", -amount, amount, reference, "Funds held for payment")
        self.db.add(AuditLog(
            actor_type="system", actor_id=None, action="wallet.funds_held", entity_type="wallet",
            entity_id=str(wallet.id), reason=f"Held {amount} EGP for payment {reference}",
        ))
        return wallet.id

    def capture(self, wallet_id: int, amount: Decimal, reference: str) -> None:
        balances = self.repo.balances(wallet_id)
        if balances.held < amount:
            raise ValidationError("Held balance is lower than the capture amount")
        self.repo.append_ledger(wallet_id, "capture", Decimal("0.00"), -amount, reference, "Payment captured")
        self.db.add(AuditLog(
            actor_type="system", actor_id=None, action="wallet.funds_captured", entity_type="wallet",
            entity_id=str(wallet_id), reason=f"Captured {amount} EGP for payment {reference}",
        ))

    def release(self, wallet_id: int, amount: Decimal, reference: str) -> None:
        balances = self.repo.balances(wallet_id)
        if balances.held < amount:
            raise ValidationError("Held balance is lower than the release amount")
        self.repo.append_ledger(wallet_id, "release", amount, -amount, reference, "Held funds released")
        self.db.add(AuditLog(
            actor_type="system", actor_id=None, action="wallet.funds_released", entity_type="wallet",
            entity_id=str(wallet_id), reason=f"Released {amount} EGP for payment {reference}",
        ))
