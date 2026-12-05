"""The app's front door. Run it with:  uv run fastapi dev app/main.py"""

from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from sqlalchemy import text

from app.auth.router import router as auth_router
from app.core.config import settings
from app.core.database import DbSession
from app.expenses.router import router as expenses_router
from app.importer.router import router as importer_router
from app.inventory.router import categories_router, products_router
from app.purchases.router import router as purchases_router
from app.returns.router import router as returns_router
from app.sales.router import router as sales_router
from app.users.router import router as users_router

app = FastAPI(title="ShopScope API", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["Authorization", "Content-Type"],
)

# Each module adds its router here when it is built.
app.include_router(auth_router)
app.include_router(users_router)
app.include_router(products_router)
app.include_router(categories_router)
app.include_router(purchases_router)
app.include_router(sales_router)
app.include_router(returns_router)
app.include_router(expenses_router)
app.include_router(importer_router)

# Product images are served at /uploads/... (an image_path like "uploads/products/5.png"
# is reachable at "/" + image_path). Images are not secret, so no login is needed.
Path(settings.upload_dir).mkdir(parents=True, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=settings.upload_dir), name="uploads")


class HealthOut(BaseModel):
    status: str
    database: bool


@app.get("/api/health", response_model=HealthOut)
async def health(db: DbSession) -> HealthOut:
    """Quick check that the server is up and can reach the database."""
    result = await db.execute(text("SELECT 1"))
    return HealthOut(status="ok", database=result.scalar_one() == 1)
