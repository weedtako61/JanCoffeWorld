import type { ReactNode } from 'react';
import type { AdminUser } from '@/auth';

export type PageId = 'dashboard' | 'products' | 'orders' | 'warehouse' | 'settings' | 'pages' | 'staff' | 'recipes' | 'audit';

const navigation: Array<{ id: PageId; label: string; icon: string; adminOnly?: boolean }> = [
  { id: 'dashboard', label: 'Обзор', icon: '◫' },
  { id: 'products', label: 'Товары', icon: '▦' },
  { id: 'orders', label: 'Заказы', icon: '▤' },
  { id: 'warehouse', label: 'Склад', icon: '▥' },
  { id: 'settings', label: 'Настройки', icon: '⚙', adminOnly: true },
  { id: 'pages', label: 'Юридические страницы', icon: '▧', adminOnly: true },
  { id: 'staff', label: 'Сотрудники', icon: '♙', adminOnly: true },
  { id: 'recipes', label: 'Рецепты', icon: '◉', adminOnly: true },
  { id: 'audit', label: 'Журнал аудита', icon: '≡', adminOnly: true }
];

const titles: Record<PageId, string> = {
  dashboard: 'Обзор магазина',
  products: 'Каталог и PIM',
  orders: 'Заказы',
  warehouse: 'Склад',
  settings: 'Настройки магазина',
  pages: 'Юридические страницы',
  staff: 'Команда',
  recipes: 'Шаблоны напитков',
  audit: 'Журнал аудита'
};

export function AppShell(props: {
  user: AdminUser;
  page: PageId;
  onPage: (page: PageId) => void;
  onLogout: () => void;
  children: ReactNode;
}) {
  const items = navigation.filter(item => !item.adminOnly || props.user.role === 'admin');
  return <div className="app-shell">
    <aside className="sidebar">
      <div className="brand-lockup"><div className="brand-mark">J</div><div><strong>JanCoffeWorld</strong><small>УПРАВЛЕНИЕ</small></div></div>
      <div className="nav-caption">РАБОЧЕЕ ПРОСТРАНСТВО</div>
      <nav className="main-nav">
        {items.map(item => <button key={item.id} className={props.page === item.id ? 'nav-item active' : 'nav-item'} onClick={() => props.onPage(item.id)}>
          <span className="nav-icon">{item.icon}</span><span>{item.label}</span>
        </button>)}
      </nav>
      <div className="sidebar-bottom">
        <div className="user-card"><div className="avatar">{(props.user.name || props.user.email).slice(0, 1).toUpperCase()}</div><div className="user-meta"><strong>{props.user.name || props.user.email}</strong><small>{props.user.role === 'admin' ? 'Администратор' : 'Менеджер'}</small></div></div>
        <button className="logout-button" onClick={props.onLogout}>↪ Выйти</button>
      </div>
    </aside>
    <main className="main-area">
      <header className="topbar"><div><div className="eyebrow">JANCOFFEEWORLD / ПАНЕЛЬ УПРАВЛЕНИЯ</div><h1>{titles[props.page]}</h1></div><div className="topbar-right"><span className="status-dot"/> API подключён</div></header>
      <div className="page-content">{props.children}</div>
    </main>
  </div>;
}