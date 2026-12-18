'use client';

import type { FormEvent } from 'react';
import { useState } from 'react';
import { useRouter } from 'next/navigation';
import Link from 'next/link';
import { browserRequest } from '@/lib/api';
import { formatPrice } from '@/lib/commerce';
import { useCartStore } from '@/lib/cart-store';
import type { CustomerOrder } from '@/lib/types';

interface CompanySuggestion {
  value?: string;
  data?: {
    name?: { full_with_opf?: string; short_with_opf?: string };
    inn?: string;
    kpp?: string;
    ogrn?: string;
    address?: { value?: string };
  };
}

function checksum(digits: string, weights: number[]): string {
  return String((weights.reduce((sum, weight, index) => sum + Number(digits[index]) * weight, 0) % 11) % 10);
}

function validInn(value: string): boolean {
  const inn = value.replace(/\D/g, '');
  if (inn.length === 10) return checksum(inn, [2, 4, 10, 3, 5, 9, 4, 6, 8]) === inn[9];
  if (inn.length === 12) {
    return checksum(inn, [7, 2, 4, 10, 3, 5, 9, 4, 6, 8]) === inn[10]
      && checksum(inn, [3, 7, 2, 4, 10, 3, 5, 9, 4, 6, 8]) === inn[11];
  }
  return false;
}

export default function CheckoutForm() {
  const router = useRouter();
  const items = useCartStore(state => state.items);
  const snapshot = useCartStore(state => state.snapshot);
  const clearCart = useCartStore(state => state.clear);
  const [kind, setKind] = useState<'person' | 'company'>('person');
  const [payment, setPayment] = useState<'online' | 'invoice'>('online');
  const [delivery, setDelivery] = useState<'pickup' | 'cdek' | 'dellin' | 'pek'>('pickup');
  const [name, setName] = useState('');
  const [phone, setPhone] = useState('');
  const [email, setEmail] = useState('');
  const [inn, setInn] = useState('');
  const [company, setCompany] = useState('');
  const [kpp, setKpp] = useState('');
  const [legalAddress, setLegalAddress] = useState('');
  const [city, setCity] = useState('');
  const [address, setAddress] = useState('');
  const [comment, setComment] = useState('');
  const [personalConsent, setPersonalConsent] = useState(false);
  const [offerConsent, setOfferConsent] = useState(false);
  const [suggestions, setSuggestions] = useState<CompanySuggestion[]>([]);
  const [message, setMessage] = useState('');
  const [loading, setLoading] = useState(false);

  async function findCompany() {
    setMessage('');
    if (!validInn(inn)) { setMessage('Проверьте ИНН: не хватает цифр или контрольная сумма неверна.'); return; }
    try {
      const result = await browserRequest<CompanySuggestion[]>('/api/integrations/company/suggest', {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ query: inn })
      });
      setSuggestions(result);
      if (!result.length) setMessage('Совпадений не найдено. Заполните реквизиты вручную.');
    } catch {
      setMessage('Подсказки DaData временно недоступны. Заполните реквизиты вручную.');
    }
  }

  function chooseCompany(item: CompanySuggestion) {
    const data = item.data;
    if (!data) return;
    setCompany(data.name?.full_with_opf || data.name?.short_with_opf || item.value || '');
    setInn(data.inn || inn);
    setKpp(data.kpp || '');
    setLegalAddress(data.address?.value || '');
    setSuggestions([]);
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setMessage('');
    if (!items.length) { setMessage('Корзина пуста.'); return; }
    if (!personalConsent || !offerConsent) { setMessage('Отметьте оба обязательных согласия.'); return; }
    if (kind === 'company' && (!validInn(inn) || !company.trim())) { setMessage('Укажите корректный ИНН и наименование компании.'); return; }
    setLoading(true);
    try {
      const order = await browserRequest<CustomerOrder>('/api/orders', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          items: items.map(item => ({ product_id: item.productId, quantity: item.quantity })),
          customer_type: kind, contact_name: name, phone, email,
          company_inn: kind === 'company' ? inn : null,
          company_kpp: kind === 'company' ? kpp : null,
          company_name: kind === 'company' ? company : null,
          company_legal_address: kind === 'company' ? legalAddress : null,
          delivery_method: delivery, delivery_city: city, delivery_address: address,
          payment_method: payment, customer_comment: comment,
          personal_data_consent: personalConsent, offer_consent: offerConsent
        })
      });
      clearCart();
      const token = order.guest_access_token || '';
      router.push('/zakaz/' + encodeURIComponent(order.order_number) + (token ? '?token=' + encodeURIComponent(token) : ''));
    } catch (error) {
      setMessage(error instanceof Error ? error.message : 'Не удалось оформить заказ.');
    } finally { setLoading(false); }
  }

  if (!items.length) return <div className="empty-state"><h2>Корзина пуста</h2><p>Сначала добавьте товары из каталога.</p><Link className="button button--primary" href="/catalog">Открыть каталог</Link></div>;

  return <form className="checkout-form" onSubmit={submit}>
    <section className="checkout-section"><div className="section-kicker">01 · Контакты</div><h2>Кто оформляет заказ?</h2><div className="form-grid">
      <label className="form-field"><span>Имя и фамилия</span><input required value={name} onChange={e => setName(e.target.value)} autoComplete="name" /></label>
      <label className="form-field"><span>Телефон</span><input required type="tel" value={phone} onChange={e => setPhone(e.target.value)} autoComplete="tel" placeholder="+7 900 000-00-00" /></label>
      <label className="form-field form-field--wide"><span>Email для подтверждения заказа</span><input required type="email" value={email} onChange={e => setEmail(e.target.value)} autoComplete="email" /></label>
    </div></section>

    <section className="checkout-section"><div className="section-kicker">02 · Плательщик</div><h2>Для кого покупаете?</h2>
      <div className="choice-row">
        <label><input type="radio" checked={kind === 'person'} onChange={() => { setKind('person'); setPayment('online'); }} /> Физическое лицо</label>
        <label><input type="radio" checked={kind === 'company'} onChange={() => setKind('company')} /> Юрлицо / ИП</label>
      </div>
      {kind === 'company' && <div className="form-grid company-fields">
        <label className="form-field"><span>ИНН</span><input required inputMode="numeric" value={inn} onChange={e => setInn(e.target.value.replace(/\D/g, '').slice(0, 12))} /></label>
        <div className="form-field suggestion-field"><span>Подсказка организации</span><button type="button" className="button button--outline" onClick={() => void findCompany()}>Найти по ИНН</button></div>
        <label className="form-field form-field--wide"><span>Название организации / ИП</span><input required value={company} onChange={e => setCompany(e.target.value)} /></label>
        <label className="form-field"><span>КПП</span><input value={kpp} onChange={e => setKpp(e.target.value)} /></label>
        <label className="form-field form-field--wide"><span>Юридический адрес</span><input value={legalAddress} onChange={e => setLegalAddress(e.target.value)} /></label>
        {suggestions.length > 0 && <div className="suggestions form-field--wide">{suggestions.map((item, index) => <button type="button" key={index} onClick={() => chooseCompany(item)}>{item.data?.name?.full_with_opf || item.value || item.data?.inn}</button>)}</div>}
      </div>}
    </section>

    <section className="checkout-section"><div className="section-kicker">03 · Доставка</div><h2>Как удобнее получить?</h2>
      <div className="choice-grid">
        <label className={delivery === 'pickup' ? 'choice-card is-selected' : 'choice-card'}><input type="radio" checked={delivery === 'pickup'} onChange={() => setDelivery('pickup')} /><strong>Самовывоз</strong><small>0 ₽</small></label>
        <label className={delivery === 'cdek' ? 'choice-card is-selected' : 'choice-card'}><input type="radio" checked={delivery === 'cdek'} onChange={() => setDelivery('cdek')} /><strong>СДЭК</strong><small>Терминал или адрес</small></label>
        <label className={delivery === 'dellin' ? 'choice-card is-selected' : 'choice-card'}><input type="radio" checked={delivery === 'dellin'} onChange={() => setDelivery('dellin')} /><strong>Деловые Линии</strong><small>Габаритные грузы</small></label>
        <label className={delivery === 'pek' ? 'choice-card is-selected' : 'choice-card'}><input type="radio" checked={delivery === 'pek'} onChange={() => setDelivery('pek')} /><strong>ПЭК</strong><small>Расчёт менеджером</small></label>
      </div>
      {delivery !== 'pickup' && <div className="form-grid"><label className="form-field"><span>Город</span><input required value={city} onChange={e => setCity(e.target.value)} /></label><label className="form-field"><span>Адрес или терминал</span><input required value={address} onChange={e => setAddress(e.target.value)} /></label><p className="form-hint form-field--wide">После оформления менеджер подтвердит тариф и стоимость доставки. Оплата будет доступна после расчёта. Автоматический тариф зависит от адреса, габаритов и настроек договора перевозчика.</p></div>}
    </section>

    <section className="checkout-section"><div className="section-kicker">04 · Оплата</div><h2>Как оплатите?</h2><div className="choice-row">
      <label><input type="radio" checked={payment === 'online'} onChange={() => setPayment('online')} /> Онлайн — карта или СБП</label>
      {kind === 'company' && <label><input type="radio" checked={payment === 'invoice'} onChange={() => setPayment('invoice')} /> По счёту</label>}
    </div></section>

    <section className="checkout-section"><div className="section-kicker">05 · Комментарий и согласия</div>
      <label className="form-field"><span>Комментарий к заказу</span><textarea rows={3} value={comment} onChange={e => setComment(e.target.value)} /></label>
      <label className="consent-row"><input type="checkbox" checked={personalConsent} onChange={e => setPersonalConsent(e.target.checked)} /><span>Согласен(на) на обработку персональных данных в соответствии с <Link href="/dokumenty/privacy">политикой конфиденциальности</Link>.</span></label>
      <label className="consent-row"><input type="checkbox" checked={offerConsent} onChange={e => setOfferConsent(e.target.checked)} /><span>Принимаю условия <Link href="/dokumenty/offer">публичной оферты</Link>.</span></label>
    </section>

    <div className="checkout-submit"><div><small>Итого по товарам</small><strong>{formatPrice(snapshot?.total_kop ?? 0)}</strong><small>Доставка ТК будет рассчитана отдельно.</small></div><button className="button button--primary button--large" type="submit" disabled={loading || !snapshot}>{loading ? 'Оформляем…' : 'Подтвердить заказ'}</button></div>
    {message && <p className="form-message" role="alert">{message}</p>}
  </form>;
}
