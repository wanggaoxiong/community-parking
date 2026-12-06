/* Community Parking Lightweight Offline-Resilient Service Worker (v3)
 * - Stale-While-Revalidate for shell static assets & multi-scene SVG brand marks
 * - Bounded 4.2s Network-First + Last-Known-Snapshot fallback for live status & visitor pass APIs
 */
const SHELL_CACHE = "cp-shell-v13";
const DATA_SNAPSHOT_CACHE = "cp-snapshot-v13";
const SHELL_URLS = [
  "/",
  "/tokens.css",
  "/manifest.webmanifest",
  "/icon-192.png",
  "/brand/canopy-stall-radar.svg",
  "/brand/sonic-carplay-wave.svg",
  "/brand/vip-shield-pass.svg",
  "/brand/express-arrow-pin.svg",
  "/brand/steward-patrol-shield.svg",
  "/brand/omni-park-loop.svg",
];

function fetchBounded(req, ms) {
  if (typeof AbortController === "undefined") return fetch(req);
  const ctrl = new AbortController();
  const tid = setTimeout(() => {
    try {
      ctrl.abort();
    } catch (_) {}
  }, ms);
  return fetch(req, { signal: ctrl.signal }).finally(() => clearTimeout(tid));
}

self.addEventListener("install", (event) => {
  self.skipWaiting();
  event.waitUntil(
    caches.open(SHELL_CACHE).then((cache) => cache.addAll(SHELL_URLS)).catch(() => {})
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) =>
        Promise.all(
          keys
            .filter((k) => k !== SHELL_CACHE && k !== DATA_SNAPSHOT_CACHE)
            .map((k) => caches.delete(k))
        )
      )
      .then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (event) => {
  const req = event.request;
  if (req.method !== "GET") return;
  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;

  // Live overview / brief / visitor invite read-only endpoints: Bounded Network-First -> Offline Snapshot Fallback
  if (
    url.pathname.endsWith("/api/mobile/overview") ||
    url.pathname.endsWith("/api/voice/brief") ||
    url.pathname.endsWith("/api/voice/status") ||
    url.pathname.endsWith("/api/visitor/invite") ||
    url.pathname.endsWith("/api/visitor/wayfinding")
  ) {
    event.respondWith(
      fetchBounded(req, 4200)
        .then((resp) => {
          if (resp && resp.ok) {
            const clone = resp.clone();
            caches.open(DATA_SNAPSHOT_CACHE).then((c) => c.put(req, clone)).catch(() => {});
          }
          return resp;
        })
        .catch(async () => {
          const cached = await caches.open(DATA_SNAPSHOT_CACHE).then((c) => c.match(req));
          if (cached) {
            const headers = new Headers(cached.headers);
            headers.set("X-Parking-Offline-Snapshot", "1");
            return new Response(cached.body, {
              status: cached.status,
              statusText: cached.statusText,
              headers,
            });
          }
          throw new Error("offline_and_no_snapshot");
        })
    );
    return;
  }

  // Never cache sw.js itself inside SW
  if (url.pathname.endsWith("/sw.js") || url.pathname.startsWith("/api/")) {
    return;
  }

  // Static shell assets: Network-First for HTML, Stale-While-Revalidate for CSS/JS/Icons
  if (req.mode === "navigate" || url.pathname.endsWith(".html") || url.pathname === "/") {
    event.respondWith(
      fetch(req)
        .then((resp) => {
          if (resp && resp.ok) {
            const clone = resp.clone();
            caches.open(SHELL_CACHE).then((c) => c.put(req, clone)).catch(() => {});
          }
          return resp;
        })
        .catch(() => caches.open(SHELL_CACHE).then((c) => c.match(req) || c.match("/")))
    );
    return;
  }

  event.respondWith(
    caches.open(SHELL_CACHE).then(async (cache) => {
      const cached = await cache.match(req);
      const netFetch = fetch(req)
        .then((resp) => {
          if (resp && resp.ok) cache.put(req, resp.clone());
          return resp;
        })
        .catch(() => cached);
      return cached || netFetch;
    })
  );
});
