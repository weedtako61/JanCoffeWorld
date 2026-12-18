import Link from 'next/link';
import type { Metadata } from 'next';
import CalculatorClient from '@/components/CalculatorClient';
import { serverGet } from '@/lib/api';
import type { CatalogProduct, DrinkRecipe } from '@/lib/types';

export const metadata: Metadata = {
  title: 'Калькулятор себестоимости напитка',
  description: 'Рассчитайте себестоимость эспрессо, капучино, латте или собственного напитка по актуальным ценам каталога.',
  alternates: { canonical: '/kalkulyator' }
};

export default async function CalculatorPage() {
  const [recipes, products] = await Promise.all([
    serverGet<DrinkRecipe[]>('/api/calculator/recipes', 120),
    serverGet<CatalogProduct[]>('/api/catalog/product-cards?limit=100', 60)
  ]);
  return <div className="page-wrap"><div className="container">
    <div className="breadcrumbs"><Link href="/">Главная</Link><span>/</span><span>Калькулятор</span></div>
    <div className="page-heading"><div className="eyebrow">Управляйте маржинальностью</div><h1>Сколько стоит одна чашка?</h1><p className="lead">Выберите шаблон напитка или соберите свой рецепт. Расчёт использует цены каталога и нормы расхода на одну порцию.</p></div>
    <CalculatorClient recipes={recipes ?? []} products={products ?? []} />
  </div></div>;
}
