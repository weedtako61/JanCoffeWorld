import { useState } from 'react';
import { useMutation,useQuery,useQueryClient } from '@tanstack/react-query';
import { errorMessage,request } from '@/api';

interface Staff { id:number;email:string;name:string;phone:string|null;role:'admin'|'manager';is_active:boolean;must_change_password:boolean }
export default function StaffPage(){
 const client=useQueryClient();
 const [email,setEmail]=useState('');const [name,setName]=useState('');const [password,setPassword]=useState('');const [role,setRole]=useState<'admin'|'manager'>('manager');const [message,setMessage]=useState('');
 const query=useQuery({queryKey:['staff'],queryFn:()=>request<Staff[]>('/admin/users')});
 const add=useMutation({
  mutationFn:()=>request('/admin/users',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({email,name,password,role})}),
  onSuccess:()=>{setMessage('Сотрудник создан. Он должен сменить временный пароль при первом входе.');setEmail('');setName('');setPassword('');void client.invalidateQueries({queryKey:['staff']});},
  onError:error=>setMessage(errorMessage(error))
 });
 async function toggle(user:Staff){
  try{await request('/admin/users/'+user.id,{method:'PATCH',headers:{'Content-Type':'application/json'},body:JSON.stringify({is_active:!user.is_active})});void client.invalidateQueries({queryKey:['staff']});}
  catch(error){setMessage(errorMessage(error));}
 }
 return <div className="dashboard-grid">
  <section className="card"><div className="card-head"><div><h2>Сотрудники</h2><p>Доступ к админке через роли admin и manager.</p></div></div>
   {query.isError&&<div className="notice error">{errorMessage(query.error)}</div>}
   <div className="table-wrap"><table><thead><tr><th>Сотрудник</th><th>Роль</th><th>Состояние</th><th></th></tr></thead><tbody>{(query.data??[]).map(user=><tr key={user.id}><td><strong>{user.name}</strong><span className="table-sub">{user.email}</span></td><td>{user.role==='admin'?'Администратор':'Менеджер'}</td><td><span className={user.is_active?'pill green':'pill red'}>{user.is_active?'Активен':'Отключён'}</span>{user.must_change_password&&<span className="table-sub">Требуется смена пароля</span>}</td><td><button className="button secondary small" onClick={()=>void toggle(user)}>{user.is_active?'Отключить':'Включить'}</button></td></tr>)}</tbody></table></div>
  </section>
  <section className="card"><div className="card-head"><div><h2>Добавить сотрудника</h2><p>Временный пароль — не менее 12 символов.</p></div></div>
   <form className="stack-form" onSubmit={e=>{e.preventDefault();add.mutate();}}>
    <label className="form-field"><span>Имя</span><input required value={name} onChange={e=>setName(e.target.value)}/></label>
    <label className="form-field"><span>Email</span><input required type="email" value={email} onChange={e=>setEmail(e.target.value)}/></label>
    <label className="form-field"><span>Временный пароль</span><input required minLength={12} type="password" value={password} onChange={e=>setPassword(e.target.value)}/></label>
    <label className="form-field"><span>Роль</span><select value={role} onChange={e=>setRole(e.target.value as 'admin'|'manager')}><option value="manager">Менеджер · товары, склад и заказы</option><option value="admin">Администратор · полный доступ</option></select></label>
    <button className="button primary" disabled={add.isPending}>Создать сотрудника</button>
    {message&&<div className="notice">{message}</div>}
   </form>
  </section>
 </div>;
}