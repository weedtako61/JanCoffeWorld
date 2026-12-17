from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models import Invoice, Order, OrderItem, Product, Setting


TEMPLATE_DIR = Path(__file__).resolve().parents[2] / "templates"


async def create_invoice(session: AsyncSession, order: Order) -> Invoice:
    if order.customer_type != "company":
        raise ValueError("Счёт создаётся только для юридического лица или ИП")
    year = datetime.now(timezone.utc).year
    number = f"СЧ-{year}-{order.id:06d}"
    due = order.stock_reserved_until
    invoice = Invoice(order_id=order.id, number=number, due_date=due)
    session.add(invoice)
    await session.flush()
    return invoice


async def render_invoice_pdf(session: AsyncSession, order_id: int) -> bytes:
    try:
        from weasyprint import HTML
    except ImportError as exc:
        raise RuntimeError("PDF-модуль WeasyPrint не установлен") from exc

    order = await session.get(Order, order_id)
    if order is None:
        raise ValueError("Заказ не найден")
    result = await session.execute(
        select(OrderItem, Product)
        .join(Product, Product.id == OrderItem.product_id)
        .where(OrderItem.order_id == order.id)
    )
    lines = [
        {
            "sku": item.sku_snapshot,
            "name": item.name_snapshot,
            "quantity": item.quantity,
            "price_kop": item.price_kop_at_purchase,
            "total_kop": int(item.price_kop_at_purchase * item.quantity),
            "vat_rate": item.vat_rate_snapshot,
        }
        for item, _product in result
    ]
    environment = Environment(
        loader=FileSystemLoader(TEMPLATE_DIR),
        autoescape=select_autoescape(("html", "xml")),
    )
    template = environment.get_template("invoice.html")
    invoice = await session.scalar(
        select(Invoice)
        .where(Invoice.order_id == order.id)
        .order_by(Invoice.issued_at.desc())
    )
    setting_rows = await session.scalars(
        select(Setting).where(
            Setting.key.in_(["seller_name", "seller_inn", "seller_address"])
        )
    )
    seller = {row.key: row.value for row in setting_rows}
    markup = template.render(
        company_name=settings.company_name,
        invoice_number=invoice.number if invoice else f"СЧ-{datetime.now(timezone.utc).year}-{order.id:06d}",
        seller_name=seller.get("seller_name", ""),
        seller_inn=seller.get("seller_inn", ""),
        seller_address=seller.get("seller_address", ""),
        order=order,
        lines=lines,
        generated_at=datetime.now(timezone.utc),
    )
    return HTML(string=markup, base_url=str(TEMPLATE_DIR)).write_pdf()



async def issue_invoice(session: AsyncSession, order: Order) -> Invoice:
    from app.services.outbox import enqueue

    existing = await session.scalar(
        select(Invoice).where(Invoice.order_id == order.id).order_by(Invoice.issued_at.desc())
    )
    if existing and existing.pdf_path:
        return existing
    invoice = existing or await create_invoice(session, order)
    pdf = await render_invoice_pdf(session, order.id)
    folder = settings.media_dir / "invoices"
    folder.mkdir(parents=True, exist_ok=True)
    filename = f"{order.order_number or order.id}.pdf"
    destination = folder / filename
    destination.write_bytes(pdf)
    invoice.pdf_path = str(destination.relative_to(settings.media_dir))
    await enqueue(
        session,
        "email",
        order.email,
        subject=f"Счёт на оплату {invoice.number} — JanCoffeWorld",
        payload={
            "text": (
                f"Здравствуйте, {order.contact_name}!\\n"
                f"Направляем счёт на оплату заказа {order.order_number}. "
                "PDF-файл приложен к письму."
            ),
            "attachments": [{"path": invoice.pdf_path}],
        },
    )
    return invoice
