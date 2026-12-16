"""Catalog and inventory operations. Attribution: Yousaf's catalog workstream."""
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.models import Category, Product


class ProductNotFoundError(Exception): pass
class CategoryNotFoundError(Exception): pass
class CategoryExistsError(Exception): pass


def list_products(db_session, *, category_id=None, search=None, low_stock_only=False, include_inactive=False):
    query = select(Product)
    if not include_inactive:
        query = query.where(Product.is_active.is_(True))
    if category_id is not None:
        query = query.where(Product.category_id == category_id)
    search = (search or "").strip()
    if search:
        escaped = search.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        query = query.where(Product.name.ilike(f"%{escaped}%", escape="\\"))
    if low_stock_only:
        query = query.where(Product.stock_quantity <= Product.min_threshold)
    return list(db_session.execute(query.order_by(Product.name, Product.id)).scalars().all())


def get_product(db_session, product_id):
    return db_session.get(Product, product_id)


def _require_category(db_session, category_id):
    if db_session.get(Category, category_id) is None:
        raise CategoryNotFoundError


def create_product(db_session, values):
    values = dict(values)
    _require_category(db_session, values["category_id"])
    product = Product(**values)
    db_session.add(product)
    db_session.commit()
    return product


def update_product(db_session, product_id, changes):
    product = db_session.get(Product, product_id)
    if product is None:
        raise ProductNotFoundError
    if "category_id" in changes:
        _require_category(db_session, changes["category_id"])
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


def set_image_path(db_session, product, image_path):
    product.image_path = image_path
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
