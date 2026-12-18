import type { Metadata } from 'next';
import Link from 'next/link';
import AuthForm from '@/components/AuthForm';

export const metadata: Metadata = { title: 'Вход в личный кабинет', robots: { index: false, follow: false } };

export default function LoginPage() {
  return <div className="page-wrap"><div className="container"><div className="auth-shell"><div className="eyebrow">Рады видеть снова</div><h1>Войти</h1><AuthForm mode="login" /><p className="muted">Ещё нет аккаунта? <Link href="/register">Создать аккаунт</Link></p></div></div></div>;
}
