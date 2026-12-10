// Offline-Zwischenspeicher: erst Netz (aktuelle Daten), sonst letzter Stand
const C = 'briefing-v1';
const DATEIEN = ['./', 'index.html', 'manifest.webmanifest', 'icon.png'];
self.addEventListener('install', e => { e.waitUntil(caches.open(C).then(c => c.addAll(DATEIEN))); self.skipWaiting(); });
self.addEventListener('activate', e => e.waitUntil(
  caches.keys().then(ks => Promise.all(ks.filter(k => k !== C).map(k => caches.delete(k)))).then(() => self.clients.claim())));
self.addEventListener('fetch', e => {
  if (e.request.method !== 'GET' || !e.request.url.startsWith(self.location.origin)) return;
  const url = new URL(e.request.url); url.search = '';
  const schluessel = url.toString();
  e.respondWith(fetch(e.request).then(r => {
    if (r.ok) { const k = r.clone(); caches.open(C).then(c => c.put(schluessel, k)); }
    return r;
  }).catch(() => caches.match(schluessel).then(r => r || caches.match('index.html'))));
});
