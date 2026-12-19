import { useMemo, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import {
  Bar, BarChart, CartesianGrid, Line, LineChart, ResponsiveContainer,
  Tooltip, XAxis, YAxis
} from 'recharts';
import { dateTime, money, request } from '@/api';

interface Analytics {
  current: {
    revenue_kop: number; orders: number; average_check_kop: number; units_sold: string;
    top_products: Array<{ product_id: number; sku: string; name: string; quantity: string; revenue_kop: number }>;
    most_profitable_category: { category_id: number; category: string; profit_kop: number } | null;
    profit_kop: number; missing_purchase_price_lines: number;
  };
  previous: { revenue_kop: number; orders: number; average_check_kop: number };
  changes: { revenue_kop: number | null; orders: number | null; average_check_kop: number | null; units_sold: number | null };
  chart: Array<{ period: string; revenue_kop: number; orders: number }>;
  attention: {
    overdue_orders: Array<{ id: number; order_number: string; status: string }>;
    waiting_delivery: Array<{ id: number; order_number: string; created_at: string }>;
    low_stock: Array<{ id: number; sku: string; name: string; available: string; threshold: string }>;
    missing_purchase_price: Array<{ id: number; sku: string; name: string }>;
  };
}

type Preset = 'today' | '7' | '30' | 'quarter' | 'year' | 'custom';
type Metric = 'revenue' | 'orders';

function iso(value: Date): string {
  return value.toLocaleDateString('en-CA', { timeZone: 'Europe/Moscow' });
}
function initialRange(preset: Preset): { from: string; to: string } {
  const now = new Date();
  const today = iso(now);
  const start = new Date(now);
  if (preset === 'today') return { from: today, to: today };
  if (preset === '7' || preset === '30') start.setDate(start.getDate() - Number(preset) + 1);
  else if (preset === 'quarter') start.setMonth(Math.floor(start.getMonth() / 3) * 3, 1);
  else if (preset === 'year') start.setMonth(0, 1);
  return { from: iso(start), to: today };
}
function trendGroup(from: string, to: string): 'day' | 'week' | 'month' {
  const days = Math.ceil((new Date(to).getTime() - new Date(from).getTime()) / 86400000) + 1;
  return days > 120 ? 'month' : days > 35 ? 'week' : 'day';
}
function Change({ value }: { value: number | null }) {
  if (value === null) return <span className="muted">Нет данных для сравнения</span>;
  return <span className={value >= 0 ? 'positive' : 'negative'}>{value > 0 ? '+' : ''}{value}%</span>;
}

export default function DashboardPage() {
  const [preset, setPreset] = useState<Preset>('30');
  const initial = useMemo(() => initialRange('30'), []);
  const [from, setFrom] = useState(initial.from);
  const [to, setTo] = useState(initial.to);
  const [metric, setMetric] = useState<Metric>('revenue');
  const groupBy = trendGroup(from, to);
  const query = useQuery({
    queryKey: ['analytics', from, to, groupBy],
    queryFn: () => request<Analytics>('/admin/analytics?' + new URLSearchParams({
      from_date: from, to_date: to, group_by: groupBy
    }))
  });

  function selectPreset(value: Preset) {
    setPreset(value);
    if (value !== 'custom') {
      const range = initialRange(value);
      setFrom(range.from);
      setTo(range.to);
    }
  }
  const data = query.data;
  const attentionCount = data ? data.attention.overdue_orders.length + data.attention.waiting_delivery.length
    + data.attention.low_stock.length + data.attention.missing_purchase_price.length : 0;

  return <div>
    <div className="page-toolbar">
      <div className="toolbar-left">
        {([
          ['today', 'Сегодня'], ['7', '7 дней'], ['30', '30 дней'],
          ['quarter', 'Квартал'], ['year', 'Год'], ['custom', 'Период']
        ] as Array<[Preset, string]>).map(([key, label]) => <button key={key} className={preset === key ? 'button primary small' : 'button secondary small'} onClick={() => selectPreset(key)}>{label}</button>)}
      </div>
      <div className="toolbar-right">
        <label className="toolbar-check">С <input className="input" type="date" value={from} onChange={event => { setFrom(event.target.value); setPreset('custom'); }} /></label>
        <label className="toolbar-check">По <input className="input" type="date" value={to} onChange={event => { setTo(event.target.value); setPreset('custom'); }} /></label>
      </div>
    </div>
    {query.isError && <div className="notice error">{query.error.message}</div>}
    {query.isLoading && <div className="notice">Загружаем показатели за выбранный период…</div>}
    {data && <>
      <div className="kpi-grid">
        <div className="kpi-card"><div className="kpi-label">Выручка по оплаченным заказам</div><div className="kpi-value">{money(data.current.revenue_kop)}</div><div className="kpi-foot"><Change value={data.changes.revenue_kop} /> к предыдущему периоду</div></div>
        <div className="kpi-card"><div className="kpi-label">Заказы</div><div className="kpi-value">{data.current.orders.toLocaleString('ru-RU')}</div><div className="kpi-foot"><Change value={data.changes.orders} /> к предыдущему периоду</div></div>
        <div className="kpi-card"><div className="kpi-label">Средний чек</div><div className="kpi-value">{money(data.current.average_check_kop)}</div><div className="kpi-foot"><Change value={data.changes.average_check_kop} /> к предыдущему периоду</div></div>
        <div className="kpi-card"><div className="kpi-label">Продано единиц</div><div className="kpi-value">{Number(data.current.units_sold).toLocaleString('ru-RU', { maximumFractionDigits: 3 })}</div><div className="kpi-foot"><Change value={data.changes.units_sold} /> к предыдущему периоду</div></div>
      </div>
      <div className="dashboard-grid">
        <section className="card">
          <div className="card-head"><div><h2>Динамика продаж</h2><p>Группировка: {groupBy === 'day' ? 'по дням' : groupBy === 'week' ? 'по неделям' : 'по месяцам'}</p></div>
            <div className="chart-switch"><button className={metric === 'revenue' ? 'active' : ''} onClick={() => setMetric('revenue')}>Выручка</button><button className={metric === 'orders' ? 'active' : ''} onClick={() => setMetric('orders')}>Заказы</button></div>
          </div>
          <div className="chart-wrap">
            <ResponsiveContainer width="100%" height="100%">
              {metric === 'revenue'
                ? <LineChart data={data.chart}><CartesianGrid strokeDasharray="3 3" stroke="#eee8e0"/><XAxis dataKey="period" tick={{ fontSize: 9 }}/><YAxis tick={{ fontSize: 9 }} tickFormatter={value => (value / 100000).toFixed(0) + ' т.'}/><Tooltip formatter={(value) => money(Number(value))}/><Line type="monotone" dataKey="revenue_kop" name="Выручка" stroke="#9b704f" strokeWidth={2.5} dot={false}/></LineChart>
                : <BarChart data={data.chart}><CartesianGrid strokeDasharray="3 3" stroke="#eee8e0"/><XAxis dataKey="period" tick={{ fontSize: 9 }}/><YAxis tick={{ fontSize: 9 }}/><Tooltip/><Bar dataKey="orders" name="Заказы" fill="#789071" radius={[5,5,0,0]}/></BarChart>}
            </ResponsiveContainer>
          </div>
        </section>
        <section className="card">
          <div className="card-head"><div><h2>Требует внимания</h2><p>{attentionCount} сигналов требуют проверки</p></div><span className={attentionCount ? 'pill amber' : 'pill green'}>{attentionCount ? 'Проверить' : 'В порядке'}</span></div>
          <div className="alert-list">
            {data.attention.overdue_orders.length > 0 && <div className="alert-item"><div className="alert-mark">!</div><div><strong>Истёк срок неоплаченного резерва · {data.attention.overdue_orders.length}</strong>{data.attention.overdue_orders.slice(0,3).map(item => <small key={item.id}>{item.order_number} · {item.status}</small>)}</div></div>}
            {data.attention.waiting_delivery.length > 0 && <div className="alert-item"><div className="alert-mark">↗</div><div><strong>Ожидают расчёта доставки · {data.attention.waiting_delivery.length}</strong>{data.attention.waiting_delivery.slice(0,3).map(item => <small key={item.id}>{item.order_number} · {dateTime(item.created_at)}</small>)}</div></div>}
            {data.attention.low_stock.length > 0 && <div className="alert-item"><div className="alert-mark">↓</div><div><strong>Критический остаток · {data.attention.low_stock.length}</strong>{data.attention.low_stock.slice(0,3).map(item => <small key={item.id}>{item.sku} · {item.available} из порога {item.threshold}</small>)}</div></div>}
            {data.attention.missing_purchase_price.length > 0 && <div className="alert-item"><div className="alert-mark">₽</div><div><strong>Нет закупочной цены · {data.attention.missing_purchase_price.length}</strong>{data.attention.missing_purchase_price.slice(0,3).map(item => <small key={item.id}>{item.sku} · {item.name}</small>)}</div></div>}
            {!attentionCount && <div className="empty-state">Активных предупреждений нет.</div>}
          </div>
        </section>
      </div>
      <div className="dashboard-grid" style={{ marginTop: 16 }}>
        <section className="card">
          <div className="card-head"><div><h2>Топ-5 товаров</h2><p>По сумме продаж за период</p></div></div>
          {data.current.top_products.length ? <div className="table-wrap"><table><thead><tr><th>Товар</th><th>Количество</th><th>Продажи</th></tr></thead><tbody>{data.current.top_products.map(row => <tr key={row.product_id}><td><strong>{row.name}</strong><span className="table-sub">{row.sku}</span></td><td>{row.quantity}</td><td>{money(row.revenue_kop)}</td></tr>)}</tbody></table></div> : <div className="empty-state">За выбранный период нет оплаченных продаж.</div>}
        </section>
        <section className="card">
          <div className="card-head"><div><h2>Прибыльность категории</h2><p>Продажи минус закупочная стоимость</p></div></div>
          {data.current.most_profitable_category ? <><div className="kpi-value">{data.current.most_profitable_category.category}</div><div className="kpi-foot positive">{money(data.current.most_profitable_category.profit_kop)} расчётной прибыли</div></> : <div className="empty-state">Нет данных о закупочной стоимости и прибыли.</div>}
          <div className="notice warning" style={{ marginTop: 16 }}>Прибыль не включает строки без закупочной цены. Таких строк в периоде: {data.current.missing_purchase_price_lines}.</div>
        </section>
      </div>
    </>}
  </div>;
}