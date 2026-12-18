'use client';

import { useState } from 'react';
import { useCartStore } from '@/lib/cart-store';
import type { CatalogProduct } from '@/lib/types';

export default function BuyButton({ product }: { product: CatalogProduct }) {
  const addItem = useCartStore(state => state.addItem);
  const [quantity, setQuantity] = useState(1);
  const [added, setAdded] = useState(false);
  return <div className="buy-controls">
    <label className="quantity-control"><span className="sr-only">Количество</span><button type="button" onClick={() => setQuantity(value => Math.max(1, value - 1))} aria-label="Уменьшить">−</button><input type="number" min="1" max="9999" value={quantity} onChange={event => setQuantity(Math.max(1, Math.min(9999, Number(event.target.value) || 1)))} /><button type="button" onClick={() => setQuantity(value => Math.min(9999, value + 1))} aria-label="Увеличить">+</button></label>
    <button className="button button--primary button--large" onClick={() => { addItem(product, quantity); setAdded(true); }}>{added ? 'Добавлено в корзину ✓' : 'Добавить в корзину'}</button>
  </div>;
}
