from __future__ import annotations

import io
import uuid
import warnings
from pathlib import Path

from PIL import Image, ImageOps, UnidentifiedImageError

from app.config import settings


ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP"}


class ImageValidationError(ValueError):
    pass


def process_product_image(data: bytes, product_id: int) -> list[str]:
    if not data or len(data) > settings.max_upload_bytes:
        raise ImageValidationError("Размер изображения превышает 10 МБ или файл пуст")
    warnings.simplefilter("error", Image.DecompressionBombWarning)
    try:
        with Image.open(io.BytesIO(data)) as source:
            if source.format not in ALLOWED_FORMATS:
                raise ImageValidationError("Поддерживаются только JPEG, PNG и WebP")
            if source.width * source.height > settings.max_image_pixels:
                raise ImageValidationError("Изображение слишком большое")
            source.verify()
        with Image.open(io.BytesIO(data)) as source:
            image = ImageOps.exif_transpose(source).convert("RGB")
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError, Image.DecompressionBombWarning) as exc:
        raise ImageValidationError("Файл не является корректным изображением") from exc

    directory = settings.media_dir / "products" / str(product_id)
    directory.mkdir(parents=True, exist_ok=True)
    stem = uuid.uuid4().hex
    outputs: list[str] = []
    for suffix, max_side in (("thumb", 400), ("full", 1600)):
        copy = image.copy()
        copy.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
        destination = directory / f"{stem}-{suffix}.webp"
        copy.save(destination, format="WEBP", quality=84, method=6, exif=b"")
        outputs.append(str(destination.relative_to(settings.media_dir)))
    return outputs
