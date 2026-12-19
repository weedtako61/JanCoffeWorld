import { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { dateTime, downloadFile, errorMessage, money, request } from '@/api';

interface OrderRow {
  id:number; order_number:string; contact_name:string; phone:string; email:string;
  customer_type:string; company_inn:string|null; delivery_method:string;
  delivery_cost_status:string; status:string; payment_status:string; total_kop:number;
  created_at:string; paid_at:string|null;
}
interface OrderDetail {
  order: Record<string, any>;
  items: Array<{product_id:number;sku:string;name:string;quantity:string;price_kop:number;vat_rate:string}>;
  history: Array<{from_status:string|null;to_status:string;comment:string;created_at:string}>;
  invoices: Array<{id:number;number:string;issued_at:string;due_date:string|null}>;
}
const statusNames:Record<string,string> = {
  new:'Новый', waiting_delivery_calculation:'Ожидает расчёта доставки', invoice_issued:'Счёт выставлен',
  awaiting_payment:'Ожидает оплаты', paid:'Оплачен', ready_for_pickup:'Готов к выдаче',
  handed_to_carrier:'Передан в ТК', completed:'Выполнен', cancelled:'Отменён'
};
const deliveryNames:Record<string,string>={pickup:'Самовывоз',cdek:'СДЭК',dellin:'Деловые Линии',pek:'ПЭК',manual:'Вручную'};
const statuses=Object.entries(statusNames);

export default function OrdersPage() {
  const client=useQueryClient();
  const [status,setStatus]=useState('');
  const [customerType,setCustomerType]=useState('');
  const [delivery,setDelivery]=useState('');
  const [search,setSearch]=useState('');
  const [from,setFrom]=useState('');
  const [to,setTo]=useState('');
  const [selected,setSelected]=useState<number|null>(null);
  const [deliveryCost,setDeliveryCost]=useState('');
  const [tracking,setTracking]=useState('');
  const [nextStatus,setNextStatus]=useState('');
  const [comment,setComment]=useState('');
  const [managerComment,setManagerComment]=useState<string|null>(null);
  const [emailSubject,setEmailSubject]=useState('');
  const [emailMessage,setEmailMessage]=useState('');
  const [message,setMessage]=useState('');
  const [busy,setBusy]=useState(false);
  const params=new URLSearchParams();
  if(status)params.set('status',status);
  if(customerType)params.set('customer_type',customerType);
  if(delivery)params.set('delivery_method',delivery);
  if(search)params.set('search',search);
  if(from)params.set('from_date',from);
  if(to)params.set('to_date',to);
  const orders=useQuery({queryKey:['admin-orders',status,customerType,delivery,search,from,to],queryFn:()=>request<OrderRow[]>('/admin/orders?'+params.toString())});
  const detail=useQuery({
    queryKey:['admin-order-detail',selected],
    queryFn:()=>request<OrderDetail>('/admin/orders/'+selected),
    enabled:selected!==null
  });
  const order=detail.data?.order;
  const currentStatus=String(order?.status||'');
  const allowedNext:Record<string,string[]> = {
    new:['waiting_delivery_calculation','invoice_issued','awaiting_payment','cancelled'],
    waiting_delivery_calculation:['invoice_issued','awaiting_payment','cancelled'],
    invoice_issued:['paid','cancelled'],
    awaiting_payment:['paid','cancelled'],
    paid:['ready_for_pickup','handed_to_carrier','cancelled'],
    ready_for_pickup:['completed','cancelled'],
    handed_to_carrier:['completed'],
  };
  const permitted=allowedNext[currentStatus]||[];

  async function perform(label:string, action:()=>Promise<unknown>) {
    setBusy(true);setMessage('');
    try {
      await action();
      setMessage(label);
      await client.invalidateQueries({queryKey:['admin-orders']});
      await client.invalidateQueries({queryKey:['admin-order-detail',selected]});
    } catch(error){setMessage(errorMessage(error));}
    finally{setBusy(false);}
  }
  async function changeStatus() {
    if(selected===null||!nextStatus)return;
    await perform('Статус заказа обновлён.',()=>request('/admin/orders/'+selected+'/status',{
      method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({status:nextStatus,comment,tracking_number:tracking||null})
    }));
    setNextStatus('');setComment('');
  }
  async function saveComment() {
    if(selected===null)return;
    await perform('Внутренний комментарий сохранён.',()=>request('/admin/orders/'+selected+'/comment',{
      method:'PATCH',headers:{'Content-Type':'application/json'},body:JSON.stringify({manager_comment:managerComment ?? String(order?.manager_comment || '')})
    }));
  }
  async function setShipping() {
    if(selected===null)return;
    const kop=Math.round(Number(deliveryCost)*100);
    if(!Number.isFinite(kop)||kop<0){setMessage('Укажите корректную стоимость доставки в рублях.');return;}
    await perform('Стоимость доставки сохранена.',()=>request('/admin/orders/'+selected+'/delivery-cost',{
      method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({cost_kop:kop})
    }));
  }
  async function issueInvoice() {
    if(selected===null)return;
    await perform('Счёт сформирован.',()=>request('/admin/orders/'+selected+'/invoice',{method:'POST'}));
  }
  async function markPaid() {
    if(selected===null)return;
    if(!window.confirm('Подтвердить получение оплаты по заказу?'))return;
    await perform('Заказ отмечен оплаченным.',()=>request('/admin/orders/'+selected+'/mark-paid',{method:'POST'}));
  }
  async function sendEmail() {
    if(selected===null)return;
    await perform('Письмо добавлено в очередь отправки.',()=>request('/admin/orders/'+selected+'/email',{
      method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({subject:emailSubject,message:emailMessage})
    }));
  }
  function open(row:OrderRow){setSelected(row.id);setMessage('');setManagerComment(null);setDeliveryCost('');setTracking('');setNextStatus('');}

  return <div>
    <div className="page-toolbar"><div className="toolbar-left"><input className="search-input" placeholder="Номер, телефон, email, ИНН…" value={search} onChange={e=>setSearch(e.target.value)}/><select className="input" style={{width:165}} value={status} onChange={e=>setStatus(e.target.value)}><option value="">Все статусы</option>{statuses.map(([key,label])=><option key={key} value={key}>{label}</option>)}</select><select className="input" style={{width:135}} value={customerType} onChange={e=>setCustomerType(e.target.value)}><option value="">Все плательщики</option><option value="person">Физлицо</option><option value="company">Юрлицо / ИП</option></select><select className="input" style={{width:150}} value={delivery} onChange={e=>setDelivery(e.target.value)}><option value="">Все доставки</option>{Object.entries(deliveryNames).map(([key,label])=><option key={key} value={key}>{label}</option>)}</select></div><div className="toolbar-right"><input className="input" aria-label="Дата от" type="date" value={from} onChange={e=>setFrom(e.target.value)}/><input className="input" aria-label="Дата до" type="date" value={to} onChange={e=>setTo(e.target.value)}/><button className="button secondary" onClick={()=>void downloadFile('/admin/orders/export','orders.csv')}>Экспорт CSV</button></div></div>
    {orders.isError&&<div className="notice error">{errorMessage(orders.error)}</div>}
    <section className="card"><div className="card-head"><div><h2>Заказы покупателей</h2><p>{orders.data?.length??0} записей · сортировка по дате создания</p></div></div>
      <div className="table-wrap"><table><thead><tr><th>Номер / дата</th><th>Покупатель</th><th>Плательщик</th><th>Доставка</th><th>Статус</th><th>Оплата</th><th>Сумма</th><th></th></tr></thead><tbody>
        {(orders.data??[]).map(row=><tr key={row.id}><td><strong>{row.order_number}</strong><span className="table-sub">{dateTime(row.created_at)}</span></td><td><strong>{row.contact_name}</strong><span className="table-sub">{row.phone} · {row.email}</span></td><td>{row.customer_type==='company'?'Юрлицо / ИП':'Физлицо'}{row.company_inn&&<span className="table-sub">ИНН {row.company_inn}</span>}</td><td>{deliveryNames[row.delivery_method]||row.delivery_method}</td><td><span className={row.status==='cancelled'?'pill red':row.status==='paid'||row.status==='completed'?'pill green':'pill amber'}>{statusNames[row.status]||row.status}</span></td><td>{row.payment_status==='paid'?<span className="pill green">Оплачен</span>:<span className="pill amber">Ожидает</span>}</td><td><strong>{money(row.total_kop)}</strong></td><td><button className="button secondary small" onClick={()=>open(row)}>Карточка</button></td></tr>)}
      </tbody></table></div>
      {!orders.data?.length&&!orders.isLoading&&<div className="empty-state">Заказы по заданным фильтрам не найдены.</div>}
    </section>
    {selected!==null&&<div className="modal-backdrop"><div className="modal"><div className="modal-head"><div><div className="eyebrow">ЗАКАЗ / {order?.order_number||'ЗАГРУЗКА'}</div><h2>Карточка заказа</h2></div><button className="modal-close" onClick={()=>setSelected(null)}>×</button></div><div className="modal-body">
      {detail.isLoading&&<div className="notice">Загружаем заказ…</div>}
      {detail.isError&&<div className="notice error">{errorMessage(detail.error)}</div>}
      {order&&<>
        <div className="detail-layout">
          <section className="card"><div className="card-head"><h3>Покупатель и доставка</h3><span className="pill">{statusNames[currentStatus]||currentStatus}</span></div>
            <p><strong>{order.contact_name}</strong><br/>{order.phone}<br/>{order.email}</p>
            <p>{order.customer_type==='company'?String(order.company_name||'Юрлицо / ИП')+' · ИНН '+String(order.company_inn||'—'):'Физическое лицо'}</p>
            <p>{deliveryNames[String(order.delivery_method)]||String(order.delivery_method)} · {String(order.delivery_city||'Самовывоз')}<br/>{String(order.delivery_address||'')}</p>
            <p className="muted">Комментарий покупателя: {String(order.customer_comment||'—')}</p>
            <div className="form-grid"><label className="form-field"><span>Доставка, ₽</span><input type="number" min="0" step="0.01" value={deliveryCost} placeholder={order.delivery_cost_kop===null?'Не рассчитана':String(Number(order.delivery_cost_kop)/100)} onChange={e=>setDeliveryCost(e.target.value)}/></label><div className="form-field"><span>Состояние доставки</span><input disabled value={String(order.delivery_cost_status)}/></div></div>
            <button className="button secondary small" style={{marginTop:10}} disabled={busy||deliveryCost===''} onClick={()=>void setShipping()}>Сохранить доставку</button>
            <label className="form-field" style={{marginTop:14}}><span>Трек-номер</span><input value={tracking} onChange={e=>setTracking(e.target.value)}/></label>
          </section>
          <section className="card"><div className="card-head"><h3>Сумма заказа</h3></div><div className="kpi-value">{money(Number(order.total_kop))}</div><div className="kpi-foot">Товары: {money(Number(order.subtotal_kop))}</div><div className="kpi-foot">НДС: {money(Number(order.vat_total_kop))}</div><div className="kpi-foot">Доставка: {order.delivery_cost_kop===null?'Ожидает расчёта':money(Number(order.delivery_cost_kop))}</div>
            <div className="inline-actions" style={{marginTop:16,flexWrap:'wrap'}}><button className="button secondary small" disabled={busy||order.customer_type!=='company'} onClick={()=>void issueInvoice()}>Сформировать / перевыставить счёт</button><button className="button secondary small" onClick={()=>void downloadFile('/admin/orders/'+selected+'/invoice',String(order.order_number)+'.pdf')}>Скачать PDF</button><button className="button secondary small" disabled={busy||order.payment_status==='paid'} onClick={()=>void markPaid()}>Отметить оплаченным</button><button className="button secondary small" onClick={()=>window.print()}>Лист сборки / печать</button></div>
            <div style={{marginTop:18}}><label className="form-field"><span>Следующий статус</span><select value={nextStatus} onChange={e=>setNextStatus(e.target.value)}><option value="">Выберите допустимый переход</option>{permitted.map(value=><option key={value} value={value}>{statusNames[value]}</option>)}</select></label><label className="form-field" style={{marginTop:10}}><span>Комментарий к смене статуса</span><textarea rows={2} value={comment} onChange={e=>setComment(e.target.value)}/></label><button className="button primary" style={{marginTop:10}} disabled={busy||!nextStatus} onClick={()=>void changeStatus()}>Изменить статус</button></div>
          </section>
        </div>
        <section className="card" style={{marginTop:14}}><div className="card-head"><h3>Состав заказа</h3></div><div className="table-wrap"><table><thead><tr><th>Артикул</th><th>Товар</th><th>Количество</th><th>Цена</th><th>НДС</th></tr></thead><tbody>{detail.data?.items.map((item,index)=><tr key={index}><td>{item.sku}</td><td>{item.name}</td><td>{item.quantity}</td><td>{money(item.price_kop)}</td><td>{item.vat_rate}%</td></tr>)}</tbody></table></div></section>
        <div className="detail-layout" style={{marginTop:14}}>
          <section className="card"><div className="card-head"><h3>История статусов</h3></div><div className="timeline">{detail.data?.history.map((item,index)=><div className="timeline-item" key={index}><strong>{item.from_status?statusNames[item.from_status]||item.from_status+' → ':''}{statusNames[item.to_status]||item.to_status}</strong><small>{dateTime(item.created_at)} · {item.comment||'Без комментария'}</small></div>)}</div>{!detail.data?.history.length&&<p className="muted">История пока пуста.</p>}</section>
          <section className="card"><div className="card-head"><h3>Внутренний комментарий</h3></div><textarea className="input" rows={5} value={managerComment ?? String(order.manager_comment||'')} onChange={e=>setManagerComment(e.target.value)}/><button className="button secondary small" style={{marginTop:9}} disabled={busy} onClick={()=>void saveComment()}>Сохранить комментарий</button><div style={{marginTop:18}}><h3>Письмо покупателю</h3><label className="form-field"><span>Тема</span><input value={emailSubject} onChange={e=>setEmailSubject(e.target.value)} placeholder={'Заказ '+String(order.order_number)}/></label><label className="form-field" style={{marginTop:8}}><span>Текст письма</span><textarea rows={3} value={emailMessage} onChange={e=>setEmailMessage(e.target.value)} placeholder="Здравствуйте! По вашему заказу есть обновление."/></label><button className="button secondary small" style={{marginTop:8}} disabled={busy} onClick={()=>void sendEmail()}>Отправить письмо</button></div></section>
        </div>
        {message&&<div className="notice" style={{marginTop:12}}>{message}</div>}
      </>}
    </div></div></div>}
  </div>;
}