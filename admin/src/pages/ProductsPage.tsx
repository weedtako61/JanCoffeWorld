import { useMemo, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { downloadFile, errorMessage, money, request } from '@/api';
import ProductEditor from '@/pages/ProductEditor';

interface ImportReport {
  dry_run: boolean; total: number; valid: number; errors: number;
  rows: Array<{ row: number; sku: string; name: string; ok: boolean; errors: string[] }>;
}

interface Category { id: number; name: string; parent_id: number | null }
interface Product {
  id: number; sku: string; name: string; category_id: number; price_kop: number;
  purchase_price_kop: number | null; stock_quantity: string; reserved_quantity: string;
  low_stock_threshold: string; is_active: boolean; is_demo: boolean; images: Array<{ file_path: string; is_main: boolean }>;
}
export default function ProductsPage() {
  const client = useQueryClient();
  const [search, setSearch] = useState('');
  const [category, setCategory] = useState('');
  const [active, setActive] = useState('all');
  const [stock, setStock] = useState('all');
  const [selected, setSelected] = useState<number[]>([]);
  const [percent, setPercent] = useState('5');
  const [bulkCategory, setBulkCategory] = useState('');
  const [editing, setEditing] = useState<number | null | undefined>(undefined);
  const [message, setMessage] = useState('');
  const [importFile, setImportFile] = useState<File | null>(null);
  const [importReport, setImportReport] = useState<ImportReport | null>(null);
  const [importBusy, setImportBusy] = useState(false);

  const params = new URLSearchParams({ limit: '1000' });
  if (search.trim()) params.set('search', search.trim());
  if (category) params.set('category_id', category);
  if (active !== 'all') params.set('active', active);
  if (stock !== 'all') params.set('in_stock', stock);
  const products = useQuery({
    queryKey: ['admin-products', search, category, active, stock],
    queryFn: () => request<Product[]>('/admin/products?' + params.toString())
  });
  const categories = useQuery({ queryKey: ['categories'], queryFn: () => request<Category[]>('/catalog/categories') });
  const bulk = useMutation({
    mutationFn: (body: Record<string, unknown>) => request<{ updated: number }>('/admin/products/bulk', {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body)
    }),
    onSuccess: result => {
      setMessage('Обновлено товаров: ' + result.updated);
      setSelected([]);
      void client.invalidateQueries({ queryKey: ['admin-products'] });
    },
    onError: error => setMessage(errorMessage(error))
  });
  const grouped = useMemo(() => (categories.data ?? []).filter(item => item.parent_id === null), [categories.data]);

  function doBulk(action: string, values: Record<string, unknown> = {}) {
    setMessage('');
    bulk.mutate({ ids: selected, action, ...values });
  }

  async function runImport(dryRun: boolean) {
    if (!importFile) return;
    setImportBusy(true);
    setMessage('');
    try {
      const form = new FormData();
      form.append('file', importFile);
      const result = await request<ImportReport>('/admin/products/import?dry_run=' + String(dryRun), {
        method: 'POST', body: form
      });
      setImportReport(result);
      if (!dryRun) {
        setMessage('Импорт завершён: обработано ' + result.valid + ' строк; ошибок ' + result.errors + '.');
        void client.invalidateQueries({ queryKey: ['admin-products'] });
      } else {
        setMessage('Предпросмотр готов: корректных строк ' + result.valid + ', ошибок ' + result.errors + '.');
      }
    } catch (error) {
      setMessage(errorMessage(error));
    } finally {
      setImportBusy(false);
    }
  }

  return <div>
    <div className="page-toolbar">
      <div className="toolbar-left"><input className="search-input" placeholder="Поиск по SKU или названию…" value={search} onChange={e => setSearch(e.target.value)} />
        <select className="input" style={{ width: 180 }} value={category} onChange={e => setCategory(e.target.value)}><option value="">Все категории</option>{grouped.map(row => <option key={row.id} value={row.id}>{row.name}</option>)}</select>
        <select className="input" style={{ width: 140 }} value={active} onChange={e => setActive(e.target.value)}><option value="all">Любой статус</option><option value="true">Опубликованы</option><option value="false">Скрыты</option></select>
        <select className="input" style={{ width: 140 }} value={stock} onChange={e => setStock(e.target.value)}><option value="all">Любой остаток</option><option value="true">В наличии</option><option value="false">Нет остатка</option></select>
      </div>
      <div className="toolbar-right">
        <label className="button secondary">Импорт CSV/XLSX<input type="file" accept=".csv,.xlsx,.xlsm" hidden onChange={event => {setImportFile(event.target.files?.[0] ?? null);setImportReport(null);setMessage('');}} /></label>
        <button className="button secondary" disabled={!importFile || importBusy} onClick={() => void runImport(true)}>Предпросмотр импорта</button>
        <button className="button secondary" onClick={() => void downloadFile('/admin/products/export?format=csv', 'products.csv')}>Экспорт CSV</button>
        <button className="button secondary" onClick={() => void downloadFile('/admin/products/export?format=xlsx', 'products.xlsx')}>Экспорт XLSX</button>
        <button className="button primary" onClick={() => setEditing(null)}>+ Добавить товар</button>
      </div>
    </div>
    {selected.length > 0 && <div className="card" style={{ marginBottom: 14 }}>
      <div className="page-toolbar" style={{ marginBottom: 0 }}><strong>Выбрано: {selected.length}</strong><div className="toolbar-right">
        <button className="button secondary small" onClick={() => doBulk('hide')}>Скрыть</button><button className="button secondary small" onClick={() => doBulk('show')}>Опубликовать</button>
        <label className="toolbar-check">Цена % <input className="input" style={{ width: 70 }} type="number" value={percent} onChange={e => setPercent(e.target.value)} /></label><button className="button secondary small" onClick={() => doBulk('price_percent', { percent })}>Изменить</button>
        <select className="input" style={{ width: 165 }} value={bulkCategory} onChange={e => setBulkCategory(e.target.value)}><option value="">Новая категория…</option>{grouped.map(row => <option key={row.id} value={row.id}>{row.name}</option>)}</select>
        <button className="button secondary small" disabled={!bulkCategory} onClick={() => doBulk('category', { category_id: Number(bulkCategory) })}>Перенести</button>
      </div></div>
    </div>}
    {importFile && <div className="card" style={{ marginBottom: 14 }}>
      <div className="card-head"><div><h2>Импорт каталога</h2><p>{importFile.name} · {(importFile.size / 1024).toFixed(1)} КБ</p></div><button className="button secondary small" onClick={() => {setImportFile(null);setImportReport(null);}}>Сбросить</button></div>
      <div className="notice warning">Сначала запустите предпросмотр. Импорт выполняет upsert по SKU; некорректные строки будут пропущены с отчётом об ошибках.</div>
      {importReport && <>
        <div className="inline-actions" style={{ margin: '12px 0' }}>
          <span className="pill">{importReport.total} строк</span><span className="pill green">{importReport.valid} корректных</span><span className={importReport.errors ? 'pill red' : 'pill green'}>{importReport.errors} ошибок</span>
          <button className="button primary small" disabled={importBusy || importReport.valid === 0} onClick={() => void runImport(false)}>Импортировать корректные строки</button>
        </div>
        <div className="table-wrap"><table><thead><tr><th>Строка</th><th>SKU</th><th>Товар</th><th>Проверка</th><th>Ошибки</th></tr></thead><tbody>
          {importReport.rows.map(row => <tr key={row.row}><td>{row.row}</td><td>{row.sku}</td><td>{row.name}</td><td><span className={row.ok ? 'pill green' : 'pill red'}>{row.ok ? 'Готово' : 'Ошибка'}</span></td><td>{row.errors.join('; ') || '—'}</td></tr>)}
        </tbody></table></div>
      </>}
      {importBusy && <div className="notice">Обрабатываем файл…</div>}
    </div>}
    {message && <div className="notice">{message}</div>}
    {products.isLoading && <div className="notice">Загружаем каталог…</div>}
    {products.isError && <div className="notice error">{errorMessage(products.error)}</div>}
    <section className="card">
      <div className="card-head"><div><h2>Товары</h2><p>{products.data?.length ?? 0} записей по текущему фильтру</p></div></div>
      <div className="table-wrap"><table><thead><tr><th><input type="checkbox" aria-label="Выбрать все" checked={Boolean(products.data?.length && selected.length === products.data.length)} onChange={e => setSelected(e.target.checked ? (products.data ?? []).map(row => row.id) : [])}/></th><th>Товар</th><th>Категория</th><th>Розница</th><th>Закупка</th><th>Остаток</th><th>Статус</th><th></th></tr></thead><tbody>
        {(products.data ?? []).map(row => <tr key={row.id}>
          <td><input type="checkbox" checked={selected.includes(row.id)} onChange={e => setSelected(current => e.target.checked ? [...current, row.id] : current.filter(id => id !== row.id))}/></td>
          <td><strong>{row.name}</strong><span className="table-sub">{row.sku}{row.is_demo ? ' · ДЕМО' : ''}</span></td>
          <td>{categories.data?.find(item => item.id === row.category_id)?.name || '—'}</td>
          <td>{money(row.price_kop)}</td><td>{row.purchase_price_kop === null ? <span className="pill amber">Не задана</span> : money(row.purchase_price_kop)}</td>
          <td>{(Number(row.stock_quantity) - Number(row.reserved_quantity)).toLocaleString('ru-RU')}</td>
          <td><span className={row.is_active ? 'pill green' : 'pill red'}>{row.is_active ? 'Опубликован' : 'Скрыт'}</span></td>
          <td><button className="button secondary small" onClick={() => setEditing(row.id)}>Открыть</button></td>
        </tr>)}
      </tbody></table></div>
      {!products.data?.length && !products.isLoading && <div className="empty-state">По заданным фильтрам товаров нет.</div>}
    </section>
    {editing !== undefined && <ProductEditor productId={editing} categories={categories.data ?? []} onClose={() => setEditing(undefined)} onSaved={() => { setEditing(undefined); void client.invalidateQueries({ queryKey: ['admin-products'] }); }} />}
  </div>;
}