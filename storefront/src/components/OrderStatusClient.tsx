'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';
import { browserRequest } from '@/lib/api';
import { formatPrice } from '@/lib/commerce';
import type { CustomerOrder } from '@/lib/types';
import OrderPayment from '@/components/OrderPayment';

const names: Record<string, string> = {
  new: 'Новый', waiting_delivery_calculation: 'Ожидает расчёта доставки',
  invoice_issued: 'Счёт выставлен', awaiting_payment: 'Ожидает оплаты',
  paid: 'Оплачен', ready_for_pickup: 'Готов к выдаче',
  handed_to_carrier: 'Передан в транспортную компанию', completed: 'Выполнен', cancelled: 'Отменён'
};

export default function OrderStatusClient({ orderNumber }: { orderNumber: string }) {
  const [order, setOrder] = useState<CustomerOrder | null>(null);
  const [message, setMessage] = useState('Загружаем заказ…');
  useEffect(() => {
    browserRequest<CustomerOrder[]>('/api/orders').then(rows => {
      const match = rows.find(row => row.order_number === orderNumber);
      setOrder(match ?? null);
      setMessage(match ? '' : 'Заказ не найден в вашем аккаунте. Войдите под учётной записью, с которой он был оформлен.');
    }).catch(error => setMessage(error instanceof Error ? error.message : 'Не удалось загрузить заказ.'));
  }, [orderNumber]);
  if (!order) return <div className="empty-state"><h2>Информация о заказе</h2><p>{message}</p><Link href="/login" className="button button--primary">Войти в кабинет</Link></div>;
  return <div className="order-summary"><div className="eyebrow">Информация о заказе</div><div className="order-number">{order.order_number}</div><span className="status-pill">{names[order.status] || order.status}</span>
    <div className="order-totals"><div className="summary-row"><span>Товары</span><strong>{formatPrice(order.subtotal_kop)}</strong></div><div className="summary-row"><span>НДС в составе цены</span><strong>{formatPrice(order.vat_total_kop)}</strong></div><div className="summary-row"><strong>Итого без доставки</strong><strong>{formatPrice(order.total_kop)}</strong></div></div>
    <OrderPayment orderId={order.id} orderNumber={order.order_number} orderStatus={order.status} paymentStatus={order.payment_status} deliveryStatus={order.delivery_cost_status} />
  </div>;
}
