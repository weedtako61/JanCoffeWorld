'use client';

import { useEffect, useState } from 'react';

const KEY = 'jcw-cookie-consent-v1';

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
  const [visible, setVisible] = useState(false);
  useEffect(() => {
    const value = localStorage.getItem(KEY);
    setVisible(!value);
    if (value === 'accepted') enableMetrics();
  }, []);
  function choose(value: 'accepted' | 'necessary') {
    localStorage.setItem(KEY, value);
    setVisible(false);
    if (value === 'accepted') enableMetrics();
  }
  if (!visible) return null;
  return <aside className="cookie-banner" aria-label="Настройки cookie">
    <div><strong>Мы используем cookie</strong><p>Необходимые cookie обеспечивают работу сайта. Аналитика включается только после согласия. Подробнее — в <a href="/dokumenty/cookies">политике cookie</a>.</p></div>
    <div className="cookie-actions"><button className="button button--primary button--small" onClick={() => choose('accepted')}>Принять</button><button className="button button--quiet button--small" onClick={() => choose('necessary')}>Только необходимые</button></div>
  </aside>;
}
