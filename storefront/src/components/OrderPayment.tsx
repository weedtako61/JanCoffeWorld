'use client';

import { useState } from 'react';
import { browserRequest } from '@/lib/api';
import DownloadInvoiceButton from '@/components/DownloadInvoiceButton';

export default function OrderPayment({ orderId, orderNumber, orderStatus, paymentStatus, deliveryStatus, token }: { orderId: number; orderNumber: string; orderStatus: string; paymentStatus: string; deliveryStatus: string; token?: string }) {
  const [message, setMessage] = useState('');
  const [busy, setBusy] = useState(false);

  async function pay() {
    setBusy(true); setMessage('');
    try {
      const headers: Record<string, string> = {};
      if (token) headers['X-Order-Access-Token'] = token;
      const result = await browserRequest<{ confirmation_url?: string }>('/api/integrations/payments/yookassa/order/' + orderId + '?method=sbp', { method: 'POST', headers });
      if (result.confirmation_url) window.location.assign(result.confirmation_url);
      else setMessage('Платёж создан, но ссылка подтверждения не получена.');
    } catch (error) { setMessage(error instanceof Error ? error.message : 'Не удалось перейти к оплате.'); }
    finally { setBusy(false); }
  }

  return <div className="order-actions">
    {orderStatus === 'awaiting_payment' && paymentStatus === 'pending' && deliveryStatus === 'calculated' && <button className="button button--primary button--large" onClick={() => void pay()} disabled={busy}>{busy ? 'Создаём платёж…' : 'Оплатить онлайн · карта или СБП'}</button>}
    {deliveryStatus !== 'calculated' && <p className="form-hint">Ссылка на оплату появится после подтверждения стоимости доставки менеджером.</p>}
    {orderStatus === 'invoice_issued' && <p className="form-hint">Счёт для оплаты сформирован.</p>}
    <DownloadInvoiceButton orderNumber={orderNumber} guestToken={token} />
    {message && <p className="form-message" role="alert">{message}</p>}
  </div>;
}
