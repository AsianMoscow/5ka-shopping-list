(async () => {
  const APP = '__APP_ORIGIN__'
  const log = (...args) => console.log('[Каталог 5ka]', ...args)
  const fail = message => {
    console.error('[Каталог 5ka]', message)
    alert('Сбор каталога: ' + message)
  }
  try {
    if (!/^https:\/\/(www\.)?5ka\.ru\//.test(location.href)) {
      return fail('Откройте https://5ka.ru/catalog/ в браузере и запустите код там.')
    }
    const sleep = ms => new Promise(resolve => setTimeout(resolve, ms))
    const API_BASES = ['https://5d.5ka.ru/api', location.origin + '/api']
    const apiGet = async path => {
      for (const base of API_BASES) {
        try {
          const response = await fetch(base + path, {credentials: 'include', headers: {Accept: 'application/json'}})
          if (!response.ok) continue
          const text = await response.text()
          if (!text.trim().startsWith('{') && !text.trim().startsWith('[')) continue
          return JSON.parse(text)
        } catch (e) {}
      }
      throw new Error('API каталога 5ka недоступен. Убедитесь, что страница 5ka.ru открыта и магазин выбран.')
    }
    const findStore = () => {
      const chunks = [location.href, document.cookie]
      for (const storage of [localStorage, sessionStorage]) {
        for (let i = 0; i < storage.length; i++) {
          const key = storage.key(i)
          if (/store|sap/i.test(key)) chunks.push(storage.getItem(key))
        }
      }
      chunks.push(document.documentElement.innerHTML.slice(0, 300000))
      const text = chunks.join(' ')
      const patterns = [
        /"sap_?code"\s*:\s*"([A-Za-z0-9_-]{3,10})"/,
        /"store_?(?:id|code)"\s*:\s*"([A-Za-z0-9_-]{3,10})"/,
        /sap_code["']?\s*[:=]\s*["']?([A-Za-z0-9_-]{3,10})/,
        /["']store["']\s*[:=]\s*["']([A-Za-z0-9_-]{3,10})["']/,
      ]
      for (const pattern of patterns) {
        const match = text.match(pattern)
        if (match) return match[1]
      }
      return (prompt('Введите код магазина 5ka (например, S105):') || '').trim()
    }
    const listFrom = payload => {
      if (Array.isArray(payload)) return payload
      if (!payload || typeof payload !== 'object') return []
      for (const key of ['categories', 'products', 'items', 'data', 'results', 'list']) {
        if (Array.isArray(payload[key])) return payload[key]
      }
      if (payload.data && Array.isArray(payload.data.products)) return payload.data.products
      if (payload.data && Array.isArray(payload.data.items)) return payload.data.items
      return []
    }
    const flattenCategories = (items, out = [], seen = new Set()) => {
      for (const item of items || []) {
        if (!item || typeof item !== 'object') continue
        const id = item.id ?? item.category_id ?? item.code
        const name = item.name ?? item.title
        if (id != null && name && !seen.has(String(id))) {
          seen.add(String(id))
          out.push({id: String(id), name: String(name)})
        }
        const subs = item.subcategories || item.categories || item.children
        if (Array.isArray(subs)) flattenCategories(subs, out, seen)
      }
      return out
    }
    const imageUrl = product => {
      const links = product.image_links || (product.media && product.media.image_links) || {}
      const candidates = []
      const add = value => {
        if (typeof value === 'string') candidates.push(value)
        else if (Array.isArray(value)) value.forEach(add)
        else if (value && typeof value.url === 'string') candidates.push(value.url)
      }
      add(links.normal)
      add(links.small)
      add(product.images)
      add(product.gallery)
      add(product.image)
      const found = candidates.find(url => /^https?:\/\//.test(url) || url.startsWith('/'))
      if (!found) return ''
      return found.startsWith('/') ? location.origin + found : found
    }
    const toDataURL = blob => new Promise((resolve, reject) => {
      const reader = new FileReader()
      reader.onload = () => resolve(String(reader.result))
      reader.onerror = reject
      reader.readAsDataURL(blob)
    })
    const store = findStore()
    if (!store) return fail('Код магазина не найден. Выберите магазин на 5ka.ru и повторите.')
    log('Магазин:', store)
    const categoriesPayload = await apiGet(`/catalog/v2/stores/${encodeURIComponent(store)}/categories?mode=store&include_restrict=true&include_subcategories=1`)
    const categories = flattenCategories(listFrom(categoriesPayload))
    if (!categories.length) return fail('Категории не найдены.')
    log('Категорий:', categories.length)
    const products = new Map()
    for (let c = 0; c < categories.length; c++) {
      const category = categories[c]
      let offset = 0
      while (offset < 10000) {
        const payload = await apiGet(`/catalog/v2/stores/${encodeURIComponent(store)}/categories/${encodeURIComponent(category.id)}/products?mode=store&include_restrict=true&limit=100&offset=${offset}`)
        const items = listFrom(payload)
        for (const raw of items) {
          const id = raw && (raw.id ?? raw.plu ?? raw.code)
          const name = raw && raw.name
          if (id == null || !name) continue
          const key = String(id)
          if (!products.has(key)) products.set(key, {id: key, name: String(name).trim(), category: category.name, url: imageUrl(raw)})
        }
        offset += 100
        if (items.length < 100) break
        await sleep(120)
      }
      if (c % 5 === 0 || c === categories.length - 1) log(`Категории: ${c + 1} из ${categories.length}, товаров: ${products.size}`)
      await sleep(120)
    }
    const all = [...products.values()]
    if (!all.length) return fail('Товары не найдены.')
    const sync = Date.now().toString(36) + Math.random().toString(36).slice(2, 10)
    const batchSize = 20
    for (let start = 0; start < all.length; start += batchSize) {
      const chunk = all.slice(start, start + batchSize)
      const batch = []
      for (const product of chunk) {
        let image_data = ''
        if (product.url) {
          try {
            const response = await fetch(product.url, {credentials: 'omit'})
            if (response.ok) {
              const blob = await response.blob()
              if (blob.size > 0 && blob.size <= 300000 && ['image/jpeg', 'image/png', 'image/webp'].includes(blob.type)) {
                image_data = await toDataURL(blob)
              }
            }
          } catch (e) {}
        }
        batch.push({id: product.id, name: product.name, category: product.category, image_data})
      }
      const response = await fetch(APP + '/api/catalog/import', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({sync, reset: start === 0, complete: start + batchSize >= all.length, products: batch}),
      })
      if (!response.ok) throw new Error('Сервер не принял партию товаров: ' + response.status)
      log(`Загружено: ${Math.min(start + batchSize, all.length)} из ${all.length}`)
    }
    log('Готово! Товаров загружено:', all.length)
    alert('Готово! Каталог загружен: ' + all.length + ' товаров. Вернитесь в приложение и нажмите «Проверить обновление».')
  } catch (error) {
    fail(error && error.message ? error.message : String(error))
  }
})()
