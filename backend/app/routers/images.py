from __future__ import annotations

from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import get_session
from app.dependencies import require_roles
from app.models import Product, ProductImage, User
from app.services.image_processing import ImageValidationError, process_product_image


router = APIRouter(prefix="/api/admin/products", tags=["Изображения"])


@router.post("/{product_id}/images", status_code=201)
async def upload_product_images(
    product_id: int,
    files: list[UploadFile] = File(...),
    session: AsyncSession = Depends(get_session),
    _user: User = Depends(require_roles("admin", "manager")),
) -> list[dict[str, object]]:
    product = await session.get(Product, product_id)
    if product is None:
        raise HTTPException(status_code=404, detail="Товар не найден")
    current_count = await session.scalar(
        select(func.count(ProductImage.id)).where(ProductImage.product_id == product_id)
    )
    if int(current_count or 0) + len(files) > 12:
        raise HTTPException(status_code=400, detail="Для товара разрешено не более 12 изображений")
    if not files:
        raise HTTPException(status_code=400, detail="Не выбраны изображения")
    created: list[ProductImage] = []
    for upload in files:
        data = await upload.read(settings.max_upload_bytes + 1)
        try:
            paths = process_product_image(data, product_id)
        except ImageValidationError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        relative_path = paths[1]
        image = ProductImage(
            product_id=product_id,
            file_path=relative_path,
            is_main=(int(current_count or 0) == 0 and not created),
            sort_order=int(current_count or 0) + len(created),
            alt=product.name,
        )
        session.add(image)
        created.append(image)
    await session.commit()
    return [
        {
            "id": image.id,
            "file_path": image.file_path,
            "is_main": image.is_main,
            "sort_order": image.sort_order,
            "alt": image.alt,
        }
        for image in created
    ]


@router.patch("/{product_id}/images/{image_id}")
async def update_product_image(
    product_id: int,
    image_id: int,
    payload: dict[str, object],
    session: AsyncSession = Depends(get_session),
    _user: User = Depends(require_roles("admin", "manager")),
) -> dict[str, object]:
    image = await session.scalar(
        select(ProductImage).where(
            ProductImage.id == image_id,
            ProductImage.product_id == product_id,
        )
    )
    if image is None:
        raise HTTPException(status_code=404, detail="Изображение не найдено")
    if "alt" in payload:
        image.alt = str(payload["alt"])[:255]
    if "sort_order" in payload:
        images = list((await session.execute(
            select(ProductImage)
            .where(ProductImage.product_id == product_id)
            .order_by(ProductImage.sort_order, ProductImage.id)
        )).scalars())
        images = [row for row in images if row.id != image.id]
        target = max(0, min(int(payload["sort_order"]), len(images)))
        images.insert(target, image)
        for index, row in enumerate(images):
            row.sort_order = index
    if payload.get("is_main") is True:
        result = await session.execute(
            select(ProductImage).where(ProductImage.product_id == product_id)
        )
        for row in result.scalars():
            row.is_main = row.id == image.id
    await session.commit()
    return {"id": image.id, "is_main": image.is_main, "sort_order": image.sort_order}


@router.delete("/{product_id}/images/{image_id}", status_code=204)
async def delete_product_image(
    product_id: int,
    image_id: int,
    session: AsyncSession = Depends(get_session),
    _user: User = Depends(require_roles("admin", "manager")),
) -> Response:
    from pathlib import Path

    image = await session.scalar(
        select(ProductImage).where(
            ProductImage.id == image_id,
            ProductImage.product_id == product_id,
        )
    )
    if image is None:
        raise HTTPException(status_code=404, detail="Изображение не найдено")
    was_main = image.is_main
    root = Path(settings.media_dir).resolve()
    path = (root / image.file_path).resolve()
    if root not in path.parents:
        raise HTTPException(status_code=400, detail="Недопустимый путь изображения")
    await session.delete(image)
    await session.flush()
    if was_main:
        replacement = await session.scalar(
            select(ProductImage)
            .where(ProductImage.product_id == product_id)
            .order_by(ProductImage.sort_order, ProductImage.id)
            .limit(1)
        )
        if replacement is not None:
            replacement.is_main = True
    await session.commit()
    if path.is_file():
        path.unlink(missing_ok=True)
    return Response(status_code=204)
