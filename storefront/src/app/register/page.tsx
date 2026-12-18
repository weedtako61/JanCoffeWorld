import type { Metadata } from 'next';
import Link from 'next/link';
import AuthForm from '@/components/AuthForm';

export const metadata: Metadata = { title: 'Регистрация покупателя', robots: { index: false, follow: false } };

type SearchParams = Promise<{ order?: string; token?: string }>;

export default async function RegisterPage({ searchParams }: { searchParams: SearchParams }) {
  const { order, token } = await searchParams;
  return <div className="page-wrap"><div className="container"><div className="auth-shell"><div className="eyebrow">Личный кабинет</div><h1>Создать аккаунт</h1><p className="muted">Сохраняйте реквизиты, адреса и повторяйте заказы.</p><AuthForm mode="register" claimOrder={order} guestToken={token} /><p className="muted">Уже зарегистрированы? <Link href="/login">Войти</Link></p></div></div></div>;
}
