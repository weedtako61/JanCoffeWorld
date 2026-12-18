'use client';

import type { FormEvent } from 'react';
import { useState } from 'react';
import { useRouter } from 'next/navigation';
import { browserRequest } from '@/lib/api';

interface AuthResponse { access_token: string; user: { email: string; name: string; role: string } }

export default function AuthForm({ mode, claimOrder, guestToken }: { mode: 'login' | 'register'; claimOrder?: string; guestToken?: string }) {
  const router = useRouter();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [name, setName] = useState('');
  const [phone, setPhone] = useState('');
  const [message, setMessage] = useState('');
  const [loading, setLoading] = useState(false);
  const register = mode === 'register';

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setLoading(true); setMessage('');
    try {
      const endpoint = register && claimOrder && guestToken ? '/api/auth/claim-order' : '/api/auth/' + mode;
      const payload = register && claimOrder && guestToken
        ? { order_number: claimOrder, guest_token: guestToken, email, name, password }
        : register ? { email, password, name, phone } : { email, password };
      const result = await browserRequest<AuthResponse>(endpoint, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });
      localStorage.setItem('jcw_access_token', result.access_token);
      router.push('/cabinet'); router.refresh();
    } catch (error) { setMessage(error instanceof Error ? error.message : 'Не удалось выполнить вход.'); }
    finally { setLoading(false); }
  }

  return <form className="auth-form" onSubmit={submit}>
    {register && <label className="form-field"><span>Ваше имя</span><input required value={name} onChange={e => setName(e.target.value)} autoComplete="name" /></label>}
    <label className="form-field"><span>Email</span><input required type="email" value={email} onChange={e => setEmail(e.target.value)} autoComplete="email" /></label>
    {register && <label className="form-field"><span>Телефон</span><input type="tel" value={phone} onChange={e => setPhone(e.target.value)} autoComplete="tel" /></label>}
    <label className="form-field"><span>Пароль</span><input required type="password" minLength={register ? 12 : 1} value={password} onChange={e => setPassword(e.target.value)} autoComplete={register ? 'new-password' : 'current-password'} /></label>
    {register && <small>Не менее 12 символов.</small>}
    <button className="button button--primary button--large" disabled={loading}>{loading ? 'Подождите…' : register ? 'Создать аккаунт' : 'Войти'}</button>
    {message && <p className="form-message" role="alert">{message}</p>}
  </form>;
}
