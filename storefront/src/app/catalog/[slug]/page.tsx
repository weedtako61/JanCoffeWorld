import Link from 'next/link';
import type { Metadata } from 'next';
import { notFound } from 'next/navigation';
import ProductCard from '@/components/ProductCard';
import CatalogFilters from '@/components/CatalogFilters';
import { serverGet } from '@/lib/api';
import type { CatalogProduct, Category, CategoryAttribute } from '@/lib/types';

type RouteParams = Promise<{ slug: string }>;
type QueryParams = Promise<Record<string, string | string[] | undefined>>;

async function loadCategory(slug: string) {
  const categories = await serverGet<Category[]>('/api/catalog/categories', 120);
  return categories?.find(category => category.slug === slug) ?? null;
}

export async function generateMetadata({ params }: { params: RouteParams }): Promise<Metadata> {
  const { slug } = await params;
  const category = await loadCategory(slug);
  if (!category) return { title: 'Категория не найдена' };
  return {
    title: category.seo_title || category.name + ' — товары для кофеен',
    description: category.seo_description || category.description || 'Товары для кофеен с доставкой по России.',
    alternates: { canonical: '/catalog/' + slug },
    openGraph: { title: category.seo_title || category.name, description: category.seo_description || category.description || undefined }
  };
}

export default async function CategoryPage({ params, searchParams }: { params: RouteParams; searchParams: QueryParams }) {
  const { slug } = await params;
  const search = await searchParams;
  const category = await loadCategory(slug);
  if (!category) notFound();
  const page = Math.max(1, Number(search.page) || 1);
  const query = new URLSearchParams({
    category: slug, limit: '24', offset: String((page - 1) * 24),
    sort: typeof search.sort === 'string' ? search.sort : 'newest'
  });
  if (search.in_stock === 'true' || search.in_stock === 'false') query.set('in_stock', String(search.in_stock));
  if (typeof search.min_price === 'string' && search.min_price) query.set('min_price_kop', String(Math.round(Number(search.min_price) * 100)));
  if (typeof search.max_price === 'string' && search.max_price) query.set('max_price_kop', String(Math.round(Number(search.max_price) * 100)));
  for (const [key, value] of Object.entries(search)) if (key.startsWith('attr_') && typeof value === 'string') query.set(key, value);
  const [attributes, products] = await Promise.all([
    serverGet<CategoryAttribute[]>('/api/catalog/categories/' + encodeURIComponent(slug) + '/attributes', 120),
    serverGet<CatalogProduct[]>('/api/catalog/product-cards?' + query.toString(), 45)
  ]);
  const rows = products ?? [];
  const current: Record<string, string> = {};
  for (const [key, value] of Object.entries(search)) if (typeof value === 'string') current[key] = value;
  const listLd = {
    '@context': 'https://schema.org', '@type': 'ItemList', itemListElement: rows.map((product, index) => ({
      '@type': 'ListItem', position: (page - 1) * 24 + index + 1,
      url: (process.env.PUBLIC_SITE_URL || 'http://localhost:3000') + '/tovar/' + product.slug,
      name: product.name
    }))
  };
  return <div className="page-wrap"><div className="container">
    <div className="breadcrumbs"><Link href="/">Главная</Link><span>/</span><Link href="/catalog">Каталог</Link><span>/</span><span>{category.name}</span></div>
    <div className="page-heading"><div className="eyebrow">Каталог · категория</div><h1>{category.name}</h1>{category.description && <p className="lead">{category.description}</p>}</div>
    <div className="catalog-layout"><CatalogFilters action={'/catalog/' + slug} attributes={attributes ?? []} current={current} /><div>
      <div className="catalog-results-head"><span>{rows.length} товаров на странице</span><span>24 позиции на страницу</span></div>
      <div className="product-grid">{rows.map(product => <ProductCard key={product.id} product={product} />)}</div>
      {!rows.length && <div className="empty-state"><h2>В этой категории пока нет товаров</h2><p>Посмотрите другие разделы каталога.</p><Link className="button button--outline" href="/catalog">Все категории</Link></div>}
      <div className="pagination">{page > 1 && <Link href={'/catalog/' + slug + '?' + new URLSearchParams({ ...current, page: String(page - 1) }).toString()}>← Назад</Link>}<span>Страница {page}</span>{rows.length === 24 && <Link href={'/catalog/' + slug + '?' + new URLSearchParams({ ...current, page: String(page + 1) }).toString()}>Дальше →</Link>}</div>
    </div></div>
    <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(listLd).replace(/</g, '\\u003c') }} />
  </div></div>;
}
