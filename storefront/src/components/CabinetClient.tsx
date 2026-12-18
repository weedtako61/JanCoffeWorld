'use client';

import type { FormEvent } from 'react';
import { useEffect, useMemo, useState } from 'react';
import Link from 'next/link';
import { browserRequest } from '@/lib/api';
import { formatPrice } from '@/lib/commerce';
import { useCartStore } from '@/lib/cart-store';
import type { CatalogProduct, CustomerOrder } from '@/lib/types';
import DownloadInvoiceButton from '@/components/DownloadInvoiceButton';

interface Profile { inn: string; kpp?: string; ogrn?: string; name: string; legal_address: string; bank_name?: string; bik?: string; account?: string; corr_account?: string; director?: string }
interface Address { id?: number; label: string; recipient_name: string; phone: string; city: string; address: string; postal_code?: string; comment?: string; is_default?: boolean }
interface OrderItem { sku: string; name: string; quantity: number; price_kop: number; vat_rate: string }
const EMPTY_PROFILE: Profile = { inn: '', name: '', legal_address: '' };
const EMPTY_ADDRESS: Address = { label: 'Основной', recipient_name: '', phone: '', city: '', address: '' };

export default function CabinetClient({ products }: { products: CatalogProduct[] }) {
  const addItem = useCartStore(state => state.addItem);
  const bySku = useMemo(() => new Map(products.map(item => [item.sku, item])), [products]);
  const [loggedIn, setLoggedIn] = useState(false);
  const [orders, setOrders] = useState<CustomerOrder[]>([]);
  const [profile, setProfile] = useState<Profile>(EMPTY_PROFILE);
  const [addresses, setAddresses] = useState<Address[]>([]);
  const [address, setAddress] = useState<Address>(EMPTY_ADDRESS);
  const [message, setMessage] = useState('');
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    async function load() {
      try {
        await browserRequest('/api/auth/me');
        const [orderRows, company, addressRows] = await Promise.all([
          browserRequest<CustomerOrder[]>('/api/orders'),
          browserRequest<Profile | null>('/api/profile/company'),
          browserRequest<Address[]>('/api/profile/addresses')
        ]);
        setOrders(orderRows); if (company) setProfile(company); setAddresses(addressRows); setLoggedIn(true);
      } catch { setLoggedIn(false); }
    }
    void load();
  }, []);

  async function saveProfile(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setBusy(true); setMessage('');
    try {
      await browserRequest('/api/profile/company', { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(profile) });
      setMessage('Реквизиты сохранены.');
    } catch (error) { setMessage(error instanceof Error ? error.message : 'Не удалось сохранить реквизиты.'); }
    finally { setBusy(false); }
  }

  async function saveAddress(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setBusy(true); setMessage('');
    try {
      const result = await browserRequest<Address>('/api/profile/addresses', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ ...address, is_default: addresses.length === 0 }) });
      setAddresses(rows => [...rows, result]); setAddress(EMPTY_ADDRESS); setMessage('Адрес добавлен.');
    } catch (error) { setMessage(error instanceof Error ? error.message : 'Не удалось сохранить адрес.'); }
    finally { setBusy(false); }
  }

  async function repeatOrder(number: string) {
    try {
      const lines = await browserRequest<OrderItem[]>('/api/orders/' + encodeURIComponent(number) + '/items');
      let added = 0;
      for (const line of lines) {
        const product = bySku.get(line.sku);
        if (product) { addItem(product, Number(line.quantity)); added++; }
      }
      setMessage(added ? 'Товары добавлены в корзину.' : 'Товары из заказа больше не доступны в каталоге.');
    } catch (error) { setMessage(error instanceof Error ? error.message : 'Не удалось повторить заказ.'); }
  }

  if (!loggedIn) return <div className="empty-state"><h2>Войдите в личный кабинет</h2><p>Здесь хранятся заказы, реквизиты и адреса доставки.</p><Link href="/login" className="button button--primary">Войти</Link><p><Link href="/register">Создать аккаунт</Link></p></div>;

  return <div className="cabinet-layout">
    <section className="cabinet-section"><div className="section-kicker">История покупок</div><h2>Мои заказы</h2>
      {orders.length ? <div className="orders-list">{orders.map(order => <article className="account-order" key={order.id}>
        <div><strong>{order.order_number}</strong><small>{new Date(order.created_at).toLocaleDateString('ru-RU')} · {order.status}</small></div><strong>{formatPrice(order.total_kop)}</strong>
        <div className="account-order__actions"><button className="text-button" onClick={() => void repeatOrder(order.order_number)}>Повторить заказ</button><DownloadInvoiceButton orderNumber={order.order_number} /><Link href={'/zakaz/' + encodeURIComponent(order.order_number)}>Подробнее</Link></div>
      </article>)}</div> : <p className="muted">Заказов пока нет.</p>}
    </section>
    <div className="cabinet-columns">
      <section className="cabinet-section"><div className="section-kicker">Для юрлиц и ИП</div><h2>Реквизиты компании</h2><form className="stack-form" onSubmit={saveProfile}>
        <label className="form-field"><span>ИНН</span><input required value={profile.inn} onChange={e => setProfile({ ...profile, inn: e.target.value })} /></label>
        <label className="form-field"><span>Название</span><input required value={profile.name} onChange={e => setProfile({ ...profile, name: e.target.value })} /></label>
        <label className="form-field"><span>КПП</span><input value={profile.kpp || ''} onChange={e => setProfile({ ...profile, kpp: e.target.value })} /></label>
        <label className="form-field"><span>ОГРН / ОГРНИП</span><input value={profile.ogrn || ''} onChange={e => setProfile({ ...profile, ogrn: e.target.value })} /></label>
        <label className="form-field"><span>Юридический адрес</span><input value={profile.legal_address} onChange={e => setProfile({ ...profile, legal_address: e.target.value })} /></label>
        <button className="button button--outline" disabled={busy}>Сохранить реквизиты</button>
      </form></section>
      <section className="cabinet-section"><div className="section-kicker">Быстрое оформление</div><h2>Адреса доставки</h2>
        {addresses.map(item => <div className="saved-address" key={item.id}><strong>{item.label}</strong><span>{item.city}, {item.address}</span><small>{item.recipient_name} · {item.phone}</small></div>)}
        <form className="stack-form" onSubmit={saveAddress}>
          <label className="form-field"><span>Название адреса</span><input required value={address.label} onChange={e => setAddress({ ...address, label: e.target.value })} /></label>
          <label className="form-field"><span>Получатель</span><input required value={address.recipient_name} onChange={e => setAddress({ ...address, recipient_name: e.target.value })} /></label>
          <label className="form-field"><span>Телефон</span><input required value={address.phone} onChange={e => setAddress({ ...address, phone: e.target.value })} /></label>
          <label className="form-field"><span>Город</span><input required value={address.city} onChange={e => setAddress({ ...address, city: e.target.value })} /></label>
          <label className="form-field"><span>Адрес</span><input required value={address.address} onChange={e => setAddress({ ...address, address: e.target.value })} /></label>
          <button className="button button--outline" disabled={busy}>Добавить адрес</button>
        </form>
      </section>
    </div>
    {message && <p className="form-message">{message}</p>}
  </div>;
}
