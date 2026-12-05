"""Replace the active categories and products database from an imported dataset."""

from __future__ import annotations

from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.importer.parser import ParsedImportData
from app.models import Category, Product, Purchase, Return, ReturnItem, Sale, SaleItem


async def replace_catalog_database(db: AsyncSession, parsed: ParsedImportData) -> dict:
    """Clear product-linked operational tables and load imported categories & products."""
    # Delete in foreign-key order; user accounts and expenses are preserved.
    await db.execute(delete(ReturnItem))
    await db.execute(delete(Return))
    await db.execute(delete(SaleItem))
    await db.execute(delete(Sale))
    await db.execute(delete(Purchase))
    await db.execute(delete(Product))
    await db.execute(delete(Category))

    category_map: dict[str, Category] = {}
    for cat_name in parsed.categories:
        cat = Category(name=cat_name)
        db.add(cat)
        category_map[cat_name.lower()] = cat

    await db.flush()

    for row in parsed.products:
        cat = category_map[row.category.lower()]
        db.add(
            Product(
                name=row.name,
                category_id=cat.id,
                cost_price=row.cost_price,
                sell_price=row.sell_price,
                stock_quantity=row.stock_quantity,
                min_threshold=row.min_threshold,
                is_active=row.is_active,
            )
        )

    await db.commit()
    return {
        "categories_imported": len(parsed.categories),
        "products_imported": len(parsed.products),
        "categories": parsed.categories,
    }
