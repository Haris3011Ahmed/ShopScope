"""/api/sales — POS checkout, receipts, sales history."""

import datetime as dt
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from app.auth.dependencies import require_role
from app.core.database import DbSession
from app.models import User
from app.sales import service
from app.sales.schemas import SaleCreate, SaleReceipt

router = APIRouter(prefix="/api/sales", tags=["sales"])

# stock_keeper is NOT allowed to run the till.
TillUser = Annotated[User, Depends(require_role("cashier", "owner"))]
OwnerUser = Annotated[User, Depends(require_role("owner"))]


@router.post("", response_model=SaleReceipt, status_code=status.HTTP_201_CREATED)
async def create_sale(data: SaleCreate, user: TillUser, db: DbSession) -> SaleReceipt:
    return await service.create_sale(db, user, data)


@router.get("", response_model=list[SaleReceipt])
async def list_sales(
    _: OwnerUser,
    db: DbSession,
    date_from: dt.date | None = None,
    date_to: dt.date | None = None,
) -> list[SaleReceipt]:
    return await service.list_sales(db, date_from, date_to)


@router.get("/{sale_id}", response_model=SaleReceipt)
async def get_sale(sale_id: int, _: TillUser, db: DbSession) -> SaleReceipt:
    sale = await service.get_sale(db, sale_id)
    if sale is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sale not found")
    return service.to_receipt(sale)
