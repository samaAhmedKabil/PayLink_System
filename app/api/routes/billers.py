from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.api.dependencies import get_adapters
from app.api.schemas.billers import BillerResponse, InquiryRequest, InquiryResponse
from app.core.database import get_db
from app.application.services.biller_catalog_service import BillerCatalogService
from app.application.services.fee_service import FeeService, money

router = APIRouter(tags=["Billers"])


@router.get("/billers", response_model=list[BillerResponse])
def list_billers(db: Session = Depends(get_db), adapters: dict = Depends(get_adapters)):
    return BillerCatalogService(db, adapters).list_active()


@router.post("/billers/{biller_code}/inquiries", response_model=InquiryResponse)
def inquire_bill(
    biller_code: str, payload: InquiryRequest,
    db: Session = Depends(get_db), adapters: dict = Depends(get_adapters),
):
    catalog = BillerCatalogService(db, adapters)
    biller = catalog.get_by_code(biller_code)
    result = catalog.inquire(biller_code, payload.customer_identifier)
    service_fee = FeeService(db).calculate(biller.service_type, result.amount_due, biller.code)
    return {
        "biller_code": biller.code, "amount_due": result.amount_due,
        "service_fee": service_fee, "total_amount": money(result.amount_due + service_fee),
        "biller_reference": result.biller_reference, "description": result.description,
    }


@router.get("/billers/{biller_code}", response_model=BillerResponse)
def get_biller(biller_code: str, db: Session = Depends(get_db), adapters: dict = Depends(get_adapters)):
    return BillerCatalogService(db, adapters).get_by_code(biller_code)
