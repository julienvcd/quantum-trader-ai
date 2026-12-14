// Service worker minimal : l'app s'ouvre même hors connexion avec les dernières données vues.
const C = "robot-v1";
self.addEventListener("install", e => e.waitUntil(caches.open(C).then(c => c.addAll(["./", "index.html", "manifest.webmanifest", "icone.svg"])).then(() => self.skipWaiting())));
self.addEventListener("activate", e => e.waitUntil(self.clients.claim()));
self.addEventListener("fetch", e => {
  if (e.request.method !== "GET") return;
  // réseau d'abord (données fraîches), cache en secours
  e.respondWith(fetch(e.request).then(r => { const k = r.clone(); caches.open(C).then(c => c.put(e.request.url.split("?")[0], k)); return r; })
    .catch(() => caches.match(e.request.url.split("?")[0])));
});
