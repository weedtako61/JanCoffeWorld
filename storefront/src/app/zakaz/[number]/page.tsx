import Link from 'next/link';
import type { Metadata } from 'next';
import { notFound } from 'next/navigation';
import OrderPayment from '@/components/OrderPayment';
import OrderStatusClient from '@/components/OrderStatusClient';
import { formatPrice } from '@/lib/commerce';
import { serverGet } from '@/lib/api';
import type { CustomerOrder } from '@/lib/types';

export const metadata: Metadata = { title: 'Информация о заказе', robots: { index: false, follow: false } };
type Params = Promise<{ number: string }>;
type Search = Promise<{ token?: string }>;

const names: Record<string, string> = {
  new: 'Новый', waiting_delivery_calculation: 'Ожидает расчёта доставки',
  invoice_issued: 'Счёт выставлен', awaiting_payment: 'Ожидает оплаты',
  paid: 'Оплачен', ready_for_pickup: 'Готов к выдаче',
  handed_to_carrier: 'Передан в транспортную компанию', completed: 'Выполнен', cancelled: 'Отменён'
};

export default async function OrderPage({ params, searchParams }: { params: Params; searchParams: Search }) {
  const { number } = await params;
  const { token = '' } = await searchParams;
  if (!token) return <div className="page-wrap"><div className="container"><div className="breadcrumbs"><Link href="/">Главная</Link><span>/</span><span>Заказ</span></div><OrderStatusClient orderNumber={number} /></div></div>;
  const order = await serverGet<CustomerOrder>('/api/orders/' + encodeURIComponent(number) + '/guest?token=' + encodeURIComponent(token), 0);
  if (!order) notFound();
  return <div className="page-wrap"><div className="container">
    <div className="breadcrumbs"><Link href="/">Главная</Link><span>/</span><span>Заказ</span></div>
    <div className="order-summary"><div className="eyebrow">Заказ оформлен</div><div className="order-number">{order.order_number}</div><p className="muted">Подтверждение отправлено на указанный email.</p><span className="status-pill">{names[order.status] || order.status}</span>
      <div className="order-totals"><div className="summary-row"><span>Товары</span><strong>{formatPrice(order.subtotal_kop)}</strong></div><div className="summary-row"><span>НДС в составе цены</span><strong>{formatPrice(order.vat_total_kop)}</strong></div><div className="summary-row"><strong>Итого без доставки</strong><strong>{formatPrice(order.total_kop)}</strong></div></div>
      <OrderPayment orderId={order.id} orderNumber={order.order_number} orderStatus={order.status} paymentStatus={order.payment_status} deliveryStatus={order.delivery_cost_status} token={token} />
      <p className="form-hint">Сохраните ссылку из письма для просмотра заказа. Не передавайте токен доступа третьим лицам.</p>
      <p className="muted">Чтобы повторять покупки и хранить документы, <Link href={'/register?order=' + encodeURIComponent(order.order_number) + '&token=' + encodeURIComponent(token)}>создайте пароль</Link> или <Link href="/login">войдите</Link>.</p>
    </div>
  </div></div>;
}
