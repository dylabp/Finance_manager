const CACHE_NAME = "lifeledger-shell-v101";
const APP_SHELL = [
  "/",
  "/manifest.webmanifest",
  "/styles.css?v=6.16.0",
  "/device_key_store.js?v=6.16.0",
  "/vault_crypto.js?v=6.16.0",
  "/sync_crypto.js?v=6.16.0",
  "/mail_crypto.js?v=6.16.0",
  "/feature_wizards.js?v=6.16.0",
  "/about_catalog.js?v=6.16.0",
  "/charts.js?v=6.16.0",
  "/views.js?v=6.16.0",
  "/app.js?v=6.16.0",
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
