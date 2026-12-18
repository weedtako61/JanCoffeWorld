import type { MetadataRoute } from 'next';
import { serverGet } from '@/lib/api';
import type { CatalogProduct, Category } from '@/lib/types';

export default async function sitemap(): Promise<MetadataRoute.Sitemap> {
  const base = (process.env.PUBLIC_SITE_URL || 'http://localhost:3000').replace(/\/$/, '');
  const [categories, products] = await Promise.all([
    serverGet<Category[]>('/api/catalog/categories', 300),
    serverGet<CatalogProduct[]>('/api/catalog/product-cards?limit=100', 300)
  ]);
  const entries: MetadataRoute.Sitemap = [
    { url: base, changeFrequency: 'daily', priority: 1 },
    { url: base + '/catalog', changeFrequency: 'daily', priority: 0.9 },
    { url: base + '/kalkulyator', changeFrequency: 'weekly', priority: 0.6 }
  ];
  for (const category of categories ?? []) {
    if (category.parent_id === null) entries.push({ url: base + '/catalog/' + category.slug, changeFrequency: 'daily', priority: 0.8 });
  }
  for (const product of products ?? []) {
    entries.push({ url: base + '/tovar/' + product.slug, changeFrequency: 'daily', priority: 0.7, lastModified: new Date() });
  }
  return entries;
}
