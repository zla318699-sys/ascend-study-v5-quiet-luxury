/// <reference lib="webworker" />
import { clientsClaim } from "workbox-core";
import { cleanupOutdatedCaches, createHandlerBoundToURL, precacheAndRoute } from "workbox-precaching";
import { NavigationRoute, registerRoute } from "workbox-routing";
import { CacheFirst } from "workbox-strategies";

declare const self: ServiceWorkerGlobalScope;

// The shell opens without a network. What a learner reads or writes is never kept here: /api is not touched at all.
cleanupOutdatedCaches();
precacheAndRoute(self.__WB_MANIFEST);
registerRoute(new NavigationRoute(createHandlerBoundToURL("/index.html"), { denylist: [/^\/api\//, /\.\w+$/] }));

// Versioned pictures and code chunks carry nothing personal and never change under the same name.
registerRoute(
  ({ url, sameOrigin }) => sameOrigin && (url.pathname.startsWith("/art/v1/") || url.pathname.startsWith("/assets/")),
  new CacheFirst({ cacheName: "ascend-static-v1" }),
);

self.addEventListener("message", (event) => {
  if ((event.data as { type?: string } | null)?.type === "SKIP_WAITING") void self.skipWaiting();
});
clientsClaim();
