const CACHE = "dep-v2-41974ba860";
const PRECACHE = [
  "./",
  "./index.html",
  "./manifest.webmanifest",
  "./icons/icon.svg",
  "./icons/icon-192.png",
  "./icons/icon-512.png",
  "./issues/2026-11-28-AI替你砍价.html",
  "./issues/2026-11-29-不用颜料的漆.html",
  "./issues/2026-11-30-为什么要把石头带回家.html",
  "./issues/2026-12-01-耳朵不是一架钢琴.html",
  "./issues/2026-12-04-活到一百岁的村子.html",
  "./issues/2026-12-05-葛根能让人少喝酒吗.html",
  "./issues/2026-12-06-用脑子打游戏.html",
  "./issues/2026-12-07-AI玩具正在退场.html",
  "./issues/2026-12-08-生酮饮食的瘦身假象.html",
  "./issues/2026-12-09-翻盖机治得了手机瘾吗.html",
  "./issues/2026-12-10-等了六十年的新蛇.html",
  "./issues/2026-12-11-今年最好的菜谱书.html",
  "./issues/2026-12-12-月亮的引力在拨你的生物钟.html",
  "./issues/2026-12-13-把面包埋进土里.html",
  "./issues/2026-12-14-没有GPS也认得路.html",
  "./issues/2026-12-15-宇宙射线替土地称水.html",
  "./issues/2026-12-16-当AI遇见苏格拉底.html",
  "./issues/2026-12-17-苹果也救不了健康年龄.html",
  "./issues/2026-12-18-冥想能进医保吗.html",
  "./issues/2026-12-19-欧式冬天来了.html",
  "./issues/2026-12-20-基因疗法改写罕见脑病.html",
  "./issues/2026-12-21-母爱藏在哪里.html",
  "./issues/2026-12-22-大脑知道自己何时听偏.html",
  "./issues/2026-12-23-圣诞树也会让人生病吗.html",
  "./issues/2026-12-24-小鱼救援队.html",
  "./issues/2026-12-25-祖母越来越晚.html",
  "./issues/2026-12-26-孩子为什么爱冒险.html",
  "./issues/2026-12-27-灰浆里的血.html",
  "./issues/2026-12-28-肠道里的黑匣子.html",
  "./issues/2026-12-29-长寿药还在半路.html",
  "./issues/2026-12-30-蚂蚁死后还抓十个月.html",
  "./issues/2026-12-31-你一坚持AI就改口.html",
  "./issues/2027-01-01-新年决心真有用吗.html",
  "./issues/2027-01-02-健康指南一周挑战.html"
];

self.addEventListener("install", (e) => {
  e.waitUntil(caches.open(CACHE).then((c) => c.addAll(PRECACHE)).then(() => self.skipWaiting()));
});
self.addEventListener("activate", (e) => {
  e.waitUntil(caches.keys().then((keys) =>
    Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k)))
  ).then(() => self.clients.claim()));
});
self.addEventListener("fetch", (e) => {
  if (e.request.method !== "GET") return;
  const url = new URL(e.request.url);
  if (url.origin !== self.location.origin) return;

  const isHtmlOrFeed =
    e.request.mode === "navigate" ||
    url.pathname.endsWith(".html") ||
    url.pathname.endsWith("/") ||
    url.pathname.endsWith("/site.json");

  if (isHtmlOrFeed) {
    // Network-First: always show today's latest issue when online; fall back to cache offline.
    e.respondWith(
      fetch(e.request, { cache: "no-cache" })
        .then((resp) => {
          if (resp && resp.ok) {
            const copy = resp.clone();
            caches.open(CACHE).then((c) => c.put(e.request, copy));
          }
          return resp;
        })
        .catch(() => caches.match(e.request))
    );
    return;
  }

  // Cache-First with background refresh for static assets (icons, manifest).
  e.respondWith(caches.match(e.request).then((cached) => {
    const net = fetch(e.request).then((resp) => {
      if (resp && resp.ok) {
        const copy = resp.clone();
        caches.open(CACHE).then((c) => c.put(e.request, copy));
      }
      return resp;
    }).catch(() => cached);
    return cached || net;
  }));
});
