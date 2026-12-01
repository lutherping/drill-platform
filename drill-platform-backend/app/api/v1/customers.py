from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.entities import BizCustomer, SysUser
from app.schemas.dto import CustomerCreate, CustomerOut

router = APIRouter(prefix="/customers", tags=["客户档案管理"])


@router.get("", response_model=list[CustomerOut])
def list_customers(
    industry: str | None = None,
    db: Session = Depends(get_db),
    _: SysUser = Depends(get_current_user),
):
    q = db.query(BizCustomer)
    if industry:
        q = q.filter(BizCustomer.industry == industry)
    return [CustomerOut.model_validate(c) for c in q.order_by(BizCustomer.id.desc()).all()]


@router.post("", response_model=CustomerOut)
def create_customer(
    payload: CustomerCreate,
    db: Session = Depends(get_db),
    _: SysUser = Depends(get_current_user),
):
    cust = BizCustomer(**payload.model_dump())
    db.add(cust)
    db.commit()
    db.refresh(cust)
    return CustomerOut.model_validate(cust)


@router.delete("/{customer_id}")
def delete_customer(
    customer_id: int,
    db: Session = Depends(get_db),
    _: SysUser = Depends(get_current_user),
):
    cust = db.query(BizCustomer).filter(BizCustomer.id == customer_id).first()
    if not cust:
        raise HTTPException(status_code=404, detail="客户不存在")
    db.delete(cust)
    db.commit()
    return {"ok": True}
