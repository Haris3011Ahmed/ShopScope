"""Catalog and inventory operations. Attribution: Yousaf's catalog workstream."""
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError

from app.models import Category, Product


class ProductNotFoundError(Exception): pass
class CategoryNotFoundError(Exception): pass
class CategoryExistsError(Exception): pass
class DuplicateCodeError(ValueError): pass


def _require_supplier(db_session, supplier_id):
    from app.models import Supplier
    if supplier_id is not None and db_session.get(Supplier, supplier_id) is None:
        raise ValueError("The selected supplier does not exist.")


def list_products(db_session, *, category_id=None, search=None, low_stock_only=False, include_inactive=False,
                  supplier_id=None):
    query = select(Product)
    if supplier_id is not None:
        query = query.where(Product.supplier_id == supplier_id)
    if not include_inactive:
        query = query.where(Product.is_active.is_(True))
    if category_id is not None:
        query = query.where(Product.category_id == category_id)
    search = (search or "").strip()
    if search:
        escaped = search.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        pattern = f"%{escaped}%"
        query = query.where(or_(Product.name.ilike(pattern, escape="\\"), Product.sku.ilike(pattern, escape="\\"),
                                Product.barcode == search))
    if low_stock_only:
        query = query.where(Product.stock_quantity <= Product.min_threshold)
    return list(db_session.execute(query.order_by(Product.name, Product.id)).scalars().all())


def get_product(db_session, product_id):
    return db_session.get(Product, product_id)


def _require_category(db_session, category_id):
    if db_session.get(Category, category_id) is None:
        raise CategoryNotFoundError


def _require_unique_codes(db_session, values, product_id=None):
    for field, label in (("barcode", "barcode"), ("sku", "SKU")):
        code = values.get(field)
        if not code:
            continue
        clash = db_session.execute(select(Product.id, Product.name).where(getattr(Product, field) == code)).first()
        if clash is not None and clash[0] != product_id:
            raise DuplicateCodeError(f"The {label} {code} already belongs to {clash[1]}.")


def create_product(db_session, values, user=None, image: bytes | None = None):
    """Add a product. Starting stock is recorded as an 'opening stock' adjustment when a user is given."""
    from app.models import StockAdjustment
    from app.services.image_service import set_product_image

    values = dict(values)
    _require_category(db_session, values["category_id"])
    _require_unique_codes(db_session, values)
    _require_supplier(db_session, values.get("supplier_id"))
    product = Product(**values)
    db_session.add(product)
    db_session.flush()
    if user is not None and product.stock_quantity:
        db_session.add(StockAdjustment(product_id=product.id, quantity=product.stock_quantity,
                                       stock_after=product.stock_quantity, reason="opening",
                                       unit_cost=float(product.cost_price or 0), created_by=user.id))
    if image:
        set_product_image(db_session, product, image, commit=False)
    db_session.commit()
    return product


def update_product(db_session, product_id, changes):
    product = db_session.get(Product, product_id)
    if product is None:
        raise ProductNotFoundError
    if "category_id" in changes:
        _require_category(db_session, changes["category_id"])
    _require_unique_codes(db_session, changes, product_id)
    _require_supplier(db_session, changes.get("supplier_id"))
    for field, value in changes.items():
        setattr(product, field, value)
    db_session.commit()
    return product


def deactivate_product(db_session, product_id):
    """Soft delete only; transaction history keeps its product references."""
    product = db_session.get(Product, product_id)
    if product is None:
        raise ProductNotFoundError
    product.is_active = False
    db_session.commit()
    return product


def list_categories(db_session):
    return list(db_session.execute(select(Category).order_by(Category.name)).scalars().all())


def create_category(db_session, name):
    name = name.strip()
    if not name:
        raise ValueError("Category name is required")
    clash = db_session.execute(select(Category.id).where(func.lower(Category.name) == name.lower()))
    if clash.scalar_one_or_none() is not None:
        raise CategoryExistsError
    category = Category(name=name)
    db_session.add(category)
    try:
        db_session.commit()
    except IntegrityError:
        db_session.rollback()
        raise CategoryExistsError from None
    return category
