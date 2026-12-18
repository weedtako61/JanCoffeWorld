import Link from 'next/link';
import ProductCard from '@/components/ProductCard';
import { serverGet } from '@/lib/api';
import type { CatalogProduct, Category } from '@/lib/types';

const numberByCategory: Record<string, string> = { sets: '01', drinks: '02', syrups: '03', equipment: '04', accessories: '05', togo: '06', service: '07' };

export default async function HomePage() {
  const [categories, sets, coffee] = await Promise.all([
    serverGet<Category[]>('/api/catalog/categories', 120),
    serverGet<CatalogProduct[]>('/api/catalog/product-cards?category=sets&limit=3', 90),
    serverGet<CatalogProduct[]>('/api/catalog/product-cards?category=coffee&limit=4', 90)
  ]);
  const roots = (categories ?? []).filter(item => item.parent_id === null);
  const formats = [
    ['Кофе с собой', 'set-001', 'Компактная точка с быстрым обслуживанием'],
    ['Кофейня с посадкой', 'set-002', 'Оборудование для полноценного бара'],
    ['Корнер в бизнес-центре', 'set-003', 'Продуманный старт небольшой точки']
  ];
  return <>
    <section className="hero"><div className="container"><div className="hero-panel">
      <div className="hero-copy"><div className="eyebrow">Поставщик для кофейного бизнеса</div><h1>Открыть кофейню <em>под ключ.</em></h1><p>Оборудование, кофе, ингредиенты и упаковка. Соберём всё для запуска одной точкой закупки — с единым счётом и доставкой транспортной компанией.</p><div className="hero-actions"><Link href="/catalog/sets" className="button button--primary button--large">Запустить кофейню под ключ</Link><Link href="/kalkulyator" className="button button--outline button--large">Посчитать цену напитка</Link></div></div>
      <div className="hero-art" aria-hidden="true"><span className="hero-bubble hero-bubble--one">Комплект под вашу точку</span><span className="hero-bubble hero-bubble--two">Поставки по России</span></div>
    </div></div></section>
    <section className="section"><div className="container"><div className="section-heading"><div><div className="eyebrow">Под ваш формат</div><h2>С чего начинается кофейня</h2></div><p>Комплекты из реальных товаров каталога</p></div><div className="category-grid">{formats.map(([name, slug, description], i) => <Link className="category-tile" href={'/tovar/' + slug} key={slug}><span>ГОТОВЫЙ КОМПЛЕКТ · 0{i + 1}</span><strong>{name}</strong><small className="muted">{description}</small></Link>)}</div></div></section>
    <section className="section"><div className="container"><div className="section-heading"><div><div className="eyebrow">Всё в одном месте</div><h2>Категории каталога</h2></div><Link className="text-button" href="/catalog">Весь каталог →</Link></div><div className="category-grid">{roots.map(category => <Link className="category-tile" href={'/catalog/' + category.slug} key={category.id}><span>КАТЕГОРИЯ {numberByCategory[category.slug] || '08'}</span><strong>{category.name}</strong><i>↗</i></Link>)}</div></div></section>
    {(sets ?? []).length > 0 && <section className="section"><div className="container"><div className="section-heading"><div><div className="eyebrow">Готовые решения</div><h2>Комплекты для быстрого старта</h2></div><Link className="text-button" href="/catalog/sets">Смотреть комплекты →</Link></div><div className="product-grid">{sets!.map(product => <ProductCard key={product.id} product={product} />)}</div></div></section>}
    <section className="section"><div className="container"><div className="section-heading"><div><div className="eyebrow">Продумано для HoReCa</div><h2>Поставки, на которые можно опереться</h2></div></div><div className="value-grid"><div className="value-card"><b>Доставка по России</b><p>Самовывоз и перевозчики для коробок, оборудования и тяжёлых грузов.</p></div><div className="value-card"><b>Счёт для бизнеса</b><p>Заказ для ИП и организаций с документами и сохранёнными реквизитами.</p></div><div className="value-card"><b>Повторные закупки</b><p>История заказов и повторение корзины из личного кабинета.</p></div><div className="value-card"><b>Экономика чашки</b><p>Рассчитайте себестоимость и рекомендуемую цену напитка.</p></div></div></div></section>
    {(coffee ?? []).length > 0 && <section className="section"><div className="container"><div className="section-heading"><div><div className="eyebrow">Популярная категория</div><h2>Зерновой кофе HoReCa</h2></div><Link className="text-button" href="/catalog/coffee">В каталог кофе →</Link></div><div className="product-grid">{coffee!.map(product => <ProductCard key={product.id} product={product} />)}</div></div></section>}
    <section className="section"><div className="container"><div className="section-heading"><div><div className="eyebrow">Частые вопросы</div><h2>Перед первой закупкой</h2></div></div><div className="faq-grid">
      <details className="faq-item"><summary>Можно заказать комплект для открытия кофейни?</summary><p>Да. Выберите формат, добавьте комплект и при необходимости дополните его ингредиентами, посудой и расходниками.</p></details>
      <details className="faq-item"><summary>Работаете с юридическими лицами и ИП?</summary><p>Да. При оформлении укажите ИНН и выберите плательщика «Юрлицо / ИП», чтобы запросить счёт.</p></details>
      <details className="faq-item"><summary>Можно заказать доставку в регион?</summary><p>Да. Выберите транспортную компанию. Стоимость отправления менеджер подтвердит после оформления.</p></details>
      <details className="faq-item"><summary>Как узнать себестоимость напитка?</summary><p>Откройте калькулятор и выберите шаблон или добавьте ингредиенты вручную.</p></details>
    </div></div></section>
  </>;
}
