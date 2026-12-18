import type { Metadata } from 'next';
import CabinetClient from '@/components/CabinetClient';
import { serverGet } from '@/lib/api';
import type { CatalogProduct } from '@/lib/types';

export const metadata: Metadata = { title: 'Личный кабинет', robots: { index: false, follow: false } };

export default async function CabinetPage() {
  const products = await serverGet<CatalogProduct[]>('/api/catalog/product-cards?limit=100', 30);
  return <div className="page-wrap"><div className="container"><div className="page-heading"><div className="eyebrow">Ваш бизнес в одном месте</div><h1>Личный кабинет</h1><p className="lead">История заказов, повторные покупки, реквизиты и адреса доставки.</p></div><CabinetClient products={products ?? []} /></div></div>;
}
