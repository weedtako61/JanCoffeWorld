import { useEffect, useState, type FormEvent } from 'react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { request, errorMessage, type AuthResult } from '@/api';
import { useAuthStore } from '@/auth';
import { AppShell, type PageId } from '@/components/Shell';
import DashboardPage from '@/pages/DashboardPage';
import ProductsPage from '@/pages/ProductsPage';
import OrdersPage from '@/pages/OrdersPage';
import WarehousePage from '@/pages/WarehousePage';
import SettingsPage from '@/pages/SettingsPage';
import PagesPage from '@/pages/PagesPage';
import StaffPage from '@/pages/StaffPage';
import RecipesPage from '@/pages/RecipesPage';
import AuditPage from '@/pages/AuditPage';

const queryClient = new QueryClient({
  defaultOptions: { queries: { staleTime: 20_000, retry: 1, refetchOnWindowFocus: false } }
});

function LoginView() {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const setSession = useAuthStore(state => state.setSession);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError('');
    try {
      const result = await request<AuthResult>('/auth/login', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email, password })
      }, false);
      setSession(result.access_token, result.user);
    } catch (reason) {
      setError(errorMessage(reason));
    } finally {
      setBusy(false);
    }
  }

  return <div className="login-screen">
    <div className="login-card">
      <div className="brand-lockup login-brand"><div className="brand-mark">J</div><div><strong>JanCoffeWorld</strong><small>ПАНЕЛЬ УПРАВЛЕНИЯ</small></div></div>
      <div className="eyebrow">ДОБРО ПОЖАЛОВАТЬ</div><h1>Войти в систему</h1>
      <p className="muted">Используйте учётную запись администратора или менеджера.</p>
      <form className="stack-form" onSubmit={submit}>
        <label className="form-field"><span>Email</span><input type="email" autoComplete="username" required value={email} onChange={event => setEmail(event.target.value)} /></label>
        <label className="form-field"><span>Пароль</span><input type="password" autoComplete="current-password" required value={password} onChange={event => setPassword(event.target.value)} /></label>
        {error && <div className="notice error">{error}</div>}
        <button className="button primary full" disabled={busy}>{busy ? 'Входим…' : 'Войти'}</button>
      </form>
      <small className="muted login-foot">Доступ предоставляется владельцем магазина.</small>
    </div>
  </div>;
}

function PasswordChange() {
  const [current, setCurrent] = useState('');
  const [next, setNext] = useState('');
  const [message, setMessage] = useState('');
  const [busy, setBusy] = useState(false);
  const user = useAuthStore(state => state.user);
  const setSession = useAuthStore(state => state.setSession);
  const token = useAuthStore(state => state.accessToken);
  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true); setMessage('');
    try {
      await request<void>('/auth/change-password', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ current_password: current, new_password: next })
      });
      if (user && token) setSession(token, { ...user, must_change_password: false });
    } catch (error) { setMessage(errorMessage(error)); }
    finally { setBusy(false); }
  }
  return <div className="login-screen"><div className="login-card"><div className="eyebrow">БЕЗОПАСНОСТЬ УЧЁТНОЙ ЗАПИСИ</div><h1>Смените временный пароль</h1><p className="muted">Для продолжения задайте новый пароль длиной не менее 12 символов.</p><form className="stack-form" onSubmit={submit}><label className="form-field"><span>Текущий пароль</span><input type="password" required value={current} onChange={e => setCurrent(e.target.value)} /></label><label className="form-field"><span>Новый пароль</span><input type="password" minLength={12} required value={next} onChange={e => setNext(e.target.value)} /></label>{message && <div className="notice error">{message}</div>}<button className="button primary full" disabled={busy}>Сохранить пароль</button></form></div></div>;
}

function Workspace() {
  const [ready, setReady] = useState(false);
  const [page, setPage] = useState<PageId>('dashboard');
  const user = useAuthStore(state => state.user);
  const setSession = useAuthStore(state => state.setSession);
  const clear = useAuthStore(state => state.clear);

  useEffect(() => {
    let active = true;
    request<AuthResult>('/auth/refresh', { method: 'POST' }, false)
      .then(result => { if (active) setSession(result.access_token, result.user); })
      .catch(() => { if (active) clear(); })
      .finally(() => { if (active) setReady(true); });
    return () => { active = false; };
  }, [setSession, clear]);

  async function logout() {
    try { await request<void>('/auth/logout', { method: 'POST' }, false); } catch { /* local session is still cleared */ }
    clear();
    queryClient.clear();
    setPage('dashboard');
  }

  if (!ready) return <div className="loading-screen"><span className="loader"/>Проверяем сессию…</div>;
  if (!user) return <LoginView />;
  if (user.must_change_password) return <PasswordChange />;

  const allowed = user.role === 'admin'
    ? page
    : (['dashboard', 'products', 'orders', 'warehouse'].includes(page) ? page : 'dashboard');

  return <AppShell user={user} page={allowed} onPage={setPage} onLogout={() => void logout()}>
    {allowed === 'dashboard' && <DashboardPage />}
    {allowed === 'products' && <ProductsPage />}
    {allowed === 'orders' && <OrdersPage />}
    {allowed === 'warehouse' && <WarehousePage />}
    {allowed === 'settings' && user.role === 'admin' && <SettingsPage />}
    {allowed === 'pages' && user.role === 'admin' && <PagesPage />}
    {allowed === 'staff' && user.role === 'admin' && <StaffPage />}
    {allowed === 'recipes' && user.role === 'admin' && <RecipesPage />}
    {allowed === 'audit' && user.role === 'admin' && <AuditPage />}
  </AppShell>;
}

export default function App() {
  return <QueryClientProvider client={queryClient}><Workspace /></QueryClientProvider>;
}