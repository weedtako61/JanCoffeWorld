import type { CatalogProduct, Numeric } from '@/lib/types';

export function asNumber(value: Numeric | null | undefined): number {
  const result = Number(value ?? 0);
  return Number.isFinite(result) ? result : 0;
}

export function formatPrice(kopecks: number | null | undefined): string {
  return new Intl.NumberFormat('ru-RU', { style: 'currency', currency: 'RUB', maximumFractionDigits: 0 }).format((kopecks ?? 0) / 100);
}

export function formatUnitPrice(product: CatalogProduct): string {
  const pack = asNumber(product.units_per_pack);
  return pack > 0 ? formatPrice(Math.round(product.price_kop / pack)) + '/' + product.base_unit : '';
}

export function availableStock(product: CatalogProduct): number {
  return Math.max(0, asNumber(product.stock_quantity) - asNumber(product.reserved_quantity));
}

export function availabilityLabel(product: CatalogProduct): string {
  if (product.availability === 'preorder') return product.lead_time_text ? 'Под заказ · ' + product.lead_time_text : 'Под заказ';
  const count = availableStock(product);
  return count > 0 ? 'В наличии: ' + new Intl.NumberFormat('ru-RU', { maximumFractionDigits: 0 }).format(count) + ' шт.' : 'Нет в наличии';
}

const UNIT_FACTOR: Record<string, number> = { г: 1, кг: 1000, мл: 1, л: 1000, шт: 1 };

export function packsForConsumption(product: CatalogProduct, consumption: number, unit: string, portions: number): number {
  const suppliedFactor = UNIT_FACTOR[unit];
  const packFactor = UNIT_FACTOR[product.base_unit];
  const packSize = asNumber(product.units_per_pack);
  if (!suppliedFactor || !packFactor || packSize <= 0) return 0;
  const family = (value: string) => ['г', 'кг'].includes(value) ? 'mass' : ['мл', 'л'].includes(value) ? 'volume' : 'count';
  if (family(unit) !== family(product.base_unit)) return 0;
  return Math.ceil(consumption * portions * suppliedFactor / (packSize * packFactor));
}
