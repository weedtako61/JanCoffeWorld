import type { Metadata, Viewport } from 'next';
import '@fontsource-variable/inter';
import './globals.css';
import Header from '@/components/Header';
import Footer from '@/components/Footer';
import CartSync from '@/components/CartSync';
import CookieConsent from '@/components/CookieConsent';

const siteUrl = process.env.PUBLIC_SITE_URL || 'http://localhost:3000';

export const metadata: Metadata = {
  metadataBase: new URL(siteUrl),
  title: { default: 'Всё для кофеен — JanCoffeWorld', template: '%s | JanCoffeWorld' },
  description: 'Профессиональное оборудование, кофе, чай, сиропы, посуда и упаковка для кофеен. Комплекты под ключ, оптовые цены и доставка по России.',
  applicationName: 'JanCoffeWorld',
  openGraph: {
    type: 'website', locale: 'ru_RU', siteName: 'JanCoffeWorld',
    title: 'Всё для кофеен — JanCoffeWorld',
    description: 'Оборудование и ингредиенты для кофейного бизнеса. Комплекты под ключ и поставки по России.',
    url: siteUrl
  },
  robots: { index: true, follow: true },
  other: process.env.YANDEX_WEBMASTER_TOKEN ? { 'yandex-verification': process.env.YANDEX_WEBMASTER_TOKEN } : undefined
};

export const viewport: Viewport = { width: 'device-width', initialScale: 1, themeColor: '#f7f3ed' };

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return <html lang="ru"><body><CartSync /><Header /><main>{children}</main><Footer /><CookieConsent /></body></html>;
}
