"""/api/products and /api/categories.

Who can do what:
  * any logged-in user can LIST and VIEW products and categories,
  * a cashier gets the restricted ProductSaleView (never cost_price or min_threshold),
  * only owner and stock_keeper can create, edit, delete, upload images, add categories.
"""

from fastapi import APIRouter, Depends, HTTPException, UploadFile, status

from app.auth.dependencies import CurrentUser, require_role
from app.core.database import DbSession
from app.core.file_storage import save_upload_file
from app.inventory import service
from app.inventory.schemas import (
    CategoryCreate,
    CategoryOut,
    ProductCreate,
    ProductOut,
    ProductSaleView,
    ProductUpdate,
)
from app.models import ROLE_OWNER, ROLE_STOCK_KEEPER, Product, User

products_router = APIRouter(prefix="/api/products", tags=["products"])
categories_router = APIRouter(prefix="/api/categories", tags=["categories"])

WRITE_ACCESS = [Depends(require_role("owner", "stock_keeper"))]
FULL_VIEW_ROLES = (ROLE_OWNER, ROLE_STOCK_KEEPER)


def _shape(user: User, product: Product) -> ProductOut | ProductSaleView:
    """Fail-safe: only the two named roles get the full view, everyone else the safe one."""
    if user.role in FULL_VIEW_ROLES:
        return ProductOut.model_validate(product)
    return ProductSaleView.model_validate(product)


def _not_found() -> HTTPException:
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")


def _bad_category() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST, detail="Category does not exist"
    )


# ---------- products ----------


@products_router.get("", response_model=list[ProductOut] | list[ProductSaleView])
async def list_products(
    user: CurrentUser,
    db: DbSession,
    category_id: int | None = None,
    search: str | None = None,
    low_stock_only: bool = False,
    include_inactive: bool = False,
):
    products = await service.list_products(
        db,
        category_id=category_id,
        search=search,
        low_stock_only=low_stock_only,
        # Only owner / stock keeper may see deactivated products.
        include_inactive=include_inactive and user.role in FULL_VIEW_ROLES,
    )
    return [_shape(user, p) for p in products]


# This route MUST come before "/{product_id}", otherwise "low-stock" is read as an id.
@products_router.get("/low-stock", response_model=list[ProductOut] | list[ProductSaleView])
async def low_stock(user: CurrentUser, db: DbSession):
    products = await service.list_products(db, low_stock_only=True)
    return [_shape(user, p) for p in products]


@products_router.get("/{product_id}", response_model=ProductOut | ProductSaleView)
async def get_product(product_id: int, user: CurrentUser, db: DbSession):
    product = await service.get_product(db, product_id)
    if product is None or (not product.is_active and user.role not in FULL_VIEW_ROLES):
        raise _not_found()
    return _shape(user, product)


@products_router.post(
    "",
    response_model=ProductOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=WRITE_ACCESS,
)
async def create_product(body: ProductCreate, db: DbSession) -> ProductOut:
    try:
        product = await service.create_product(db, body)
    except service.CategoryNotFoundError:
        raise _bad_category() from None
    return ProductOut.model_validate(product)


@products_router.patch("/{product_id}", response_model=ProductOut, dependencies=WRITE_ACCESS)
async def update_product(product_id: int, body: ProductUpdate, db: DbSession) -> ProductOut:
    if "stock_quantity" in body.model_fields_set:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Stock cannot be edited directly. Record a purchase or a stock adjustment.",
        )
    changes = {k: v for k, v in body.model_dump(exclude_unset=True).items() if v is not None}
    try:
        product = await service.update_product(db, product_id, changes)
    except service.ProductNotFoundError:
        raise _not_found() from None
    except service.CategoryNotFoundError:
        raise _bad_category() from None
    return ProductOut.model_validate(product)


@products_router.delete("/{product_id}", response_model=ProductOut, dependencies=WRITE_ACCESS)
async def delete_product(product_id: int, db: DbSession) -> ProductOut:
    """Soft delete only: sets is_active to False and returns the product."""
    try:
        product = await service.deactivate_product(db, product_id)
    except service.ProductNotFoundError:
        raise _not_found() from None
    return ProductOut.model_validate(product)


@products_router.post("/{product_id}/image", response_model=ProductOut, dependencies=WRITE_ACCESS)
async def upload_product_image(product_id: int, file: UploadFile, db: DbSession) -> ProductOut:
    product = await service.get_product(db, product_id)
    if product is None:
        raise _not_found()
    image_path = await save_upload_file(file, product_id)
    product = await service.set_image_path(db, product, image_path)
    return ProductOut.model_validate(product)


# ---------- categories ----------


@categories_router.get("", response_model=list[CategoryOut])
async def list_categories(_user: CurrentUser, db: DbSession) -> list[CategoryOut]:
    categories = await service.list_categories(db)
    return [CategoryOut.model_validate(c) for c in categories]


@categories_router.post(
    "",
    response_model=CategoryOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=WRITE_ACCESS,
)
async def create_category(body: CategoryCreate, db: DbSession) -> CategoryOut:
    try:
        category = await service.create_category(db, body)
    except service.CategoryExistsError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Category already exists"
        ) from None
    return CategoryOut.model_validate(category)
