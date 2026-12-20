importScripts('/version.js')
const version = 'shopping-' + self.APP_VERSION
const food = '1f345 1f952 1f34c 1f95b 1f9c0 1f35e 1f357 1f34e 1f95a 1f35a 1f966 1f36b 1f9fc 1f9f4 1f4e6 2615 1f4a7 1f41f 1f9c3'
const files = ['/','/index.html','/style.css','/version.js','/app.js','/manrope.woff2','/bag.svg','/ozon.svg','/kb.svg','/magnit.svg','/magnit-cosmetics.svg','/wildberries.svg','/pyaterochka.svg','/pharmacy.svg','/ruble.png','/manifest.webmanifest','/192.png','/512.png',
  ...`${food} 1f35d 1f950 1f954 1f955 1f969 1f96c 1f9c8`.split(' ').map(code=>`/food/${code}.svg`)]
self.addEventListener('install',event=>{
  event.waitUntil(caches.open(version)
    .then(cache=>Promise.all(files.map(file=>fetch(file,{cache:'reload'}).then(response=>{
      if(!response.ok) throw Error(response.status)
      return cache.put(file,response)
    }))))
    .then(()=>self.skipWaiting()))
})
self.addEventListener('activate',event=>{
  event.waitUntil(caches.keys().then(keys=>Promise.all(keys.filter(k=>k.startsWith('shopping-')&&k!==version).map(k=>caches.delete(k)))).then(()=>self.clients.claim()))
})
self.addEventListener('fetch',event=>{
  const url = new URL(event.request.url)
  if(event.request.method==='GET' && url.origin===location.origin && files.includes(url.pathname)){
    event.respondWith(fetch(event.request,{cache:'no-store'}).then(response=>{
      if(response.ok){
        const copy = response.clone()
        caches.open(version).then(cache=>cache.put(url.pathname,copy))
      }
      return response
    }).catch(()=>caches.match(url.pathname).then(hit=>hit || Response.error())))
  }
})
self.addEventListener('push',event=>{
  let data = {}
  try { data = event.data ? event.data.json() : {} } catch {}
  event.waitUntil(self.registration.showNotification(data.title || 'Мои покупки',{
    body: data.body || 'Список изменился',
    icon: '/192.png',
    badge: '/192.png',
    tag: data.tag || 'shopping',
    data: {url: data.url || '/#/lists'}
  }))
})
self.addEventListener('notificationclick',event=>{
  event.notification.close()
  const target = new URL((event.notification.data && event.notification.data.url) || '/#/lists',self.location.origin).href
  event.waitUntil((async()=>{
    const windows = await self.clients.matchAll({type:'window',includeUncontrolled:true})
    for (const client of windows){
      if (new URL(client.url).origin === self.location.origin){
        await client.focus()
        if ('navigate' in client) await client.navigate(target).catch(()=>{})
        return
      }
    }
    if (self.clients.openWindow) await self.clients.openWindow(target)
  })())
})
