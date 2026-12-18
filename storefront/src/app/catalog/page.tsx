import Link from 'next/link';
import type { Metadata } from 'next';
import ProductCard from '@/components/ProductCard';
import { serverGet } from '@/lib/api';
import type { CatalogProduct } from '@/lib/types';

export const metadata: Metadata = {
  title: 'Каталог товаров для кофеен',
  description: 'Кофе, чай, оборудование, сиропы, посуда To-Go, упаковка и сервис для кофеен.',
  alternates: { canonical: '/catalog' }
};

type Params = Promise<Record<string, string | string[] | undefined>>;

export default async function CatalogPage({ searchParams }: { searchParams: Params }) {
  const search = await searchParams;
  const q = typeof search.q === 'string' ? search.q.trim() : '';
  const page = Math.max(1, Number(search.page) || 1);
  const query = new URLSearchParams({ limit: '24', offset: String((page - 1) * 24), sort: typeof search.sort === 'string' ? search.sort : 'newest' });
  if (q) query.set('q', q);
  if (search.in_stock === 'true' || search.in_stock === 'false') query.set('in_stock', String(search.in_stock));
  if (typeof search.min_price === 'string' && search.min_price) query.set('min_price_kop', String(Math.round(Number(search.min_price) * 100)));
  if (typeof search.max_price === 'string' && search.max_price) query.set('max_price_kop', String(Math.round(Number(search.max_price) * 100)));
  for (const [key, value] of Object.entries(search)) if (key.startsWith('attr_') && typeof value === 'string') query.set(key, value);
  const products = await serverGet<CatalogProduct[]>('/api/catalog/product-cards?' + query.toString(), 45);
  const rows = products ?? [];
  return <div className="page-wrap"><div className="container">
    <div className="breadcrumbs"><Link href="/">Главная</Link><span>/</span><span>Каталог</span></div>
    <div className="page-heading"><div className="eyebrow">Всё для вашей кофейни</div><h1>{q ? 'Результаты поиска' : 'Каталог товаров'}</h1><p className="lead">{q ? 'По запросу «' + q + '»' : 'Оборудование, ингредиенты и расходные материалы — от запуска точки до ежедневного снабжения.'}</p></div>
    <div className="catalog-results-head"><span>{rows.length} товаров на странице</span><span>Показываем по 24 позиции</span></div>
    <div className="product-grid">{rows.map(product => <ProductCard key={product.id} product={product} />)}</div>
    {!rows.length && <div className="empty-state"><h2>Товары не найдены</h2><p>Измените запрос или откройте все категории каталога.</p><Link className="button button--outline" href="/catalog">Сбросить поиск</Link></div>}
    <div className="pagination">{page > 1 && <Link href={'/catalog?' + new URLSearchParams({ q, page: String(page - 1), sort: String(search.sort || 'newest') }).toString()}>← Назад</Link>}<span>Страница {page}</span>{rows.length === 24 && <Link href={'/catalog?' + new URLSearchParams({ q, page: String(page + 1), sort: String(search.sort || 'newest') }).toString()}>Дальше →</Link>}</div>
  </div></div>;
}
