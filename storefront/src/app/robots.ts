import type { MetadataRoute } from 'next';

export default function robots(): MetadataRoute.Robots {
  const base = (process.env.PUBLIC_SITE_URL || 'http://localhost:3000').replace(/\/$/, '');
  return {
    rules: [{ userAgent: '*', allow: '/', disallow: ['/cabinet', '/oformlenie', '/login', '/register', '/zakaz/'] }],
    sitemap: base + '/sitemap.xml'
  };
}
