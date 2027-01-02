const APP_VER = "13.10.3";
const CACHE_NAME = "lifeledger-shell-" + APP_VER;
const APP_SHELL = [
  "/",
  "/manifest.webmanifest",
  `/styles.css?v=${APP_VER}`,
  `/device_key_store.js?v=${APP_VER}`,
  `/vault_crypto.js?v=${APP_VER}`,
  `/sync_crypto.js?v=${APP_VER}`,
  `/mail_crypto.js?v=${APP_VER}`,
  `/feature_wizards.js?v=${APP_VER}`,
  `/about_catalog.js?v=${APP_VER}`,
  `/med_catalog.js?v=${APP_VER}`,
  `/supplement_catalog.js?v=${APP_VER}`,
  `/saved_suggestions.js?v=${APP_VER}`,
  `/sync_merge.js?v=${APP_VER}`,
  `/community.js?v=${APP_VER}`,
  `/search_catalog.js?v=${APP_VER}`,
  `/search_rank.js?v=${APP_VER}`,
  `/shortcut_ingest.js?v=${APP_VER}`,
  `/shortcuts_guides.js?v=${APP_VER}`,
  `/shortcuts_hub_desktop.js?v=${APP_VER}`,
  `/syllabus_parser.js?v=${APP_VER}`,
  `/school_grades.js?v=${APP_VER}`,
  `/school_degree.js?v=${APP_VER}`,
  `/school_study.js?v=${APP_VER}`,
  `/school_wizard.js?v=${APP_VER}`,
  `/bug_reporter.js?v=${APP_VER}`,
  `/global_search.js?v=${APP_VER}`,
  `/universal_filter.js?v=${APP_VER}`,
  `/detector_text.js?v=${APP_VER}`,
  `/effort.js?v=${APP_VER}`,
  `/trends.js?v=${APP_VER}`,
  `/quick_add.js?v=${APP_VER}`,
  `/mail_help.js?v=${APP_VER}`,
  `/smart_detectors.js?v=${APP_VER}`,
  `/cycle_tracker.js?v=${APP_VER}`,
  `/diet_tracker.js?v=${APP_VER}`,
  `/supplements.js?v=${APP_VER}`,
  `/file_cabinet.js?v=${APP_VER}`,
  `/workout_plans.js?v=${APP_VER}`,
  `/financial_plans_calc.js?v=${APP_VER}`,
  `/plan_roadmap.js?v=${APP_VER}`,
  `/financial_plans.js?v=${APP_VER}`,
  `/dg_map_picker.js?v=${APP_VER}`,
  `/dg_round_app.js?v=${APP_VER}`,
  `/dg_flight_helper.js?v=${APP_VER}`,
  `/wrapped.js?v=${APP_VER}`,
  `/dev_plans.js?v=${APP_VER}`,
  `/server_admin.js?v=${APP_VER}`,
  `/charts.js?v=${APP_VER}`,
  `/views.js?v=${APP_VER}`,
  `/app.js?v=${APP_VER}`,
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
