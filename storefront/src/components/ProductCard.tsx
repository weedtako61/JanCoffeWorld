'use client';

import Image from 'next/image';

import Link from 'next/link';
import { useState } from 'react';
import { mediaUrl } from '@/lib/api';
import { availabilityLabel, formatPrice, formatUnitPrice, availableStock } from '@/lib/commerce';
import { useCartStore } from '@/lib/cart-store';
import type { CatalogProduct } from '@/lib/types';

export default function ProductCard({ product }: { product: CatalogProduct }) {
  const addItem = useCartStore(state => state.addItem);
  const [added, setAdded] = useState(false);
  const tiers = [...(product.price_tiers ?? [])].sort((a, b) => Number(a.min_qty) - Number(b.min_qty));
  function add() {
    addItem(product);
    setAdded(true);
    window.setTimeout(() => setAdded(false), 1300);
  }
  return <article className="product-card">
    <Link href={'/tovar/' + encodeURIComponent(product.slug)} className="product-card__image">
      {product.main_image ? <Image src={mediaUrl(product.main_image)} alt={product.image_alt || product.name} width={560} height={440} sizes="(max-width: 720px) 50vw, (max-width: 1000px) 33vw, 25vw" /> : <span className="image-placeholder">JC</span>}
      {product.is_bundle && <span className="image-tag">Комплект</span>}{product.is_marked && <span className="marked-tag">Маркировка</span>}
    </Link>
    <div className="product-card__body">
      <div className="product-sku">АРТИКУЛ {product.sku}</div>
      <Link href={'/tovar/' + encodeURIComponent(product.slug)} className="product-card__title">{product.name}</Link>
      <div className="availability"><span className={product.availability === 'preorder' ? 'availability-dot availability-dot--muted' : 'availability-dot'} />{availabilityLabel(product)}</div>
      <div className="product-prices"><strong>{formatPrice(product.price_kop)}</strong><span>{formatUnitPrice(product)}</span></div>
      {tiers[0] && <p className="tier-hint">Опт: от {tiers[0].min_qty} шт. — {formatPrice(tiers[0].price_kop)}</p>}
      <button className="button button--primary product-add" onClick={add} disabled={product.availability !== 'preorder' && availableStock(product) <= 0}>{added ? 'Добавлено ✓' : 'В корзину'}</button>
    </div>
  </article>;
}
