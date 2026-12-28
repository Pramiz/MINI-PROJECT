const version='revamp-shell-1'
self.addEventListener('install',e=>e.waitUntil(caches.open(version).then(c=>c.addAll(['/','/app.js','/style.css','/icon.svg','/manifest.webmanifest']))))
self.addEventListener('fetch',e=>{
 const url=new URL(e.request.url)
 if(url.origin!==location.origin||!['/','/app.js','/style.css','/icon.svg','/manifest.webmanifest'].includes(url.pathname))return
 e.respondWith(fetch(e.request).catch(()=>caches.match(e.request)))
})
