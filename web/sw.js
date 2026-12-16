// Dani's service worker: the app opens at once from the phone's copy, even while
// Render wakes up. Only the page's own files and its fonts are kept here; /api
// (her data, the PIN) never passes through this cache.
//
// Stale-while-revalidate: answer from the copy, then ask the server in the
// background. When a file changed (a deploy), the page is told and offers
// "Ricarica", so an old version never stays around for long.

const CACHE = "dani-shell-v8";  // v8: lengths from the history (D2-147); v7: the cycle history (D2-147); v6: where the settings are kept; v5: the Salute charts (health.js, D2-139); v4: goal of the month, Salute cards, 3 priorities; v3: the sleep slider (D2-134); v2: icons.js (D2-137)
const SHELL = ["/", "/app.css", "/app.js", "/icons.js", "/calendar.js", "/health.js", "/icon.svg", "/manifest.json"];
const FONTS = ["https://fonts.googleapis.com", "https://fonts.gstatic.com"];

self.addEventListener("install", (event) => {
  event.waitUntil(caches.open(CACHE).then((cache) => cache.addAll(SHELL)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys()
      .then((names) => Promise.all(names.filter((name) => name !== CACHE).map((name) => caches.delete(name))))
      .then(() => self.clients.claim()));
});

function shellKey(request) {
  const url = new URL(request.url);
  if (url.origin !== self.location.origin) return null;
  if (request.mode === "navigate" && url.pathname === "/") return "/";
  return SHELL.includes(url.pathname) ? url.pathname : null;
}

const version = (response) => response && (response.headers.get("etag") || response.headers.get("last-modified"));

async function tellPages() {
  for (const client of await self.clients.matchAll({ type: "window" })) client.postMessage("dani-updated");
}

async function fromShell(key, event) {
  const cache = await caches.open(CACHE);
  const copy = await cache.match(key);
  const fresh = fetch(key, { cache: "no-cache" }).then(async (response) => {
    if (response.ok) {
      await cache.put(key, response.clone());
      if (copy && version(copy) !== version(response)) await tellPages();
    }
    return response;
  });
  if (copy) {
    event.waitUntil(fresh.catch(() => {}));  // offline or asleep: the copy is enough
    return copy;
  }
  return fresh;
}

async function fromFonts(request) {
  const cache = await caches.open(CACHE);
  const copy = await cache.match(request);
  if (copy) return copy;
  const response = await fetch(request);
  if (response.ok || response.type === "opaque") await cache.put(request, response.clone());
  return response;
}

self.addEventListener("fetch", (event) => {
  const request = event.request;
  if (request.method !== "GET") return;
  const key = shellKey(request);
  if (key) { event.respondWith(fromShell(key, event)); return; }
  if (FONTS.some((origin) => request.url.startsWith(origin + "/"))) event.respondWith(fromFonts(request));
});
