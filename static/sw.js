const version = "nutritrack-shell-8.0.0";
const base = [
  "/",
  "/static/icons.js",
  "/static/chart.js",
  "/static/ocr/tesseract.min.js",
  "/static/manifest.webmanifest",
  "/static/icon192.png",
  "/static/icon512.png",
  "/static/jakarta.woff2",
  "/static/fraunces-italic.woff2",
  "/static/hero.webp",
  "/static/meals.webp",
  "/static/bowl.webp",
];
for (const name of [
  "welcome",
  "companion",
  "studio8",
  "app",
  "dashboard",
  "planner",
  "forms",
  "scanner",
  "kitchen",
  "quick",
  "device",
  "plate",
  "lab",
])
  base.push("/static/" + name + ".js?v=81");
for (const name of ["welcome", "studio8", "studio", "theme", "kitchen", "plus"])
  base.push("/static/" + name + ".css?v=81");
self.addEventListener("install", (e) =>
  e.waitUntil(
    caches
      .open(version)
      .then((c) =>
        c.addAll(base.map((url) => new Request(url, { cache: "reload" }))),
      )
      .then(() => self.skipWaiting()),
  ),
);
self.addEventListener("activate", (e) =>
  e.waitUntil(
    caches
      .keys()
      .then((keys) =>
        Promise.all(
          keys
            .filter((k) => k.startsWith("nutritrack-shell-") && k !== version)
            .map((k) => caches.delete(k)),
        ),
      )
      .then(() => self.clients.claim()),
  ),
);
self.addEventListener("fetch", (e) => {
  const url = new URL(e.request.url);
  if (
    e.request.method === "GET" &&
    url.origin === location.origin &&
    base.includes(url.pathname + url.search)
  ) {
    e.respondWith(
      caches
        .open(version)
        .then(
          async (cache) => (await cache.match(e.request)) || fetch(e.request),
        ),
    );
  }
});
