"""Product photos: checked, resized and stored in the database (Vercel's disk is not permanent)."""
from __future__ import annotations

import io
import secrets

from PIL import Image, ImageOps, UnidentifiedImageError

from app.models import Product, ProductImage

MAX_UPLOAD_BYTES = 8 * 1024 * 1024
MAX_SIDE = 640
ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP", "GIF"}
# Refuse decompression bombs: a tiny file that unpacks into a gigantic image.
Image.MAX_IMAGE_PIXELS = 40_000_000


class ImageError(ValueError):
    pass


def process_upload(raw: bytes) -> bytes:
    """Return a WebP no larger than MAX_SIDE on either side, or raise ImageError."""
    if not raw:
        raise ImageError("The photo is empty.")
    if len(raw) > MAX_UPLOAD_BYTES:
        raise ImageError("Photos must be 8 MB or smaller.")
    try:
        with Image.open(io.BytesIO(raw)) as image:
            if image.format not in ALLOWED_FORMATS:
                raise ImageError("Upload a JPEG, PNG, WebP or GIF photo.")
            image.seek(0)
            image = ImageOps.exif_transpose(image)
            image = image.convert("RGBA" if image.mode in ("RGBA", "LA", "P") else "RGB")
            image.thumbnail((MAX_SIDE, MAX_SIDE), Image.LANCZOS)
            out = io.BytesIO()
            image.save(out, "WEBP", quality=82, method=4)
            return out.getvalue()
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
        raise ImageError("That file is not a photo ShopScope can read. Upload a JPEG, PNG, WebP or GIF.") from None


def set_product_image(db_session, product: Product, raw: bytes, *, commit: bool = True) -> None:
    data = process_upload(raw)
    row = db_session.get(ProductImage, product.id)
    if row is None:
        db_session.add(ProductImage(product_id=product.id, content_type="image/webp", data=data))
    else:
        row.data, row.content_type = data, "image/webp"
    # image_path holds a version token so browsers fetch the new photo instead of a cached one.
    product.image_path = secrets.token_hex(6)
    if commit:
        db_session.commit()


def remove_product_image(db_session, product: Product) -> None:
    row = db_session.get(ProductImage, product.id)
    if row is not None:
        db_session.delete(row)
    product.image_path = None
    db_session.commit()
