import { useEffect, useMemo, useState, type FormEvent } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { downloadFile, errorMessage, request } from '@/api';
import TipTapEditor from '@/components/TipTapEditor';

interface Category { id: number; name: string }
interface ImageRow { id: number; file_path: string; is_main: boolean; sort_order: number; alt: string }
interface Tier { min_qty: string; price_kop: number }
interface BundleLine { product_id: string; quantity: string }
interface RelatedLine { id: string; type: string }
interface ProductDraft {
  sku: string; category_id: string; name: string; slug: string; short_description: string; description_html: string;
  price_kop: string; purchase_price_kop: string; vat_rate: string; base_unit: string; units_per_pack: string;
  stock_quantity: string; low_stock_threshold: string; availability: string; lead_time_text: string;
  is_service: boolean; is_bundle: boolean; is_marked: boolean; gtin: string;
  weight_g: string; length_mm: string; width_mm: string; height_mm: string;
  attributes_text: string; is_active: boolean; is_demo: boolean; seo_title: string; seo_description: string;
  price_tiers: Tier[]; bundle_items: BundleLine[]; related: RelatedLine[]; images: ImageRow[];
}
interface PimResponse { product: Record<string, unknown>; bundle_items: Array<{ product_id: number; quantity: string }>; related: Array<{ id: number; type: string }>; }

const blank = (): ProductDraft => ({
  sku: '', category_id: '', name: '', slug: '', short_description: '', description_html: '',
  price_kop: '0', purchase_price_kop: '', vat_rate: '22', base_unit: 'шт', units_per_pack: '1',
  stock_quantity: '0', low_stock_threshold: '0', availability: 'in_stock', lead_time_text: '',
  is_service: false, is_bundle: false, is_marked: false, gtin: '',
  weight_g: '', length_mm: '', width_mm: '', height_mm: '',
  attributes_text: '{}', is_active: true, is_demo: false, seo_title: '', seo_description: '',
  price_tiers: [], bundle_items: [], related: [], images: []
});
const tabs = ['Основное', 'Цена и НДС', 'Склад', 'Фото', 'Комплект', 'Характеристики', 'SEO', 'Маркировка'];
const transliteration: Record<string, string> = {
  а:'a',б:'b',в:'v',г:'g',д:'d',е:'e',ё:'yo',ж:'zh',з:'z',и:'i',й:'y',
  к:'k',л:'l',м:'m',н:'n',о:'o',п:'p',р:'r',с:'s',т:'t',у:'u',ф:'f',
  х:'h',ц:'ts',ч:'ch',ш:'sh',щ:'sch',ъ:'',ы:'y',ь:'',э:'e',ю:'yu',я:'ya'
};
function slugify(value: string): string {
  return value.toLowerCase().split('').map(char => transliteration[char] ?? char)
    .join('').replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');
}

export default function ProductEditor(props: { productId: number | null; categories: Category[]; onClose: () => void; onSaved: () => void }) {
  const queryClient = useQueryClient();
  const [currentId, setCurrentId] = useState<number | null>(props.productId);
  const [draft, setDraft] = useState<ProductDraft>(blank());
  const [tab, setTab] = useState(tabs[0]);
  const [message, setMessage] = useState('');
  const [busy, setBusy] = useState(false);
  const detail = useQuery({
    queryKey: ['product-pim', currentId],
    queryFn: () => request<PimResponse>('/admin/products/' + currentId + '/pim'),
    enabled: currentId !== null
  });
  useEffect(() => {
    if (!detail.data) return;
    const p = detail.data.product;
    setDraft({
      ...blank(),
      sku: String(p.sku ?? ''), category_id: String(p.category_id ?? ''),
      name: String(p.name ?? ''), slug: String(p.slug ?? ''),
      short_description: String(p.short_description ?? ''), description_html: String(p.description_html ?? ''),
      price_kop: String(p.price_kop ?? 0), purchase_price_kop: p.purchase_price_kop === null ? '' : String(p.purchase_price_kop ?? ''),
      vat_rate: String(p.vat_rate ?? '22'), base_unit: String(p.base_unit ?? 'шт'), units_per_pack: String(p.units_per_pack ?? '1'),
      stock_quantity: String(p.stock_quantity ?? '0'), low_stock_threshold: String(p.low_stock_threshold ?? '0'),
      availability: String(p.availability ?? 'in_stock'), lead_time_text: String(p.lead_time_text ?? ''),
      is_service: Boolean(p.is_service), is_bundle: Boolean(p.is_bundle), is_marked: Boolean(p.is_marked),
      gtin: String(p.gtin ?? ''), weight_g: String(p.weight_g ?? ''), length_mm: String(p.length_mm ?? ''),
      width_mm: String(p.width_mm ?? ''), height_mm: String(p.height_mm ?? ''),
      attributes_text: JSON.stringify(p.attributes ?? {}, null, 2), is_active: Boolean(p.is_active),
      is_demo: Boolean(p.is_demo), seo_title: String(p.seo_title ?? ''), seo_description: String(p.seo_description ?? ''),
      price_tiers: (p.price_tiers as Array<{ min_qty: string; price_kop: number }> ?? []).map(row => ({ min_qty: String(row.min_qty), price_kop: Number(row.price_kop) })),
      images: (p.images as ImageRow[] ?? []),
      bundle_items: detail.data.bundle_items.map(row => ({ product_id: String(row.product_id), quantity: row.quantity })),
      related: detail.data.related.map(row => ({ id: String(row.id), type: row.type }))
    });
  }, [detail.data]);
  useEffect(() => {
    if (!draft.category_id && props.categories.length) setDraft(current => ({ ...current, category_id: String(props.categories[0].id) }));
  }, [draft.category_id, props.categories]);

  const productFields = useMemo(() => ({
    sku: draft.sku.trim(), category_id: Number(draft.category_id), name: draft.name.trim(),
    slug: draft.slug.trim(), short_description: draft.short_description, description_html: draft.description_html,
    price_kop: Number(draft.price_kop), purchase_price_kop: draft.purchase_price_kop === '' ? null : Number(draft.purchase_price_kop),
    vat_rate: draft.vat_rate, base_unit: draft.base_unit, units_per_pack: draft.units_per_pack,
    stock_quantity: draft.stock_quantity, low_stock_threshold: draft.low_stock_threshold,
    availability: draft.availability, lead_time_text: draft.lead_time_text || null,
    is_service: draft.is_service, is_bundle: draft.is_bundle, is_marked: draft.is_marked,
    gtin: draft.gtin || null, weight_g: draft.weight_g ? Number(draft.weight_g) : null,
    length_mm: draft.length_mm ? Number(draft.length_mm) : null, width_mm: draft.width_mm ? Number(draft.width_mm) : null,
    height_mm: draft.height_mm ? Number(draft.height_mm) : null, attributes: (() => { try { return JSON.parse(draft.attributes_text || '{}'); } catch { return {}; } })(),
    is_active: draft.is_active, is_demo: draft.is_demo, seo_title: draft.seo_title || null,
    seo_description: draft.seo_description || null
  }), [draft]);

  function set<K extends keyof ProductDraft>(key: K, value: ProductDraft[K]) {
    setDraft(current => ({ ...current, [key]: value }));
  }
  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setBusy(true); setMessage('');
    try {
      try { JSON.parse(draft.attributes_text || '{}'); } catch { throw new Error('Характеристики должны быть корректным JSON.'); }
      const pimFields = { ...productFields } as Record<string, unknown>;
      delete pimFields.sku;
      delete pimFields.stock_quantity;
      if (!draft.sku.trim() || !draft.name.trim() || !draft.slug.trim() || !draft.category_id) throw new Error('Заполните SKU, категорию, название и URL.');
      if (productFields.price_kop < 0 || (draft.purchase_price_kop !== '' && productFields.purchase_price_kop !== null && productFields.purchase_price_kop < 0)) throw new Error('Цена не может быть отрицательной.');
      if (currentId === null) {
        const created = await request<{ id: number }>('/admin/products', {
          method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(productFields)
        });
        setCurrentId(created.id);
        await request('/admin/products/' + created.id + '/pim', {
          method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({
            ...pimFields, price_tiers: draft.price_tiers, bundle_items: draft.bundle_items.filter(row => row.product_id).map(row => ({ product_id: Number(row.product_id), quantity: row.quantity })),
            related: draft.related.map(row => ({ id: Number(row.id), type: row.type }))
          })
        });
      } else {
        await request('/admin/products/' + currentId + '/pim', {
          method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({
            ...pimFields, price_tiers: draft.price_tiers,
            bundle_items: draft.bundle_items.filter(row => row.product_id).map(row => ({ product_id: Number(row.product_id), quantity: row.quantity })),
            related: draft.related.filter(row => row.id).map(row => ({ id: Number(row.id), type: row.type }))
          })
        });
      }
      await queryClient.invalidateQueries({ queryKey: ['product-pim', currentId] });
      setMessage('Карточка товара сохранена.');
      props.onSaved();
    } catch (error) { setMessage(errorMessage(error)); }
    finally { setBusy(false); }
  }

  async function uploadImages(files: FileList | null) {
    if (!files?.length || currentId === null) { setMessage('Сначала сохраните товар, затем загрузите фотографии.'); return; }
    const form = new FormData();
    Array.from(files).forEach(file => form.append('files', file));
    setBusy(true); setMessage('');
    try {
      await request('/admin/products/' + currentId + '/images', { method: 'POST', body: form });
      await queryClient.invalidateQueries({ queryKey: ['product-pim', currentId] });
      setMessage('Фотографии загружены.');
    } catch (error) { setMessage(errorMessage(error)); }
    finally { setBusy(false); }
  }

  async function patchImage(image: ImageRow, patch: Partial<ImageRow>) {
    if (currentId === null) return;
    try {
      await request('/admin/products/' + currentId + '/images/' + image.id, {
        method: 'PATCH', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(patch)
      });
      await queryClient.invalidateQueries({ queryKey: ['product-pim', currentId] });
    } catch (error) { setMessage(errorMessage(error)); }
  }
  async function deleteImage(image: ImageRow) {
    if (currentId === null || !window.confirm('Удалить фотографию?')) return;
    try {
      await request('/admin/products/' + currentId + '/images/' + image.id, { method: 'DELETE' });
      await queryClient.invalidateQueries({ queryKey: ['product-pim', currentId] });
    } catch (error) { setMessage(errorMessage(error)); }
  }

  return <div className="modal-backdrop"><div className="modal">
    <div className="modal-head"><div><div className="eyebrow">PIM / КАРТОЧКА ТОВАРА</div><h2>{currentId === null ? 'Новый товар' : draft.name || 'Редактирование товара'}</h2></div><button className="modal-close" onClick={props.onClose}>×</button></div>
    <div className="modal-body">
      {currentId !== null && detail.isLoading && <div className="notice">Загружаем карточку товара…</div>}
      {detail.isError && <div className="notice error">{errorMessage(detail.error)}</div>}
      <div className="tabs">{tabs.map(item => <button type="button" key={item} className={tab === item ? 'tab active' : 'tab'} onClick={() => setTab(item)}>{item}</button>)}</div>
      <form className="stack-form" onSubmit={save}>
        {tab === 'Основное' && <>
          <div className="form-grid"><label className="form-field"><span>Артикул SKU</span><input required value={draft.sku} onChange={e => set('sku', e.target.value)} disabled={currentId !== null}/></label><label className="form-field"><span>Категория</span><select value={draft.category_id} onChange={e => set('category_id', e.target.value)}>{props.categories.map(row => <option key={row.id} value={row.id}>{row.name}</option>)}</select></label><label className="form-field"><span>Название</span><input required value={draft.name} onChange={e => { const name=e.target.value; setDraft(old => ({...old,name,slug:currentId === null ? slugify(name) : old.slug})); }}/></label><label className="form-field"><span>Slug / адрес</span><input required value={draft.slug} onChange={e => set('slug',e.target.value)}/></label><label className="form-field" style={{ gridColumn: '1 / -1' }}><span>Краткое описание</span><textarea rows={2} value={draft.short_description} onChange={e => set('short_description',e.target.value)}/></label></div>
          <label className="form-field"><span>Полное описание · TipTap</span><TipTapEditor value={draft.description_html} onChange={value => set('description_html',value)}/></label>
          <div className="form-grid"><label className="check-row"><input type="checkbox" checked={draft.is_active} onChange={e => set('is_active',e.target.checked)}/> Опубликован</label><label className="check-row"><input type="checkbox" checked={draft.is_demo} onChange={e => set('is_demo',e.target.checked)}/> Демонстрационный товар</label></div>
        </>}
        {tab === 'Цена и НДС' && <>
          <div className="form-grid three"><label className="form-field"><span>Розничная цена, коп.</span><input type="number" min="0" value={draft.price_kop} onChange={e => set('price_kop',e.target.value)}/></label><label className="form-field"><span>Закупка, коп.</span><input type="number" min="0" value={draft.purchase_price_kop} onChange={e => set('purchase_price_kop',e.target.value)}/></label><label className="form-field"><span>Ставка НДС</span><select value={draft.vat_rate} onChange={e => set('vat_rate',e.target.value)}>{['none','0','5','7','10','22'].map(v => <option key={v} value={v}>{v === 'none' ? 'Без НДС' : v + '%'}</option>)}</select></label><label className="form-field"><span>Единица</span><select value={draft.base_unit} onChange={e => set('base_unit',e.target.value)}>{['шт','кг','г','л','мл'].map(v => <option key={v}>{v}</option>)}</select></label><label className="form-field"><span>В упаковке</span><input type="number" step="0.001" min="0.001" value={draft.units_per_pack} onChange={e => set('units_per_pack',e.target.value)}/></label></div>
          <div className="card"><div className="card-head"><h3>Оптовые ступени цены</h3><button type="button" className="button secondary small" onClick={() => set('price_tiers',[...draft.price_tiers,{min_qty:'10',price_kop:Number(draft.price_kop)}])}>+ Ступень</button></div>
            {draft.price_tiers.map((row,index) => <div className="recipe-row" key={index}><label className="form-field"><span>От количества</span><input type="number" min="0.001" step="0.001" value={row.min_qty} onChange={e => set('price_tiers',draft.price_tiers.map((v,i)=>i===index?{...v,min_qty:e.target.value}:v))}/></label><label className="form-field"><span>Цена за упаковку, коп.</span><input type="number" min="0" value={row.price_kop} onChange={e => set('price_tiers',draft.price_tiers.map((v,i)=>i===index?{...v,price_kop:Number(e.target.value)}:v))}/></label><button type="button" className="button danger small" onClick={() => set('price_tiers',draft.price_tiers.filter((_,i)=>i!==index))}>Удалить</button></div>)}
          </div>
        </>}
        {tab === 'Склад' && <><div className="notice">Фактическое количество изменяется складскими документами, чтобы каждое движение попало в журнал.</div><div className="form-grid"><label className="form-field"><span>Текущий остаток</span><input disabled value={draft.stock_quantity}/></label><label className="form-field"><span>Порог критического остатка</span><input type="number" step="0.001" min="0" value={draft.low_stock_threshold} onChange={e => set('low_stock_threshold',e.target.value)}/></label><label className="form-field"><span>Доступность</span><select value={draft.availability} onChange={e => set('availability',e.target.value)}><option value="in_stock">В наличии</option><option value="preorder">Под заказ</option></select></label><label className="form-field"><span>Срок поставки</span><input value={draft.lead_time_text} onChange={e => set('lead_time_text',e.target.value)} placeholder="7–10 дней"/></label></div></>}
        {tab === 'Фото' && <><div className="page-toolbar"><label className="button secondary">Добавить фотографии<input type="file" accept="image/*" multiple hidden onChange={e => void uploadImages(e.target.files)}/></label>{currentId !== null && <button type="button" className="button secondary" type="button" onClick={() => void downloadFile('/admin/products/' + currentId + '/photos.zip', draft.sku + '-photos.zip')}>Скачать ZIP</button>}</div>
          <div className="card" onDragOver={event => event.preventDefault()} onDrop={event => { event.preventDefault(); void uploadImages(event.dataTransfer.files); }} style={{ marginBottom: 12, borderStyle: 'dashed', textAlign: 'center' }}>
            Перетащите сюда фотографии или воспользуйтесь кнопкой «Добавить фотографии».
            <small className="muted" style={{ display: 'block', marginTop: 5 }}>До 12 изображений на карточку; сервер проверяет содержимое, лимит размера и сохраняет WebP.</small>
          </div>
          <div className="image-grid">{draft.images.map(image => <div className="image-card" key={image.id}><img src={'/media/' + image.file_path} alt={image.alt}/><label className="form-field"><span>Alt-текст</span><input defaultValue={image.alt} onBlur={e => void patchImage(image,{alt:e.target.value})}/></label><div className="image-actions"><button type="button" onClick={() => void patchImage(image,{is_main:true})}>{image.is_main ? '✓ Главное' : 'Сделать главным'}</button><button type="button" onClick={() => void patchImage(image,{sort_order:Math.max(0,image.sort_order-1)})}>↑</button><button type="button" onClick={() => void patchImage(image,{sort_order:image.sort_order+1})}>↓</button><button type="button" onClick={() => void deleteImage(image)}>Удалить</button></div></div>)}</div>
          {!draft.images.length && <div className="empty-state">Фотографий пока нет. Можно добавить до 12 изображений WebP.</div>}</>}
        {tab === 'Комплект' && <><div className="notice">Для комплекта укажите реальные товары-компоненты и количество каждой позиции.</div><label className="check-row"><input type="checkbox" checked={draft.is_bundle} onChange={e => set('is_bundle',e.target.checked)}/> Это комплект</label>
          <div className="card"><div className="card-head"><h3>Состав комплекта</h3><button type="button" className="button secondary small" onClick={() => set('bundle_items',[...draft.bundle_items,{product_id:'',quantity:'1'}])}>+ Компонент</button></div>
          {draft.bundle_items.map((row,index)=><div className="recipe-row" key={index}><label className="form-field"><span>ID товара-компонента</span><input type="number" min="1" value={row.product_id} onChange={e=>set('bundle_items',draft.bundle_items.map((v,i)=>i===index?{...v,product_id:e.target.value}:v))}/></label><label className="form-field"><span>Количество в комплекте</span><input type="number" step="0.001" min="0.001" value={row.quantity} onChange={e=>set('bundle_items',draft.bundle_items.map((v,i)=>i===index?{...v,quantity:e.target.value}:v))}/></label><button type="button" className="button danger small" onClick={()=>set('bundle_items',draft.bundle_items.filter((_,i)=>i!==index))}>Удалить</button></div>)}</div>
          <div className="card"><div className="card-head"><h3>Связанные товары · cross-sell / аналог</h3><button type="button" className="button secondary small" onClick={()=>set('related',[...draft.related,{id:'',type:'cross_sell'}])}>+ Связь</button></div>
          {draft.related.map((row,index)=><div className="recipe-row" key={index}><label className="form-field"><span>ID товара</span><input type="number" min="1" value={row.id} onChange={e=>set('related',draft.related.map((v,i)=>i===index?{...v,id:e.target.value}:v))}/></label><label className="form-field"><span>Тип связи</span><select value={row.type} onChange={e=>set('related',draft.related.map((v,i)=>i===index?{...v,type:e.target.value}:v))}><option value="cross_sell">С этим товаром берут</option><option value="analog">Аналог</option></select></label><button type="button" className="button danger small" onClick={()=>set('related',draft.related.filter((_,i)=>i!==index))}>Удалить</button></div>)}</div>
        </>}
        {tab === 'Характеристики' && <label className="form-field"><span>Атрибуты товара · JSON</span><textarea rows={12} value={draft.attributes_text} onChange={e=>set('attributes_text',e.target.value)}/><small>Ключи должны совпадать с настройками характеристик выбранной категории. Укажите валидный JSON.</small></label>}
        {tab === 'SEO' && <div className="form-grid"><label className="form-field"><span>SEO title</span><input maxLength={255} value={draft.seo_title} onChange={e=>set('seo_title',e.target.value)}/></label><label className="form-field"><span>SEO description</span><textarea rows={4} maxLength={500} value={draft.seo_description} onChange={e=>set('seo_description',e.target.value)}/></label></div>}
        {tab === 'Маркировка' && <div className="form-grid"><label className="check-row"><input type="checkbox" checked={draft.is_marked} onChange={e=>set('is_marked',e.target.checked)}/> Подлежит маркировке</label><label className="form-field"><span>GTIN</span><input maxLength={14} value={draft.gtin} onChange={e=>set('gtin',e.target.value)}/></label><label className="form-field"><span>Вес, г</span><input type="number" min="0" value={draft.weight_g} onChange={e=>set('weight_g',e.target.value)}/></label><label className="form-field"><span>Размеры упаковки, мм</span><div className="form-grid three"><input aria-label="Длина" placeholder="Д" type="number" min="0" value={draft.length_mm} onChange={e=>set('length_mm',e.target.value)}/><input aria-label="Ширина" placeholder="Ш" type="number" min="0" value={draft.width_mm} onChange={e=>set('width_mm',e.target.value)}/><input aria-label="Высота" placeholder="В" type="number" min="0" value={draft.height_mm} onChange={e=>set('height_mm',e.target.value)}/></div></label></div>}
        {message && <div className="notice">{message}</div>}
        <div className="page-toolbar" style={{ marginBottom: 0 }}><button type="button" className="button secondary" onClick={props.onClose}>Закрыть</button><button className="button primary" disabled={busy || (currentId !== null && detail.isLoading)}>{busy ? 'Сохраняем…' : 'Сохранить карточку'}</button></div>
      </form>
    </div>
  </div></div>;
}