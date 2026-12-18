import type { Metadata } from 'next';
import Link from 'next/link';
import { notFound } from 'next/navigation';
import BuyButton from '@/components/BuyButton';
import ProductCard from '@/components/ProductCard';
import { mediaUrl, serverGet } from '@/lib/api';
import { availabilityLabel, formatPrice, formatUnitPrice, availableStock } from '@/lib/commerce';
import type { CatalogProduct, Category, ProductDetails } from '@/lib/types';

type Params = Promise<{ slug: string }>;

async function loadDetails(slug: string) {
  return await serverGet<ProductDetails>('/api/catalog/products/' + encodeURIComponent(slug) + '/details', 90);
}

export async function generateMetadata({ params }: { params: Params }): Promise<Metadata> {
  const { slug } = await params;
  const data = await loadDetails(slug);
  if (!data) return { title: 'Товар не найден' };
  const product = data.product;
  return {
    title: product.seo_title || product.name,
    description: product.seo_description || product.short_description || product.name,
    alternates: { canonical: '/tovar/' + product.slug },
    openGraph: {
      type: 'website', title: product.seo_title || product.name,
      description: product.seo_description || product.short_description || undefined,
      images: data.images[0] ? [mediaUrl(data.images[0].file_path)] : undefined
    }
  };
}

export default async function ProductPage({ params }: { params: Params }) {
  const { slug } = await params;
  const data = await loadDetails(slug);
  if (!data) notFound();
  const product = data.product;
  const images = [...data.images].sort((a, b) => Number(b.is_main) - Number(a.is_main));
  const [categories, allProducts] = await Promise.all([
    serverGet<Category[]>('/api/catalog/categories', 120),
    data.related.length ? serverGet<CatalogProduct[]>('/api/catalog/product-cards?limit=100', 90) : Promise.resolve([])
  ]);
  const category = categories?.find(item => item.id === product.category_id);
  const relatedIds = new Set(data.related.map(item => item.id));
  const related = (allProducts ?? []).filter(item => relatedIds.has(item.id)).slice(0, 4);
  const site = process.env.PUBLIC_SITE_URL || 'http://localhost:3000';
  const jsonLd = {
    '@context': 'https://schema.org', '@type': 'Product',
    name: product.name, sku: product.sku,
    description: product.seo_description || product.short_description,
    image: images.map(image => mediaUrl(image.file_path)),
    offers: {
      '@type': 'Offer', priceCurrency: 'RUB',
      price: (product.price_kop / 100).toFixed(2),
      availability: product.availability === 'preorder' ? 'https://schema.org/PreOrder' : availableStock(product) > 0 ? 'https://schema.org/InStock' : 'https://schema.org/OutOfStock',
      url: site + '/tovar/' + product.slug
    }
  };
  const breadcrumbLd = {
    '@context': 'https://schema.org', '@type': 'BreadcrumbList',
    itemListElement: [
      { '@type': 'ListItem', position: 1, name: 'Главная', item: site + '/' },
      { '@type': 'ListItem', position: 2, name: 'Каталог', item: site + '/catalog' },
      ...(category ? [{ '@type': 'ListItem', position: 3, name: category.name, item: site + '/catalog/' + category.slug }] : []),
      { '@type': 'ListItem', position: category ? 4 : 3, name: product.name, item: site + '/tovar/' + product.slug }
    ]
  };

  return <div className="page-wrap"><div className="container">
    <div className="breadcrumbs"><Link href="/">Главная</Link><span>/</span><Link href="/catalog">Каталог</Link><span>/</span>{category && <><Link href={'/catalog/' + category.slug}>{category.name}</Link><span>/</span></>}<span>{product.name}</span></div>
    <div className="product-detail-layout">
      <div className="product-gallery"><div className="product-gallery__main">{images[0] ? <img src={mediaUrl(images[0].file_path)} alt={images[0].alt || product.name} width="900" height="900" /> : <span className="image-placeholder">JC</span>}</div>
        {images.length > 1 && <div className="product-gallery__thumbs">{images.slice(1).map((image, index) => <img key={index} src={mediaUrl(image.file_path)} alt={image.alt || product.name} width="100" height="100" loading="lazy" />)}</div>}
      </div>
      <div className="product-detail-copy">
        <div className="eyebrow">{product.is_bundle ? 'Готовый комплект' : 'Товар каталога'} · {product.sku}</div><h1>{product.name}</h1><p className="lead">{product.short_description}</p>
        <div className="product-detail-price">{formatPrice(product.price_kop)}</div><div className="product-unit-price">Цена за единицу: {formatUnitPrice(product)}</div>
        <div className="product-facts"><span className="product-fact">{availabilityLabel(product)}</span><span className="product-fact">НДС: {product.vat_rate === 'none' ? 'без НДС' : product.vat_rate + '%'}</span>{product.is_marked && <span className="product-fact">Маркируемый товар</span>}</div>
        <BuyButton product={product} />
        {data.price_tiers.length > 0 && <div className="detail-section"><h3>Оптовые цены</h3><div className="bundle-list">{data.price_tiers.map(tier => <div className="bundle-row" key={String(tier.min_qty)}><span>От {tier.min_qty} шт.</span><strong>{formatPrice(tier.price_kop)}</strong></div>)}</div></div>}
      </div>
    </div>
    {data.bundle_items.length > 0 && <section className="detail-section"><h2>Состав комплекта</h2><div className="bundle-list">{data.bundle_items.map(item => <div className="bundle-row" key={item.product_id}><span>{item.name} · {item.sku}</span><strong>{item.quantity} шт.</strong></div>)}</div></section>}
    {product.description_html && <section className="detail-section"><h2>Описание</h2><div className="product-detail-description" dangerouslySetInnerHTML={{ __html: product.description_html }} /></section>}
    {Object.keys(product.attributes ?? {}).length > 0 && <section className="detail-section"><h2>Характеристики</h2><div className="bundle-list">{Object.entries(product.attributes).map(([key, value]) => <div className="bundle-row" key={key}><span>{key}</span><strong>{String(value)}</strong></div>)}</div></section>}
    {related.length > 0 && <section className="detail-section"><div className="section-heading"><h2>С этим товаром берут</h2></div><div className="product-grid">{related.map(item => <ProductCard key={item.id} product={item} />)}</div></section>}
    <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(jsonLd).replace(/</g, '\\u003c') }} />
    <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(breadcrumbLd).replace(/</g, '\\u003c') }} />
  </div></div>;
}
