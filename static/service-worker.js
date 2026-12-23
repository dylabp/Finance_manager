const CACHE_NAME = "lifeledger-shell-v19";
const APP_SHELL = [
  "/",
  "/manifest.webmanifest",
  "/styles.css?v=3.0.2-alpha",
  "/vault_crypto.js?v=3.0.2-alpha",
  "/sync_crypto.js?v=3.0.2-alpha",
  "/mail_crypto.js?v=3.0.2-alpha",
  "/charts.js?v=3.0.2-alpha",
  "/views.js?v=3.0.2-alpha",
  "/app.js?v=3.0.2-alpha",
  "/apple-touch-icon.png",
];

self.addEventListener("install", (event) => {
  event.waitUntil(caches.open(CACHE_NAME).then((cache) => cache.addAll(APP_SHELL)));
  event.waitUntil(self.skipWaiting());
});

self.addEventListener("activate", (event) => {
  event.waitUntil(Promise.all([
    caches.keys().then((keys) =>
      Promise.all(keys.filter((key) => key.startsWith("lifeledger-shell-") && key !== CACHE_NAME)
        .map((key) => caches.delete(key)))
    ),
    self.clients.claim(),
  ]));
});

self.addEventListener("fetch", (event) => {
  const request = event.request;
  const url = new URL(request.url);
  if (request.method !== "GET" || url.origin !== self.location.origin || url.pathname.startsWith("/api/")) return;
  const appUrl = new URL("/", self.location.origin).href;

  if (request.mode === "navigate") {
    event.respondWith(
      fetch(request).then((response) => {
        if (response.ok) {
          const copy = response.clone();
          event.waitUntil(caches.open(CACHE_NAME).then((cache) => cache.put(appUrl, copy)));
        }
        return response;
      }).catch(async () => (await caches.match(appUrl)) || Response.error())
    );
    return;
  }

  event.respondWith(caches.match(request).then((cached) => cached || fetch(request)));
});
