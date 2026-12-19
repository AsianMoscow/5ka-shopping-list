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
    const findDeviceId = () => {
      for (const storage of [localStorage, sessionStorage]) {
        for (let i = 0; i < storage.length; i++) {
          const key = storage.key(i)
          if (/device/i.test(key)) {
            const value = (storage.getItem(key) || '').trim().replace(/^"|"$/g, '')
            if (value.length >= 6) return value
          }
        }
      }
      const match = document.cookie.match(/device[_-]?id=([^;]+)/i)
      if (match) return decodeURIComponent(match[1])
      return 'web-' + (crypto.randomUUID ? crypto.randomUUID() : Date.now().toString(36) + Math.random().toString(36).slice(2))
    }
    const headers = {
      Accept: 'application/json, text/plain, */*',
      'X-Platform': 'web',
      'X-App-Version': '8.45.0',
      'X-Device-Id': findDeviceId(),
      'X-Can-Receive-Push': 'true',
      format: 'json',
    }
    const API_BASES = ['https://5d.5ka.ru/api', location.origin + '/api']
    let activeBase = ''
    const parseJson = async (base, path) => {
      const response = await fetch(base + path, {credentials: 'include', headers})
      if (!response.ok) {
        const error = new Error('HTTP ' + response.status)
        error.status = response.status
        throw error
      }
      const text = await response.text()
      if (!text.trim().startsWith('{') && !text.trim().startsWith('[')) throw new Error('Ответ не JSON')
      return JSON.parse(text)
    }
    const apiGet = async path => {
      const bases = activeBase ? [activeBase] : API_BASES
      let lastError = null
      for (const base of bases) {
        for (let attempt = 1; attempt <= 3; attempt++) {
          try {
            const data = await parseJson(base, path)
            activeBase = base
            return data
          } catch (error) {
            lastError = error
            const status = error && error.status
            if (status === 404) break
            if (attempt < 3) {
              const pause = status === 403 || status === 429 ? 2000 * attempt : 1200 * attempt
              await sleep(pause)
            }
          }
        }
        if (activeBase) break
      }
      const status = lastError && lastError.status
      const hint = status === 403 ? ' (403: сессия или лимит запросов; попробуйте обновить страницу 5ka.ru и запустить снова)' : ''
      throw new Error((lastError && lastError.message ? lastError.message : 'API недоступен') + hint)
    }
    const readPageCatalog = () => {
      let data = null
      const node = document.getElementById('__NEXT_DATA__')
      if (node) {
        try { data = JSON.parse(node.textContent) } catch (e) {}
      }
      if (!data) {
        const match = document.documentElement.innerHTML.match(/<script id="__NEXT_DATA__"[^>]*>([\s\S]*?)<\/script>/)
        if (match) {
          try { data = JSON.parse(match[1]) } catch (e) {}
        }
      }
      const props = data && data.props && data.props.pageProps && data.props.pageProps.props || {}
      let catalog = {}
      let mode = 'delivery'
      try { catalog = JSON.parse(props.catalogStore || '{}') } catch (e) {}
      try { mode = JSON.parse(props.catalogModeStore || '{}').mode || 'delivery' } catch (e) {}
      const categories = []
      const seen = new Set()
      const add = (id, name) => {
        if (id != null && name && !seen.has(String(id))) {
          seen.add(String(id))
          categories.push({id: String(id), name: String(name)})
        }
      }
      for (const section of catalog._sections || []) {
        const children = Array.isArray(section.categories) ? section.categories : []
        if (children.length) {
          for (const child of children) add(child.id, child.name || section.name)
        } else {
          add(section.id, section.name)
        }
      }
      return {storeId: catalog.storeId ? String(catalog.storeId) : '', mode, categories}
    }
    const findStoreFallback = () => {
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
    const page = readPageCatalog()
    const store = page.storeId || findStoreFallback()
    if (!store) return fail('Код магазина не найден. Откройте https://5ka.ru/catalog/, выберите магазин и повторите.')
    const mode = page.mode || 'delivery'
    log('Магазин:', store, 'Режим:', mode)
    let categories = page.categories
    if (categories.length) log('Категорий со страницы:', categories.length)
    if (!categories.length) {
      const categoriesPayload = await apiGet(`/catalog/v3/stores/${encodeURIComponent(store)}/categories?mode=${encodeURIComponent(mode)}&include_subcategories=1&include_restrict=true`)
      categories = flattenCategories(listFrom(categoriesPayload))
    }
    if (!categories.length) return fail('Категории не найдены.')
    log('Категорий:', categories.length)
    const products = new Map()
    let skipped = 0
    for (let c = 0; c < categories.length; c++) {
      const category = categories[c]
      let offset = 0
      try {
        while (offset < 10000) {
          const payload = await apiGet(`/catalog/v2/stores/${encodeURIComponent(store)}/categories/${encodeURIComponent(category.id)}/products?mode=${encodeURIComponent(mode)}&include_restrict=true&limit=499&offset=${offset}`)
          const items = listFrom(payload)
          for (const raw of items) {
            const id = raw && (raw.id ?? raw.plu ?? raw.code)
            const name = raw && raw.name
            if (id == null || !name) continue
            const key = String(id)
            if (!products.has(key)) products.set(key, {id: key, name: String(name).trim(), category: category.name, url: imageUrl(raw)})
          }
          offset += 499
          if (items.length < 499) break
          await sleep(300)
        }
      } catch (error) {
        skipped++
        log(`Категория «${category.name}» пропущена: ${error.message}`)
        await sleep(1500)
      }
      if (c % 5 === 0 || c === categories.length - 1) log(`Категории: ${c + 1} из ${categories.length}, товаров: ${products.size}`)
      await sleep(150)
    }
    const all = [...products.values()]
    if (!all.length) return fail('Товары не найдены. Обновите страницу 5ka.ru и попробуйте снова.')
    if (skipped) log('Пропущено категорий:', skipped)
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
      let sent = false
      let lastError = null
      for (let attempt = 1; attempt <= 3 && !sent; attempt++) {
        try {
          const response = await fetch(APP + '/api/catalog/import', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({sync, reset: start === 0, complete: start + batchSize >= all.length, products: batch}),
          })
          if (!response.ok) throw new Error('HTTP ' + response.status)
          sent = true
        } catch (error) {
          lastError = error
          if (attempt < 3) await sleep(1500 * attempt)
        }
      }
      if (!sent) throw new Error('Сервер не принял партию товаров: ' + (lastError && lastError.message ? lastError.message : 'ошибка'))
      log(`Загружено: ${Math.min(start + batchSize, all.length)} из ${all.length}`)
    }
    log('Готово! Товаров загружено:', all.length)
    alert('Готово! Каталог загружен: ' + all.length + ' товаров. Вернитесь в приложение и нажмите «Проверить обновление».')
  } catch (error) {
    fail(error && error.message ? error.message : String(error))
  }
})()
