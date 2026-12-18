import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';

const packageJson = JSON.parse(await readFile(new URL('../package.json', import.meta.url), 'utf8'));

test('storefront uses the pinned Next.js App Router stack', () => {
  assert.equal(packageJson.dependencies.next, '16.5.3');
  assert.equal(packageJson.dependencies.react, '19.3.1');
  assert.equal(packageJson.scripts.build, 'next build');
});

test('public pages and technical SEO routes are present', async () => {
  const routes = [
    '../src/app/page.tsx',
    '../src/app/catalog/page.tsx',
    '../src/app/catalog/[slug]/page.tsx',
    '../src/app/tovar/[slug]/page.tsx',
    '../src/app/korzina/page.tsx',
    '../src/app/oformlenie/page.tsx',
    '../src/app/kalkulyator/page.tsx',
    '../src/app/sitemap.ts',
    '../src/app/robots.ts'
  ];
  for (const route of routes) await assert.doesNotReject(readFile(new URL(route, import.meta.url)));
});
