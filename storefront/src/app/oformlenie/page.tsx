import Link from 'next/link';
import type { Metadata } from 'next';
import CheckoutForm from '@/components/CheckoutForm';

export const metadata: Metadata = { title: 'Оформление заказа', robots: { index: false, follow: false } };

export default function CheckoutPage() {
  return <div className="page-wrap"><div className="container">
    <div className="breadcrumbs"><Link href="/">Главная</Link><span>/</span><Link href="/korzina">Корзина</Link><span>/</span><span>Оформление</span></div>
    <div className="page-heading"><div className="eyebrow">Покупка без лишних шагов</div><h1>Оформление заказа</h1><p className="lead">Можно оформить заказ без регистрации. После покупки вы сможете создать пароль и сохранять реквизиты для следующих заказов.</p></div>
    <CheckoutForm />
  </div></div>;
}
