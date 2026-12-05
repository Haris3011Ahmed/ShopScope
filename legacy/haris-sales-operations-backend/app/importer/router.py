"""/api/import endpoints (owner only) for previewing and replacing the database from CSV/XLSX."""

from fastapi import APIRouter, Depends, HTTPException, UploadFile, status
from pydantic import BaseModel

from app.auth.dependencies import require_role
from app.core.database import DbSession
from app.importer.parser import ImportParseError, parse_import_file
from app.importer.service import replace_catalog_database

router = APIRouter(
    prefix="/api/import",
    tags=["import"],
    dependencies=[Depends(require_role("owner"))],
)

MAX_IMPORT_BYTES = 10 * 1024 * 1024  # 10 MB


class PreviewProductOut(BaseModel):
    name: str
    category: str
    cost_price: float
    sell_price: float
    stock_quantity: int
    min_threshold: int
    is_active: bool


class ImportPreviewOut(BaseModel):
    filename: str
    categories: list[str]
    products: list[PreviewProductOut]


class ImportApplyOut(BaseModel):
    categories_imported: int
    products_imported: int
    categories: list[str]


async def _read_and_parse(file: UploadFile):
    filename = file.filename or "upload.csv"
    content = await file.read()
    if not content:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty.",
        )
    if len(content) > MAX_IMPORT_BYTES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File is too large (max 10 MB).",
        )
    try:
        return filename, parse_import_file(filename, content)
    except ImportParseError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from None


@router.post("/preview", response_model=ImportPreviewOut)
async def preview_import(file: UploadFile) -> ImportPreviewOut:
    """Parse and validate a CSV/XLSX file without modifying the database."""
    filename, parsed = await _read_and_parse(file)
    return ImportPreviewOut(
        filename=filename,
        categories=parsed.categories,
        products=[
            PreviewProductOut(
                name=p.name,
                category=p.category,
                cost_price=p.cost_price,
                sell_price=p.sell_price,
                stock_quantity=p.stock_quantity,
                min_threshold=p.min_threshold,
                is_active=p.is_active,
            )
            for p in parsed.products
        ],
    )


@router.post("/database", response_model=ImportApplyOut)
async def apply_import(file: UploadFile, db: DbSession) -> ImportApplyOut:
    """Replace the current categories and products database with the uploaded CSV/XLSX."""
    _, parsed = await _read_and_parse(file)
    summary = await replace_catalog_database(db, parsed)
    return ImportApplyOut(**summary)
