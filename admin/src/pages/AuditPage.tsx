import { useQuery } from '@tanstack/react-query';
import { dateTime,errorMessage,request } from '@/api';

interface Audit { id:number;created_at:string;email:string;action:string;entity_type:string;entity_id:string;changes:unknown }
export default function AuditPage(){
 const query=useQuery({queryKey:['audit'],queryFn:()=>request<Audit[]>('/admin/audit?limit=500')});
 return <section className="card"><div className="card-head"><div><h2>Действия сотрудников и системных задач</h2><p>Изменения карточек, остатков, заказов и настроек.</p></div><span className="pill">{query.data?.length??0} событий</span></div>
  {query.isError&&<div className="notice error">{errorMessage(query.error)}</div>}
  <div className="table-wrap"><table><thead><tr><th>Время</th><th>Пользователь</th><th>Действие</th><th>Объект</th><th>Изменения</th></tr></thead><tbody>
   {(query.data??[]).map(item=><tr key={item.id}><td>{dateTime(item.created_at)}</td><td>{item.email}</td><td><strong>{item.action}</strong></td><td>{item.entity_type} · {item.entity_id}</td><td><code style={{fontSize:9,whiteSpace:'pre-wrap'}}>{JSON.stringify(item.changes??{},null,2)}</code></td></tr>)}
  </tbody></table></div>
  {!query.data?.length&&!query.isLoading&&<div className="empty-state">Записей аудита пока нет.</div>}
 </section>;
}