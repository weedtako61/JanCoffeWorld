import Link from 'next/link';
import type { Metadata } from 'next';
import { notFound } from 'next/navigation';
import { serverGet } from '@/lib/api';

interface LegalPage { slug: string; title: string; content_html: string; version: string }
type Params = Promise<{ slug: string }>;

async function loadPage(slug: string) {
  return await serverGet<LegalPage>('/api/pages/' + encodeURIComponent(slug), 300);
}

export async function generateMetadata({ params }: { params: Params }): Promise<Metadata> {
  const { slug } = await params;
  const page = await loadPage(slug);
  return { title: page?.title || 'Информационная страница', description: page?.title || undefined };
}

export default async function LegalPageView({ params }: { params: Params }) {
  const { slug } = await params;
  const page = await loadPage(slug);
  if (!page) notFound();
  return <div className="page-wrap"><div className="container">
    <div className="breadcrumbs"><Link href="/">Главная</Link><span>/</span><span>{page.title}</span></div>
    <div className="page-heading"><div className="eyebrow">Информация для покупателей</div><h1>{page.title}</h1></div>
    <article className="legal-content" dangerouslySetInnerHTML={{ __html: page.content_html }} />
    <p className="legal-warning">Юридические тексты необходимо проверить и утвердить у продавца перед публикацией и началом продаж.</p>
  </div></div>;
}
