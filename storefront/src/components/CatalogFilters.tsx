import type { CategoryAttribute } from '@/lib/types';

export default function CatalogFilters({ action = '/catalog', attributes = [], current }: { action?: string; attributes?: CategoryAttribute[]; current: Record<string, string> }) {
  return <form className="filters-panel" action={action}>
    {current.q && <input type="hidden" name="q" value={current.q} />}
    <div className="filter-title">Подобрать товары</div>
    <label className="filter-field"><span>Цена от, ₽</span><input name="min_price" type="number" min="0" placeholder="0" defaultValue={current.min_price || ''} /></label>
    <label className="filter-field"><span>Цена до, ₽</span><input name="max_price" type="number" min="0" placeholder="Без ограничения" defaultValue={current.max_price || ''} /></label>
    <label className="filter-field"><span>Наличие</span><select name="in_stock" defaultValue={current.in_stock || ''}><option value="">Любое</option><option value="true">В наличии</option><option value="false">Нет в наличии</option></select></label>
    {attributes.filter(attribute => attribute.is_filterable).map(attribute => {
      const values = Array.isArray(attribute.options) ? attribute.options : [];
      return values.length ? <label className="filter-field" key={attribute.key}><span>{attribute.label}{attribute.unit ? ', ' + attribute.unit : ''}</span><select name={'attr_' + attribute.key} defaultValue={current['attr_' + attribute.key] || ''}><option value="">Все варианты</option>{values.map(value => <option key={String(value)} value={String(value)}>{String(value)}</option>)}</select></label> : null;
    })}
    <label className="filter-field"><span>Сортировка</span><select name="sort" defaultValue={current.sort || 'newest'}><option value="newest">Сначала новинки</option><option value="price_asc">Сначала дешевле</option><option value="price_desc">Сначала дороже</option><option value="name">По названию</option></select></label>
    <button className="button button--primary" type="submit">Показать товары</button><a className="reset-filters" href={action}>Сбросить фильтры</a>
  </form>;
}
