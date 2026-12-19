import { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { dateTime, errorMessage, request } from '@/api';

interface Product { id: number; sku: string; name: string; stock_quantity: string; reserved_quantity: string; low_stock_threshold: string }
interface Movement { id: number; sku: string; name: string; change_amount: string; balance_after: string; reason: string; comment: string; created_at: string; order_id: number | null }
interface DraftLine { product_id: string; quantity: string }

const reasonNames: Record<string,string> = {
  receipt: 'Приход', order: 'Списание по заказу', order_cancel: 'Возврат при отмене',
  manual_correction: 'Корректировка', inventory: 'Инвентаризация'
};

export default function WarehousePage() {
  const client = useQueryClient();
  const [search,setSearch] = useState('');
  const [docNumber,setDocNumber] = useState('');
  const [inventoryDocNumber,setInventoryDocNumber] = useState('');
  const [rows,setRows] = useState<DraftLine[]>([{product_id:'',quantity:'1'}]);
  const [inventoryRows,setInventoryRows] = useState<DraftLine[]>([{product_id:'',quantity:'0'}]);
  const [message,setMessage] = useState('');
  const [reason,setReason] = useState('');
  const products = useQuery({ queryKey:['warehouse-products'],queryFn:()=>request<Product[]>('/admin/products?limit=1000') });
  const movements = useQuery({ queryKey:['warehouse-movements',search,reason],queryFn:()=>request<Movement[]>('/admin/warehouse/movements?'+new URLSearchParams({search,reason,limit:'300'})) });

  const submit = useMutation({
    mutationFn: async (kind:'receipt'|'inventory') => {
      const source = kind === 'receipt' ? rows : inventoryRows;
      const items = source.map(row => kind === 'receipt'
        ? { product_id:Number(row.product_id), quantity:row.quantity }
        : { product_id:Number(row.product_id), actual_quantity:row.quantity });
      return await request('/admin/warehouse/' + kind,{
        method:'POST',headers:{'Content-Type':'application/json'},
        body:JSON.stringify({document_number:kind==='receipt'?docNumber:inventoryDocNumber,items})
      });
    },
    onSuccess: (_result,kind) => {
      setMessage(kind === 'receipt' ? 'Документ прихода проведён.' : 'Инвентаризация проведена, расхождения записаны.');
      void client.invalidateQueries({queryKey:['warehouse-products']});
      void client.invalidateQueries({queryKey:['warehouse-movements']});
    },
    onError: error => setMessage(errorMessage(error))
  });

  const addRow=(kind:'receipt'|'inventory')=>{
    const update=kind==='receipt'?setRows:setInventoryRows;
    update(old=>[...old,{product_id:'',quantity:kind==='receipt'?'1':'0'}]);
  };
  const patch=(kind:'receipt'|'inventory',index:number,value:Partial<DraftLine>)=>{
    const update=kind==='receipt'?setRows:setInventoryRows;
    update(old=>old.map((row,i)=>i===index?{...row,...value}:row));
  };

  return <div>
    <div className="page-toolbar"><div className="toolbar-left"><input className="search-input" placeholder="Найти товар в журнале…" value={search} onChange={e=>setSearch(e.target.value)}/><select className="input" style={{width:190}} value={reason} onChange={e=>setReason(e.target.value)}><option value="">Все движения</option>{Object.entries(reasonNames).map(([key,label])=><option key={key} value={key}>{label}</option>)}</select></div><div className="toolbar-right"><span className="pill">Остатки учитывают резерв заказов</span></div></div>
    <div className="dashboard-grid">
      <section className="card"><div className="card-head"><div><h2>Приход товара</h2><p>Один документ может содержать несколько строк.</p></div></div>
        <label className="form-field"><span>Номер документа поставщика</span><input value={docNumber} onChange={e=>setDocNumber(e.target.value)} placeholder="ПН-2026-001"/></label>
        {rows.map((row,index)=><div className="recipe-row" key={index}><label className="form-field"><span>Товар</span><select value={row.product_id} onChange={e=>patch('receipt',index,{product_id:e.target.value})}><option value="">Выберите товар</option>{(products.data??[]).map(p=><option key={p.id} value={p.id}>{p.sku} · {p.name}</option>)}</select></label><label className="form-field"><span>Количество</span><input type="number" min="0.001" step="0.001" value={row.quantity} onChange={e=>patch('receipt',index,{quantity:e.target.value})}/></label><button className="button danger small" type="button" onClick={()=>setRows(old=>old.filter((_,i)=>i!==index))}>×</button></div>)}
        <div className="page-toolbar"><button className="button secondary small" onClick={()=>addRow('receipt')}>+ Строка</button><button className="button primary" disabled={submit.isPending || !rows.length || rows.some(row=>!row.product_id || Number(row.quantity)<=0)} onClick={()=>submit.mutate('receipt')}>Провести приход</button></div>
      </section>
      <section className="card"><div className="card-head"><div><h2>Инвентаризация</h2><p>Введите фактический остаток. Расхождение рассчитает система.</p></div></div>
        <label className="form-field"><span>Номер акта / ведомости</span><input value={inventoryDocNumber} onChange={e=>setInventoryDocNumber(e.target.value)} placeholder="ИНВ-2026-001"/></label>
        {inventoryRows.map((row,index)=><div className="recipe-row" key={index}><label className="form-field"><span>Товар</span><select value={row.product_id} onChange={e=>patch('inventory',index,{product_id:e.target.value})}><option value="">Выберите товар</option>{(products.data??[]).map(p=><option key={p.id} value={p.id}>{p.sku} · {p.name} (учёт: {p.stock_quantity})</option>)}</select></label><label className="form-field"><span>Фактический остаток</span><input type="number" min="0" step="0.001" value={row.quantity} onChange={e=>patch('inventory',index,{quantity:e.target.value})}/></label><button className="button danger small" type="button" onClick={()=>setInventoryRows(old=>old.filter((_,i)=>i!==index))}>×</button></div>)}
        <div className="page-toolbar"><button className="button secondary small" onClick={()=>addRow('inventory')}>+ Строка</button><button className="button primary" disabled={submit.isPending || !inventoryRows.length || inventoryRows.some(row=>!row.product_id || Number(row.quantity)<0)} onClick={()=>submit.mutate('inventory')}>Провести инвентаризацию</button></div>
      </section>
    </div>
    {message && <div className="notice" style={{marginTop:14}}>{message}</div>}
    <section className="card" style={{marginTop:16}}>
      <div className="card-head"><div><h2>Журнал движения товаров</h2><p>{movements.data?.length??0} последних операций · время Москва</p></div></div>
      {movements.isError && <div className="notice error">{errorMessage(movements.error)}</div>}
      <div className="table-wrap"><table><thead><tr><th>Дата</th><th>Товар</th><th>Операция</th><th>Изменение</th><th>Остаток после</th><th>Комментарий</th></tr></thead><tbody>
        {(movements.data??[]).map(item=><tr key={item.id}><td>{dateTime(item.created_at)}</td><td><strong>{item.name}</strong><span className="table-sub">{item.sku}</span></td><td>{reasonNames[item.reason]||item.reason}</td><td className={Number(item.change_amount)<0?'negative':'positive'}>{Number(item.change_amount)>0?'+':''}{item.change_amount}</td><td>{item.balance_after}</td><td>{item.comment||'—'}</td></tr>)}
      </tbody></table></div>
      {!movements.data?.length && !movements.isLoading && <div className="empty-state">Движений по выбранным условиям пока нет.</div>}
    </section>
  </div>;
}