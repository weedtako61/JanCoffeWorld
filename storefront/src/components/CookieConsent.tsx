'use client';

import { useEffect, useSyncExternalStore } from 'react';
import Link from 'next/link';

const KEY = 'jcw-cookie-consent-v1';
const EVENT = 'jcw-cookie-choice';

function subscribe(callback: () => void) {
  window.addEventListener('storage', callback);
  window.addEventListener(EVENT, callback);
  return () => {
    window.removeEventListener('storage', callback);
    window.removeEventListener(EVENT, callback);
  };
}
function getSnapshot() { return localStorage.getItem(KEY) || 'unanswered'; }
function getServerSnapshot() { return 'unanswered'; }

function enableMetrics() {
  const id = process.env.NEXT_PUBLIC_YANDEX_METRIKA_ID;
  if (!id || document.getElementById('jcw-metrika')) return;
  const script = document.createElement('script');
  script.id = 'jcw-metrika';
  script.async = true;
  script.src = 'https://mc.yandex.ru/metrika/tag.js';
  script.onload = () => {
    const target = window as Window & { ym?: (...args: unknown[]) => void };
    target.ym?.(Number(id), 'init', { clickmap: true, trackLinks: true, accurateTrackBounce: true, webvisor: false });
  };
  document.head.appendChild(script);
}

export default function CookieConsent() {
  const choice = useSyncExternalStore(subscribe, getSnapshot, getServerSnapshot);
  useEffect(() => { if (choice === 'accepted') enableMetrics(); }, [choice]);
  if (choice !== 'unanswered') return null;

  function choose(value: 'accepted' | 'necessary') {
    localStorage.setItem(KEY, value);
    window.dispatchEvent(new Event(EVENT));
  }

  return <aside className="cookie-banner" aria-label="Настройки cookie">
    <div><strong>Мы используем cookie</strong><p>Необходимые cookie обеспечивают работу сайта. Аналитика включается только после согласия. Подробнее — в <Link href="/dokumenty/cookies">политике cookie</Link>.</p></div>
    <div className="cookie-actions"><button className="button button--primary button--small" onClick={() => choose('accepted')}>Принять</button><button className="button button--quiet button--small" onClick={() => choose('necessary')}>Только необходимые</button></div>
  </aside>;
}
