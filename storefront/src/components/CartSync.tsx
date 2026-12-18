'use client';

import { useEffect } from 'react';
import { browserRequest } from '@/lib/api';
import { useCartStore } from '@/lib/cart-store';
import type { CartSnapshot } from '@/lib/types';

export default function CartSync() {
  const items = useCartStore(state => state.items);
  const hydrated = useCartStore(state => state.hydrated);
  const setSnapshot = useCartStore(state => state.setSnapshot);
  const itemKey = JSON.stringify(items.map(item => ({ product_id: item.productId, quantity: item.quantity })));

  useEffect(() => { void useCartStore.persist.rehydrate(); }, []);
  useEffect(() => {
    if (!hydrated) return;
    if (!items.length) {
      setSnapshot({ items: [], subtotal_kop: 0, vat_total_kop: 0, total_kop: 0 });
      return;
    }
    const controller = new AbortController();
    browserRequest<CartSnapshot>('/api/cart/recalculate', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ items: items.map(item => ({ product_id: item.productId, quantity: item.quantity })) }),
      signal: controller.signal
    }).then(setSnapshot).catch(error => {
      if (!(error instanceof DOMException && error.name === 'AbortError')) setSnapshot(null);
    });
    return () => controller.abort();
  }, [hydrated, itemKey, items, setSnapshot]);

  return null;
}
