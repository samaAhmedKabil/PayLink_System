from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.api.schemas.wallets import TopUpRequest, WalletResponse
from app.api.schemas.ledger import LedgerEntryResponse
from app.core.database import get_db
from app.application.services.wallet_service import WalletService

router = APIRouter(tags=["Wallets"])


@router.get("/wallets/{owner_type}/{owner_id}", response_model=WalletResponse)
def get_wallet(owner_type: str, owner_id: int, db: Session = Depends(get_db)):
    balances = WalletService(db).get_balances(owner_type, owner_id)
    return {
        "owner_type": owner_type, "owner_id": owner_id,
        "available_balance": balances.available,
        "held_balance": balances.held,
        "total_balance": balances.total,
    }


@router.post("/wallets/{owner_type}/{owner_id}/topups", response_model=WalletResponse)
def top_up_wallet(owner_type: str, owner_id: int, payload: TopUpRequest, db: Session = Depends(get_db)):
    balances = WalletService(db).top_up(owner_type, owner_id, payload.amount, actor_type=owner_type)
    return {
        "owner_type": owner_type, "owner_id": owner_id,
        "available_balance": balances.available,
        "held_balance": balances.held,
        "total_balance": balances.total,
    }


@router.get("/wallets/{owner_type}/{owner_id}/ledger", response_model=list[LedgerEntryResponse])
def get_wallet_ledger(owner_type: str, owner_id: int, limit: int = 50, db: Session = Depends(get_db)):
    return WalletService(db).ledger_history(owner_type, owner_id, limit)
