from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.api.schemas.accounts import CustomerCreate, AgentCreate, AccountResponse
from app.api.schemas.refunds import RefundRequestCreate, RefundRequestResponse
from app.core.database import get_db
from app.application.services.account_service import AccountService
from app.application.services.refund_service import RefundService
from app.core.security import require_admin

router = APIRouter(tags=["Accounts"])


@router.post("/customers", response_model=AccountResponse, status_code=201)
def register_customer(payload: CustomerCreate, db: Session = Depends(get_db)):
    return AccountService(db).register_customer(payload.full_name, str(payload.email), payload.phone)


@router.post("/agents", response_model=AccountResponse, status_code=201, dependencies=[Depends(require_admin)])
def register_agent(payload: AgentCreate, db: Session = Depends(get_db)):
    agent = AccountService(db).register_agent(payload.full_name, str(payload.email), payload.phone)
    return {
        "id": agent.id, "full_name": agent.full_name, "email": agent.email,
        "phone": agent.phone, "verification_level": None, "is_blocked": None,
    }


@router.get("/customers/{customer_id}", response_model=AccountResponse)
def get_customer(customer_id: int, db: Session = Depends(get_db)):
    return AccountService(db).get_customer(customer_id)


@router.patch("/customers/{customer_id}/verification", response_model=AccountResponse, dependencies=[Depends(require_admin)])
def upgrade_customer_verification(customer_id: int, db: Session = Depends(get_db)):
    return AccountService(db).upgrade_verification(customer_id)


@router.post("/refund-requests", response_model=RefundRequestResponse, status_code=201)
def create_refund_request(payload: RefundRequestCreate, db: Session = Depends(get_db)):
    return RefundService(db).request(payload.customer_id, payload.payment_reference, payload.reason)
