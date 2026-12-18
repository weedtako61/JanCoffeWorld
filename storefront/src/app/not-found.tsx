import Link from 'next/link';

export default function NotFound() {
  return <div className="page-wrap"><div className="container"><div className="empty-state"><div className="eyebrow">Ошибка 404</div><h1>Страница не найдена</h1><p>Похоже, адрес изменился или такой страницы больше нет.</p><Link href="/catalog" className="button button--primary">Вернуться в каталог</Link></div></div></div>;
}
