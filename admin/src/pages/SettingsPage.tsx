import { useEffect,useState,type FormEvent } from 'react';
import { useQuery,useQueryClient } from '@tanstack/react-query';
import { errorMessage,request } from '@/api';

interface SettingsData extends Record<string,unknown> { integrations?: Record<string,boolean> }
const fields:Array<{key:string;label:string;type?:string}>=[
 {key:'seller_name',label:'Наименование продавца'},
 {key:'seller_inn',label:'ИНН'},
 {key:'seller_ogrn',label:'ОГРН / ОГРНИП'},
 {key:'seller_address',label:'Юридический адрес'},
 {key:'seller_bank_name',label:'Банк'},
 {key:'seller_bik',label:'БИК'},
 {key:'seller_account',label:'Расчётный счёт'},
 {key:'seller_corr_account',label:'Корреспондентский счёт'},
 {key:'seller_tax_system_code',label:'Код системы налогообложения',type:'number'},
 {key:'free_delivery_threshold_kop',label:'Порог бесплатной доставки, коп.',type:'number'},
 {key:'company_min_order_kop',label:'Минимальный заказ юрлица, коп.',type:'number'},
 {key:'invoice_valid_business_days',label:'Срок счёта, рабочих дней',type:'number'},
 {key:'online_reservation_minutes',label:'Резерв онлайн-заказа, минут',type:'number'},
 {key:'default_seo_title',label:'SEO title по умолчанию'},
 {key:'default_seo_description',label:'SEO description по умолчанию'}
];
const integrationNames:Record<string,string>={yookassa:'ЮKassa',cdek:'СДЭК',dellin:'Деловые Линии',dadata:'DaData',smtp:'SMTP email',telegram:'Telegram'};

export default function SettingsPage(){
 const client=useQueryClient();
 const query=useQuery({queryKey:['admin-settings'],queryFn:()=>request<SettingsData>('/admin/settings')});
 const [values,setValues]=useState<Record<string,unknown>>({});
 const [vatMode,setVatMode]=useState('');
 const [vatRates,setVatRates]=useState('{"none":0,"0":0,"5":5,"7":7,"10":10,"22":22}');
 const [delivery,setDelivery]=useState('');
 const [payment,setPayment]=useState('');
 const [message,setMessage]=useState('');
 const [busy,setBusy]=useState(false);
 useEffect(()=>{
  if(!query.data)return;
  const data=query.data;
  setValues(Object.fromEntries(fields.map(item=>[item.key,data[item.key]??''])));
  setVatMode(String(data.vat_mode??'not_configured'));
  setVatRates(JSON.stringify(data.vat_rates??{"none":0,"0":0,"5":5,"7":7,"10":10,"22":22},null,2));
  setDelivery(Array.isArray(data.delivery_methods)?data.delivery_methods.join(', '):'pickup, cdek, dellin, pek');
  setPayment(Array.isArray(data.payment_methods)?data.payment_methods.join(', '):'online, invoice');
 },[query.data]);
 async function save(event:FormEvent<HTMLFormElement>){
  event.preventDefault();setBusy(true);setMessage('');
  try{
   const payload:Record<string,unknown>={...values,vat_mode:vatMode,vat_rates:JSON.parse(vatRates),
    delivery_methods:delivery.split(',').map(v=>v.trim()).filter(Boolean),
    payment_methods:payment.split(',').map(v=>v.trim()).filter(Boolean)};
   for(const key of ['seller_tax_system_code','free_delivery_threshold_kop','company_min_order_kop','invoice_valid_business_days','online_reservation_minutes']){
    const value=String(payload[key] ?? '').trim();
    payload[key]=value === '' ? null : Number(value);
   }
   await request('/admin/settings',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});
   setMessage('Настройки сохранены.');await client.invalidateQueries({queryKey:['admin-settings']});
  }catch(error){setMessage(errorMessage(error));}finally{setBusy(false);}
 }
 return <div>
  <div className="notice warning" style={{marginBottom:15}}>Секретные ключи интеграций задаются только через переменные окружения сервера и не доступны для просмотра в админке. Здесь отображается только наличие конфигурации.</div>
  {query.isLoading&&<div className="notice">Загружаем настройки…</div>}
  {query.isError&&<div className="notice error">{errorMessage(query.error)}</div>}
  {query.data&&<>
   <section className="card"><div className="card-head"><div><h2>Подключённые интеграции</h2><p>Состояние считывается из серверной конфигурации окружения.</p></div></div><div className="kpi-grid">{Object.entries(integrationNames).map(([key,label])=><div className="kpi-card" key={key}><div className="kpi-label">{label}</div><div style={{marginTop:10}}><span className={query.data?.integrations?.[key]?'pill green':'pill amber'}>{query.data?.integrations?.[key]?'Настроена':'Не настроена'}</span></div></div>)}</div></section>
   <form onSubmit={save}>
    <section className="card"><div className="card-head"><div><h2>Реквизиты продавца и банка</h2><p>Используются в счетах и юридических документах.</p></div></div><div className="form-grid">{fields.slice(0,8).map(item=><label className="form-field" key={item.key}><span>{item.label}</span><input value={String(values[item.key]??'')} onChange={e=>setValues(old=>({...old,[item.key]:e.target.value}))}/></label>)}</div></section>
    <section className="card"><div className="card-head"><h2>НДС, пороги и сроки</h2></div><div className="form-grid"><label className="form-field"><span>Налоговый режим</span><select value={vatMode} onChange={e=>setVatMode(e.target.value)}><option value="not_configured">Не настроен</option><option value="osn">ОСН</option><option value="usn">УСН</option><option value="patent">Патент</option><option value="other">Другой</option></select></label>{fields.slice(8,13).map(item=><label className="form-field" key={item.key}><span>{item.label}</span><input type="number" min="0" value={String(values[item.key]??'')} onChange={e=>setValues(old=>({...old,[item.key]:e.target.value}))}/></label>)}</div><label className="form-field" style={{marginTop:12}}><span>Ставки НДС · JSON</span><textarea rows={4} value={vatRates} onChange={e=>setVatRates(e.target.value)}/></label><div className="notice warning" style={{marginTop:12}}>Ставки НДС и налоговую систему необходимо сверить с бухгалтером и параметрами кассового чека до боевых продаж.</div></section>
    <section className="card"><div className="card-head"><h2>Способы доставки и оплаты</h2></div><div className="form-grid"><label className="form-field"><span>Методы доставки · через запятую</span><input value={delivery} onChange={e=>setDelivery(e.target.value)}/></label><label className="form-field"><span>Методы оплаты · через запятую</span><input value={payment} onChange={e=>setPayment(e.target.value)}/></label></div></section>
    <section className="card"><div className="card-head"><h2>SEO по умолчанию</h2></div><div className="form-grid">{fields.slice(12).map(item=><label className="form-field" key={item.key}><span>{item.label}</span><textarea rows={3} value={String(values[item.key]??'')} onChange={e=>setValues(old=>({...old,[item.key]:e.target.value}))}/></label>)}</div></section>
    {message&&<div className="notice">{message}</div>}
    <div className="page-toolbar"><span className="muted">Сохранение настроек записывается в аудит.</span><button className="button primary" disabled={busy}>{busy?'Сохраняем…':'Сохранить настройки'}</button></div>
   </form>
  </>}
 </div>;
}