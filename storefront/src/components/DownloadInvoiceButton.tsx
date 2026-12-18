'use client';

import { useState } from 'react';
import { apiUrl } from '@/lib/api';

export default function DownloadInvoiceButton({ orderNumber, guestToken }: { orderNumber: string; guestToken?: string }) {
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState('');
  async function download() {
    setBusy(true); setMessage('');
    try {
      const token = localStorage.getItem('jcw_access_token') || '';
      const headers: Record<string, string> = {};
      if (token) headers.Authorization = 'Bearer ' + token;
      if (guestToken) headers['X-Order-Access-Token'] = guestToken;
      const response = await fetch(apiUrl('/api/orders/' + encodeURIComponent(orderNumber) + '/invoice'), { headers, credentials: 'include' });
      if (!response.ok) throw new Error('Счёт ещё не сформирован или недоступен.');
      const blobUrl = URL.createObjectURL(await response.blob());
      const link = document.createElement('a');
      link.href = blobUrl; link.download = orderNumber + '.pdf'; link.click();
      URL.revokeObjectURL(blobUrl);
    } catch (error) { setMessage(error instanceof Error ? error.message : 'Не удалось скачать счёт.'); }
    finally { setBusy(false); }
  }
  return <><button className="text-button" onClick={() => void download()} disabled={busy}>{busy ? 'Загружаем…' : 'Скачать счёт PDF'}</button>{message && <small className="form-message">{message}</small>}</>;
}
