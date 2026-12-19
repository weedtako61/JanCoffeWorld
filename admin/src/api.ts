import { useAuthStore, type AdminUser } from '@/auth';

export interface AuthResult {
  access_token: string;
  user: AdminUser;
}

export async function request<T>(
  path: string,
  init: RequestInit = {},
  retryUnauthorized = true
): Promise<T> {
  const headers = new Headers(init.headers);
  headers.set('Accept', 'application/json');
  const token = useAuthStore.getState().accessToken;
  if (token) headers.set('Authorization', 'Bearer ' + token);
  const response = await fetch(path.startsWith('/api/') ? path : '/api' + path, {
    ...init,
    headers,
    credentials: 'include'
  });

  if (response.status === 401 && retryUnauthorized && path !== '/auth/refresh' && path !== '/auth/login') {
    try {
      const fresh = await request<AuthResult>('/auth/refresh', { method: 'POST' }, false);
      useAuthStore.getState().setSession(fresh.access_token, fresh.user);
      return await request<T>(path, init, false);
    } catch {
      useAuthStore.getState().clear();
    }
  }

  if (!response.ok) {
    let message = 'Не удалось выполнить запрос';
    try {
      const body = await response.json() as { detail?: string; message?: string };
      message = body.detail || body.message || message;
    } catch {
      // Keep a generic message for an empty or non-JSON response.
    }
    throw new Error(message);
  }
  if (response.status === 204) return undefined as T;
  return await response.json() as T;
}

export async function downloadFile(path: string, filename: string): Promise<void> {
  const urlPath = path.startsWith('/api/') ? path : '/api' + path;
  const headers = new Headers();
  const token = useAuthStore.getState().accessToken;
  if (token) headers.set('Authorization', 'Bearer ' + token);
  let response = await fetch(urlPath, { headers, credentials: 'include' });
  if (response.status === 401) {
    const fresh = await request<AuthResult>('/auth/refresh', { method: 'POST' }, false);
    useAuthStore.getState().setSession(fresh.access_token, fresh.user);
    headers.set('Authorization', 'Bearer ' + fresh.access_token);
    response = await fetch(urlPath, { headers, credentials: 'include' });
  }
  if (!response.ok) {
    let message = 'Не удалось скачать файл';
    try { message = (await response.json() as { detail?: string }).detail || message; } catch { /* ignore */ }
    throw new Error(message);
  }
  const url = URL.createObjectURL(await response.blob());
  const anchor = document.createElement('a');
  anchor.href = url;
  anchor.download = filename;
  document.body.append(anchor);
  anchor.click();
  anchor.remove();
  URL.revokeObjectURL(url);
}

export function money(kopecks: number | null | undefined): string {
  return new Intl.NumberFormat('ru-RU', { style: 'currency', currency: 'RUB', maximumFractionDigits: 0 })
    .format((kopecks || 0) / 100);
}

export function dateTime(value: string | null | undefined): string {
  if (!value) return '—';
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? '—' : new Intl.DateTimeFormat('ru-RU', {
    dateStyle: 'short', timeStyle: 'short', timeZone: 'Europe/Moscow'
  }).format(date);
}

export function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : 'Произошла ошибка';
}