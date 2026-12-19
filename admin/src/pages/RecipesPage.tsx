import { useState } from 'react';
import { useQuery,useQueryClient } from '@tanstack/react-query';
import { errorMessage,request } from '@/api';

interface Product { id:number;sku:string;name:string;base_unit:string }
interface Ingredient { product_id:number;sku:string;name:string;quantity:string;unit:string }
interface Recipe { id:number;name:string;slug:string;description:string;suggested_markup_percent:string;is_active:boolean;items:Ingredient[] }
export default function RecipesPage(){
 const client=useQueryClient();const recipes=useQuery({queryKey:['admin-recipes'],queryFn:()=>request<Recipe[]>('/admin/recipes')});const products=useQuery({queryKey:['recipe-products'],queryFn:()=>request<Product[]>('/admin/products?limit=1000')});
 const [selected,setSelected]=useState<number|null>(null);const [name,setName]=useState('');const [slug,setSlug]=useState('');const [description,setDescription]=useState('');const [markup,setMarkup]=useState('250');const [active,setActive]=useState(true);const [items,setItems]=useState<Array<{product_id:string;quantity:string;unit:string}>>([]);const [message,setMessage]=useState('');const [busy,setBusy]=useState(false);
 function open(recipe:Recipe){setSelected(recipe.id);setName(recipe.name);setSlug(recipe.slug);setDescription(recipe.description);setMarkup(recipe.suggested_markup_percent);setActive(recipe.is_active);setItems(recipe.items.map(item=>({product_id:String(item.product_id),quantity:item.quantity,unit:item.unit})));}
 async function save(){setBusy(true);setMessage('');try{
  const payload={name,slug,description,suggested_markup_percent:Number(markup),is_active:active,items:items.filter(item=>item.product_id).map(item=>({product_id:Number(item.product_id),quantity:item.quantity,unit:item.unit}))};
  if(selected===null){const created=await request<{id:number}>('/admin/recipes',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});await request('/admin/recipes/'+created.id,{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});setSelected(created.id);}
  else await request('/admin/recipes/'+selected,{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});
  setMessage('Шаблон напитка сохранён.');void client.invalidateQueries({queryKey:['admin-recipes']});
 }catch(error){setMessage(errorMessage(error));}finally{setBusy(false);}}
 return <div className="detail-layout">
  <section className="card"><div className="card-head"><div><h2>Шаблоны напитков</h2><p>Эти рецепты доступны покупателям в калькуляторе.</p></div><button className="button primary small" onClick={()=>{setSelected(null);setName('');setSlug('');setDescription('');setMarkup('250');setActive(true);setItems([]);}}>+ Новый</button></div>
   {(recipes.data??[]).map(recipe=><button key={recipe.id} className="alert-item" style={{width:'100%',textAlign:'left',background:selected===recipe.id?'#f8f3ed':'white'}} onClick={()=>open(recipe)}><div className="alert-mark">◉</div><div><strong>{recipe.name}</strong><small>/{recipe.slug} · ингредиентов: {recipe.items.length} · {recipe.is_active?'активен':'скрыт'}</small></div></button>)}
  </section>
  <section className="card"><div className="card-head"><div><h2>{selected===null?'Новый рецепт':'Редактировать рецепт'}</h2><p>Расход задаётся на одну порцию напитка.</p></div></div>
   <div className="stack-form">
    <label className="form-field"><span>Название</span><input value={name} onChange={e=>setName(e.target.value)}/></label>
    <label className="form-field"><span>Slug</span><input value={slug} onChange={e=>setSlug(e.target.value)}/></label>
    <label className="form-field"><span>Описание</span><textarea rows={2} value={description} onChange={e=>setDescription(e.target.value)}/></label>
    <div className="form-grid"><label className="form-field"><span>Наценка, %</span><input type="number" min="0" max="10000" value={markup} onChange={e=>setMarkup(e.target.value)}/></label><label className="check-row"><input type="checkbox" checked={active} onChange={e=>setActive(e.target.checked)}/> Доступен в калькуляторе</label></div>
    <div className="card"><div className="card-head"><h3>Ингредиенты</h3><button className="button secondary small" onClick={()=>setItems(old=>[...old,{product_id:'',quantity:'10',unit:'г'}])}>+ Добавить</button></div>
     {items.map((item,index)=><div className="recipe-row" key={index}><label className="form-field"><span>Товар</span><select value={item.product_id} onChange={e=>{const product=products.data?.find(p=>p.id===Number(e.target.value));setItems(old=>old.map((v,i)=>i===index?{...v,product_id:e.target.value,unit:product?.base_unit||v.unit}:v));}}><option value="">Выберите товар</option>{(products.data??[]).map(p=><option key={p.id} value={p.id}>{p.sku} · {p.name}</option>)}</select></label><label className="form-field"><span>Расход</span><input type="number" min="0.001" step="0.001" value={item.quantity} onChange={e=>setItems(old=>old.map((v,i)=>i===index?{...v,quantity:e.target.value}:v))}/></label><label className="form-field"><span>Ед.</span><select value={item.unit} onChange={e=>setItems(old=>old.map((v,i)=>i===index?{...v,unit:e.target.value}:v))}>{['г','кг','мл','л','шт'].map(unit=><option key={unit}>{unit}</option>)}</select></label><button className="button danger small" onClick={()=>setItems(old=>old.filter((_,i)=>i!==index))}>×</button></div>)}
    </div>
    {message&&<div className="notice">{message}</div>}
    <button className="button primary" disabled={busy||!name.trim()||!slug.trim()} onClick={()=>void save()}>{busy?'Сохраняем…':'Сохранить рецепт'}</button>
   </div>
  </section>
 </div>;
}