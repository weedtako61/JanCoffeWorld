import { useEffect,useState } from 'react';
import { useQuery,useQueryClient } from '@tanstack/react-query';
import { errorMessage,request } from '@/api';
import TipTapEditor from '@/components/TipTapEditor';

interface LegalPage { id:number;slug:string;title:string;content_html:string;version:string;is_published:boolean }
export default function PagesPage(){
 const client=useQueryClient();const query=useQuery({queryKey:['legal-pages-admin'],queryFn:()=>request<LegalPage[]>('/admin/pages')});
 const [selected,setSelected]=useState<number|null>(null);const [createMode,setCreateMode]=useState(false);const [title,setTitle]=useState('');const [slug,setSlug]=useState('');const [html,setHtml]=useState('');const [version,setVersion]=useState('1');const [published,setPublished]=useState(false);const [message,setMessage]=useState('');const [busy,setBusy]=useState(false);
 useEffect(()=>{const page=query.data?.find(item=>item.id===selected);if(page){setTitle(page.title);setSlug(page.slug);setHtml(page.content_html);setVersion(page.version);setPublished(page.is_published);}},[query.data,selected]);
 async function save(){if(selected===null&&!createMode)return;setBusy(true);setMessage('');try{
  const payload=JSON.stringify({title,slug,content_html:html,version,is_published:published});
  if(createMode){const result=await request<{id:number}>('/admin/pages',{method:'POST',headers:{'Content-Type':'application/json'},body:payload});setSelected(result.id);setCreateMode(false);setMessage('Страница создана. HTML очищен на сервере.');}
  else if(selected!==null){await request('/admin/pages/'+selected,{method:'PUT',headers:{'Content-Type':'application/json'},body:payload});setMessage('Страница обновлена. HTML очищен на сервере.');}
  void client.invalidateQueries({queryKey:['legal-pages-admin']});
 }catch(error){setMessage(errorMessage(error));}finally{setBusy(false);}}
 return <div className="detail-layout">
  <section className="card"><div className="card-head"><div><h2>Страницы</h2><p>Публикуемые юридические тексты и документы магазина.</p></div><button className="button primary small" onClick={()=>{setSelected(null);setCreateMode(true);setTitle('');setSlug('');setHtml('');setVersion('1');setPublished(false);setMessage('');}}>+ Новая страница</button></div>
   {query.isError&&<div className="notice error">{errorMessage(query.error)}</div>}
   <div className="alert-list">{(query.data??[]).map(page=><button key={page.id} className="alert-item" style={{textAlign:'left',background:selected===page.id?'#f8f3ed':'white',cursor:'pointer'}} onClick={()=>{setCreateMode(false);setSelected(page.id);}}><div className="alert-mark">§</div><div><strong>{page.title}</strong><small>/{page.slug} · версия {page.version} · {page.is_published?'опубликована':'скрыта'}</small></div></button>)}</div>
  </section>
  <section className="card"><div className="card-head"><div><h2>{createMode?'Новая страница':selected===null?'Выберите страницу':'Редактирование документа'}</h2><p>Текст на русском языке. Перед публикацией проверьте у юриста.</p></div></div>
   {selected===null&&!createMode?<div className="empty-state">Выберите документ слева или создайте новую страницу.</div>:<>
    <div className="form-grid"><label className="form-field"><span>Заголовок</span><input value={title} onChange={e=>setTitle(e.target.value)}/></label><label className="form-field"><span>Slug</span><input value={slug} onChange={e=>setSlug(e.target.value)}/></label><label className="form-field"><span>Версия</span><input value={version} onChange={e=>setVersion(e.target.value)}/></label><label className="check-row"><input type="checkbox" checked={published} onChange={e=>setPublished(e.target.checked)}/> Опубликовать</label></div>
    <label className="form-field" style={{marginTop:14}}><span>Содержание</span><TipTapEditor value={html} onChange={setHtml}/></label>
    <div className="notice warning" style={{marginTop:12}}>Юридические шаблоны — не индивидуальная юридическая консультация. Утвердите редакцию и версии документов у юриста.</div>
    {message&&<div className="notice" style={{marginTop:10}}>{message}</div>}
    <div className="page-toolbar" style={{marginTop:14}}>{!createMode&&<button className="button secondary" onClick={()=>window.open('/dokumenty/'+slug,'_blank','noopener,noreferrer')}>Открыть на витрине</button>}<button className="button primary" disabled={busy} onClick={()=>void save()}>{busy?'Сохраняем…':createMode?'Создать страницу':'Сохранить документ'}</button></div>
   </>}
  </section>
 </div>;
}