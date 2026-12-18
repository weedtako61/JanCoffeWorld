'use client';

import Link from 'next/link';
import { useCartStore } from '@/lib/cart-store';

function CartCount() {
  const count = useCartStore(state => state.items.reduce((sum, item) => sum + item.quantity, 0));
  const hydrated = useCartStore(state => state.hydrated);
  return <span className="cart-count">{hydrated ? count : 0}</span>;
}

export default function Header() {
  return <>
    <div className="topline"><div className="container topline__inner"><span>Поставки для кофеен по всей России</span><span>Оборудование · ингредиенты · упаковка</span></div></div>
    <header className="site-header">
      <div className="container header-main">
        <Link href="/" className="brand" aria-label="JanCoffeWorld — на главную"><span className="brand-mark">JC</span><span><strong>JanCoffeWorld</strong><small>ВСЁ ДЛЯ КОФЕЕН</small></span></Link>
        <form className="header-search" action="/catalog"><input name="q" placeholder="Найти кофе, оборудование, стаканы…" aria-label="Поиск по каталогу" /><button type="submit" aria-label="Искать">⌕</button></form>
        <div className="header-actions"><Link href="/cabinet" className="header-link"><span className="header-icon">♙</span><span>Кабинет</span></Link><Link href="/korzina" className="header-link"><span className="header-icon">▢</span><span>Корзина</span><CartCount /></Link></div>
      </div>
      <nav className="container main-nav" aria-label="Основная навигация">
        <Link href="/catalog">Каталог</Link><Link href="/catalog/sets">Комплекты под ключ</Link><Link href="/kalkulyator">Калькулятор напитка</Link><Link href="/dokumenty/delivery-payment">Доставка и оплата</Link><Link href="/dokumenty/contacts">Контакты</Link>
      </nav>
    </header>
  </>;
}
