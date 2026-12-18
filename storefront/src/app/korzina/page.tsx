'use client';

import Image from 'next/image';

import Link from 'next/link';
import { useCartStore } from '@/lib/cart-store';
import { formatPrice } from '@/lib/commerce';
import { mediaUrl } from '@/lib/api';

export default function CartPage() {
  const items = useCartStore(state => state.items);
  const snapshot = useCartStore(state => state.snapshot);
  const hydrated = useCartStore(state => state.hydrated);
  const setQuantity = useCartStore(state => state.setQuantity);
  const removeItem = useCartStore(state => state.removeItem);

  if (!hydrated) return <div className="page-wrap"><div className="container"><div className="empty-state">Загружаем корзину…</div></div></div>;
  if (!items.length) return <div className="page-wrap"><div className="container"><div className="empty-state"><h1>Корзина пуста</h1><p>Добавьте кофе, оборудование или расходные материалы из каталога.</p><Link className="button button--primary" href="/catalog">Перейти в каталог</Link></div></div></div>;
  const totalQuantity = items.reduce((sum, item) => sum + item.quantity, 0);

  return <div className="page-wrap"><div className="container">
    <div className="breadcrumbs"><Link href="/">Главная</Link><span>/</span><span>Корзина</span></div>
    <div className="page-heading"><div className="eyebrow">Перед оформлением</div><h1>Ваша корзина</h1><p className="lead">Количество, наличие и актуальные цены проверяются сервером после каждого изменения.</p></div>
    <div className="cart-layout"><div className="cart-lines">{items.map(item => {
      const line = snapshot?.items.find(row => row.product_id === item.productId);
      return <article className="cart-line" key={item.productId}>
        {item.product.main_image ? <Image src={mediaUrl(item.product.main_image)} alt={item.product.name} width={100} height={100} sizes="88px" /> : <div className="image-placeholder">JC</div>}
        <div><h3><Link href={'/tovar/' + item.product.slug}>{item.product.name}</Link></h3><small>{item.product.sku}</small>{line?.warning && <p className="cart-warning">{line.warning}</p>}<button className="remove-line" onClick={() => removeItem(item.productId)}>Удалить</button></div>
        <div className="cart-line__quantity"><input aria-label={'Количество ' + item.product.name} type="number" min="1" max="9999" value={item.quantity} onChange={event => setQuantity(item.productId, Number(event.target.value))} /></div>
        <div className="cart-line__price">{line ? formatPrice(line.line_total_kop) : 'Пересчёт…'}</div>
      </article>;
    })}<div className="cart-note">Оптовые ступени и доступный остаток учитываются сервером. Товары под заказ могут иметь отдельный срок поставки.</div></div>
    <aside className="cart-summary"><h3>Ваш заказ</h3><div className="summary-row"><span>Позиций</span><strong>{items.length}</strong></div><div className="summary-row"><span>Упаковок</span><strong>{totalQuantity}</strong></div><div className="summary-row"><span>Товары</span><strong>{snapshot ? formatPrice(snapshot.subtotal_kop) : '—'}</strong></div><div className="summary-row"><span>НДС в составе цены</span><strong>{snapshot ? formatPrice(snapshot.vat_total_kop) : '—'}</strong></div><div className="summary-row"><strong>Итого</strong><strong>{snapshot ? formatPrice(snapshot.total_kop) : '—'}</strong></div><Link href="/oformlenie" className="button button--primary button--large" aria-disabled={!snapshot}>Перейти к оформлению</Link><p className="cart-note">Доставка по России рассчитывается отдельно в зависимости от города и габаритов.</p></aside></div>
  </div></div>;
}
