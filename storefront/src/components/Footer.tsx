import Link from 'next/link';

export default function Footer() {
  return <footer className="site-footer">
    <div className="container footer-grid">
      <div><Link href="/" className="brand brand--footer"><span className="brand-mark">JC</span><span><strong>JanCoffeWorld</strong><small>ВСЁ ДЛЯ КОФЕЕН</small></span></Link><p className="footer-note">Оборудование, ингредиенты, упаковка и решения для кофеен — в одном месте.</p></div>
      <div><h3>Покупателям</h3><Link href="/catalog">Каталог товаров</Link><Link href="/kalkulyator">Калькулятор себестоимости</Link><Link href="/cabinet">Личный кабинет</Link><Link href="/korzina">Корзина</Link></div>
      <div><h3>Информация</h3><Link href="/dokumenty/offer">Публичная оферта</Link><Link href="/dokumenty/privacy">Конфиденциальность</Link><Link href="/dokumenty/personal-data-consent">Персональные данные</Link><Link href="/dokumenty/cookies">Политика cookie</Link></div>
      <div><h3>Связаться</h3><p>Подбор комплекта и консультация</p><Link href="/dokumenty/contacts" className="footer-contact">Контакты и реквизиты</Link><small>Для физических лиц, ИП и организаций.</small></div>
    </div>
    <div className="container footer-bottom">© {new Date().getFullYear()} JanCoffeWorld · Цены указаны в рублях.</div>
  </footer>;
}
