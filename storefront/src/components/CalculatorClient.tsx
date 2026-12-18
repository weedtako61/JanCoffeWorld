'use client';

import { useMemo, useState } from 'react';
import { browserRequest } from '@/lib/api';
import { formatPrice, packsForConsumption } from '@/lib/commerce';
import { useCartStore } from '@/lib/cart-store';
import type { CatalogProduct, DrinkRecipe } from '@/lib/types';

interface Ingredient { product_id: number; quantity: number; unit: string }
interface RecipeDetail { id: number; name: string; suggested_markup_percent: number | string; items: Ingredient[] }
interface CostResult {
  cost_kop: number; selling_price_kop: number; margin_kop: number; margin_percent: number | string;
  items: Array<{ product_id: number; name: string; quantity: number; unit_cost_kop: number; cost_kop: number }>;
}
const UNITS = ['г', 'кг', 'мл', 'л', 'шт'];

export default function CalculatorClient({ recipes, products }: { recipes: DrinkRecipe[]; products: CatalogProduct[] }) {
  const [recipe, setRecipe] = useState('');
  const [ingredients, setIngredients] = useState<Ingredient[]>([]);
  const [markup, setMarkup] = useState(250);
  const [portions, setPortions] = useState(1);
  const [result, setResult] = useState<CostResult | null>(null);
  const [message, setMessage] = useState('');
  const [busy, setBusy] = useState(false);
  const addItem = useCartStore(state => state.addItem);
  const byId = useMemo(() => new Map(products.map(product => [product.id, product])), [products]);

  async function loadRecipe(value: string) {
    setRecipe(value); setResult(null); setMessage('');
    if (!value) { setIngredients([]); return; }
    try {
      const detail = await browserRequest<RecipeDetail>('/api/calculator/recipes/' + value);
      setIngredients(detail.items.map(item => ({ ...item, quantity: Number(item.quantity) })));
      setMarkup(Number(detail.suggested_markup_percent));
    } catch (error) { setMessage(error instanceof Error ? error.message : 'Не удалось загрузить рецепт.'); }
  }

  function patchIngredient(index: number, patch: Partial<Ingredient>) {
    setIngredients(rows => rows.map((row, i) => i === index ? { ...row, ...patch } : row));
    setResult(null);
  }

  async function calculate() {
    if (!ingredients.length || ingredients.some(row => !row.product_id || row.quantity <= 0)) { setMessage('Добавьте ингредиенты и укажите положительный расход.'); return; }
    setBusy(true); setMessage('');
    try {
      const data = await browserRequest<CostResult>('/api/calculator/cost', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ items: ingredients.map(item => ({ ...item })), markup_percent: markup })
      });
      setResult(data);
    } catch (error) { setMessage(error instanceof Error ? error.message : 'Не удалось рассчитать себестоимость.'); }
    finally { setBusy(false); }
  }

  function buyIngredients() {
    for (const item of ingredients) {
      const product = byId.get(item.product_id);
      if (product) {
        const packs = packsForConsumption(product, item.quantity, item.unit, portions);
        if (packs > 0) addItem(product, packs);
      }
    }
    setMessage('Нужные упаковки добавлены в корзину с округлением вверх.');
  }

  return <div className="calculator-layout">
    <section className="calculator-editor">
      <label className="form-field"><span>Готовый шаблон напитка</span><select value={recipe} onChange={event => void loadRecipe(event.target.value)}><option value="">Собрать свой рецепт</option>{recipes.map(item => <option value={item.id} key={item.id}>{item.name}</option>)}</select></label>
      <div className="calculator-heading"><h2>Ингредиенты на одну порцию</h2><button className="text-button" type="button" onClick={() => { const first = products[0]; if (first) setIngredients(rows => [...rows, { product_id: first.id, quantity: 10, unit: first.base_unit }]); }}>+ Добавить</button></div>
      {ingredients.map((item, index) => <div className="ingredient-row" key={index}>
        <select aria-label="Товар" value={item.product_id} onChange={event => { const product = byId.get(Number(event.target.value)); patchIngredient(index, { product_id: Number(event.target.value), unit: product?.base_unit || item.unit }); }}>{products.map(product => <option key={product.id} value={product.id}>{product.name}</option>)}</select>
        <input aria-label="Расход" type="number" min="0.001" step="0.001" value={item.quantity} onChange={event => patchIngredient(index, { quantity: Number(event.target.value) })} />
        <select aria-label="Единица измерения" value={item.unit} onChange={event => patchIngredient(index, { unit: event.target.value })}>{UNITS.map(unit => <option key={unit}>{unit}</option>)}</select>
        <button className="remove-ingredient" type="button" aria-label="Удалить" onClick={() => setIngredients(rows => rows.filter((_, i) => i !== index))}>×</button>
      </div>)}
      <div className="form-grid calculator-options"><label className="form-field"><span>Наценка, %</span><input type="number" min="0" max="10000" value={markup} onChange={event => { setMarkup(Number(event.target.value)); setResult(null); }} /></label><label className="form-field"><span>Порций для закупки</span><input type="number" min="1" max="10000" value={portions} onChange={event => setPortions(Math.max(1, Math.min(10000, Number(event.target.value) || 1)))} /></label></div>
      <button className="button button--primary button--large" onClick={() => void calculate()} disabled={busy}>{busy ? 'Считаем…' : 'Рассчитать себестоимость'}</button>
      {message && <p className="form-message">{message}</p>}
    </section>
    <aside className="calculator-result"><div className="section-kicker">Экономика напитка</div>
      {result ? <>
        <div className="result-line"><span>Себестоимость порции</span><strong>{formatPrice(result.cost_kop)}</strong></div>
        <div className="result-price"><small>Цена продажи</small><strong>{formatPrice(result.selling_price_kop)}</strong></div>
        <div className="result-line"><span>Маржа</span><strong>{formatPrice(result.margin_kop)} · {result.margin_percent}%</strong></div>
        <div className="result-lines">{result.items.map(line => <div key={line.product_id}><span>{line.name}</span><b>{formatPrice(line.cost_kop)}</b></div>)}</div>
        <button className="button button--primary button--large" onClick={buyIngredients}>Купить всё для {portions} порций</button>
      </> : <div className="result-empty"><span className="coffee-cup">◉</span><h3>Узнайте цену каждой чашки</h3><p>Выберите шаблон или соберите собственный рецепт. Расчёт использует цены каталога.</p></div>}
    </aside>
  </div>;
}
