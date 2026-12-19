import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';

const pkg = JSON.parse(await readFile(new URL('../package.json', import.meta.url), 'utf8'));

test('admin uses the pinned React, Vite and required workspace libraries', () => {
  assert.equal(pkg.dependencies.react, '19.3.1');
  assert.equal(pkg.dependencies['@tanstack/react-query'], '5.108.9');
  assert.equal(pkg.dependencies['@tiptap/react'], '3.35.2');
  assert.equal(pkg.dependencies.recharts, '3.11.3');
  assert.equal(pkg.scripts.build, 'tsc --noEmit && vite build');
});

test('all administration modules are included', async () => {
  const pages = ['DashboardPage', 'ProductsPage', 'OrdersPage', 'WarehousePage', 'SettingsPage', 'PagesPage', 'StaffPage', 'RecipesPage', 'AuditPage'];
  for (const page of pages) {
    await assert.doesNotReject(readFile(new URL('../src/pages/' + page + '.tsx', import.meta.url)));
  }
});