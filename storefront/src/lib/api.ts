import type { Category, CatalogProduct } from '@/lib/types';

const SERVER_API = process.env.BACKEND_URL || 'http://localhost:8000';
const PUBLIC_API = process.env.NEXT_PUBLIC_API_URL || '';

export function apiUrl(path: string, server = false): string {
  const base = server ? SERVER_API : PUBLIC_API;
  return base + (path.startsWith('/') ? path : '/' + path);
}

export async function serverGet<T>(path: string, revalidate = 60): Promise<T | null> {
  try {
    const response = await fetch(apiUrl(path, true), {
      next: { revalidate },
      headers: { Accept: 'application/json' }
    });
    if (!response.ok) return null;
    return await response.json() as T;
  } catch {
    return null;
  }
}

export async function browserRequest<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  headers.set('Accept', 'application/json');
  if (typeof window !== 'undefined') {
    const token = window.localStorage.getItem('jcw_access_token');
    if (token) headers.set('Authorization', 'Bearer ' + token);
  }
  const response = await fetch(apiUrl(path), { ...init, headers, credentials: 'include' });
  if (!response.ok) {
    let message = 'Не удалось выполнить запрос';
    try {
      const data = await response.json() as { detail?: string; message?: string };
      message = data.detail || data.message || message;
    } catch {
      // Keep generic error for non-JSON responses.
    }
    throw new Error(message);
  }
  if (response.status === 204) return undefined as T;
  return await response.json() as T;
}

export function mediaUrl(path?: string | null): string {
  if (!path) return '';
  if (/^https?:\/\//i.test(path)) return path;
  const clean = path.replace(/^\/+/, '');
  return (process.env.NEXT_PUBLIC_API_URL || '') + (clean.startsWith('media/') ? '/' + clean : '/media/' + clean);
}

export async function getCategories(): Promise<Category[]> {
  return await serverGet<Category[]>('/api/catalog/categories') ?? [];
}

export async function getProductCards(query = ''): Promise<CatalogProduct[]> {
  return await serverGet<CatalogProduct[]>('/api/catalog/product-cards' + query) ?? [];
}
