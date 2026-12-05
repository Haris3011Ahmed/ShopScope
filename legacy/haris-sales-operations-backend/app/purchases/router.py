"""/api/purchases: record a restock and view the purchase history.

Owner and stock keeper only. Cashiers never see costs.
"""

from fastapi import APIRouter, Depends, HTTPException, status

from app.auth.dependencies import CurrentUser, require_role
from app.core.database import DbSession
from app.inventory.schemas import ProductOut
from app.purchases import service
from app.purchases.schemas import PurchaseCreate, PurchaseOut, PurchaseResult
from app.transactions.stock_manager import ProductNotFoundError

router = APIRouter(
    prefix="/api/purchases",
    tags=["purchases"],
    dependencies=[Depends(require_role("owner", "stock_keeper"))],
)


@router.post("", response_model=PurchaseResult, status_code=status.HTTP_201_CREATED)
async def record_purchase(
    body: PurchaseCreate, user: CurrentUser, db: DbSession
) -> PurchaseResult:
    try:
        purchase, product = await service.record_purchase(db, user, body)
    except service.InvalidQuantityError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Quantity must be a whole number from 1 to {service.MAX_QUANTITY}",
        ) from None
    except ProductNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Product not found"
        ) from None
    except service.InactiveProductError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Product is not active"
        ) from None
    return PurchaseResult(
        purchase=PurchaseOut.model_validate(purchase),
        product=ProductOut.model_validate(product),
    )


@router.get("", response_model=list[PurchaseOut])
async def list_purchases(db: DbSession, product_id: int | None = None) -> list[PurchaseOut]:
    purchases = await service.list_purchases(db, product_id)
    return [PurchaseOut.model_validate(p) for p in purchases]
