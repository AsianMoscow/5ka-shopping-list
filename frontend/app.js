'use strict'
const $ = id => document.getElementById(id)
const categories = [
  ['Овощи и фрукты','1f966','#e4f5d9',/помидор|томат|огур|банан|яблок|груш|капуст|броккол|морков|карто|перец|зелень|лук|чеснок|салат|авокад|ягод|лимон|мандарин|апельсин|гриб|св[её]кл|виноград|киви|кабач/],
  ['Молочные и яйца','1f95b','#e2f2ff',/молок|сыр|яйц|творог|йогурт|кефир|ряжен|сметан|сливк|масло слив|сливочное/],
  ['Хлеб и выпечка','1f35e','#fff0d6',/хлеб|булоч|лаваш|батон|багет|круассан/],
  ['Мясо и птица','1f357','#ffe8df',/куриц|курин|мяс|фарш|говяд|свин|индей|колбас|сосиск|ветчин|бекон/],
  ['Бакалея','1f35a','#fbefd8',/рис|греч|макарон|овсян|мука|соль|сахар|масло|спагетти|крупа|соус|майонез/],
  ['Напитки','1f9c3','#e1f4f4',/вода|воду|сок|чай|кофе|кола|лимонад|квас/],
  ['Сладости','1f36b','#fce4ec',/торт|шоколад|конфет|печень[ея]|морожен|вафл/],
  ['Бытовая химия','1f9fc','#e4edff',/порошок|средство|губк|чистящ|посуд/],
  ['Гигиена','1f9f4','#f3e8fc',/шампун|мыло|зубн|туалет|салфет|дезодорант|гель/],
  ['Рыба и морепродукты','1f41f','#e3f2ff',/рыб|лосос|форел|кревет|с[её]мг|тунец|треск|сел[её]д/],
  ['Прочее','1f4e6','#f3eee2',/.*/],
]
const defaults = {'Хлеб':'1f35e','Молоко':'1f95b','Яйца':'1f95a','Бананы':'1f34c','Сыр':'1f9c0','Яблоки':'1f34e','Огурцы':'1f952','Помидоры':'1f345','Вода':'1f4a7','Кофе':'2615'}
const units = ['шт','кг','г','л','мл','уп','связка']
const statuses = {planning:'Планирование',shopping:'Покупка',done:'Завершён'}
const icon = name => `<svg aria-hidden="true"><use href="#${name}"/></svg>`
const food = code => `<img alt="" src="/food/${code}.svg">`
const safe = str => str.replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('"','&quot;')
const uid = () => Array.from(crypto.getRandomValues(new Uint32Array(4))).join('-')
const newHash = () => crypto.randomUUID().replaceAll('-','').slice(0,16)
const amount = item => `${String(item.qty).replace('.',',')} ${item.unit}`
const classify = name => categories.findIndex(c => c[3].test(name.toLowerCase()))
const localTime = value => new Date(value).toLocaleString('ru-RU',{day:'numeric',month:'long',year:'numeric',hour:'2-digit',minute:'2-digit'})
const productIcons = [
  [/^сыр(а|у|ом|ы|ок|ки)?$/, '1f9c0'], [/^яй(ц|к)/,'1f95a'],
  [/^молок/,'1f95b'], [/^хлеб/,'1f35e'], [/^круассан/,'1f950'],
  [/^банан/,'1f34c'], [/^яблок/,'1f34e'], [/^огур/,'1f952'],
  [/^(помидор|томат)/,'1f345'], [/^морков/,'1f955'], [/^карто/,'1f954'],
  [/^броккол/,'1f966'], [/^(салат|зелень|капуст)/,'1f96c'],
  [/^(макарон|спагетти|паста$)/,'1f35d'], [/^рис(а|ом)?$/,'1f35a'],
  [/^масл[оа]$/,'1f9c8'], [/^(стейк|говяд|свин|мяс)/,'1f969'],
  [/^(куриц|курин|индей)/,'1f357'], [/^(рыб|лосос|форел|семг|тун[ец])/,'1f41f'],
  [/^вод[ауые]$/,'1f4a7'], [/^(кофе|чай$)/,'2615'], [/^сок(а|и)?$/,'1f9c3'],
  [/^шоколад/,'1f36b'], [/^губк/,'1f9fc'], [/^(шампун|гель)/,'1f9f4'],
  [/^(коробк|посылк)/,'1f4e6']
]
function productIcon(name, category=classify(name)){
  for (const word of name.toLowerCase().replaceAll('ё','е').split(/[^\p{L}]+/u)){
    const match = productIcons.find(([pattern])=>pattern.test(word))
    if (match) return match[1]
  }
  return categories[category][1]
}
const folded = new Set()
// Stable IDs stored in SQLite. Display unassigned items last.
const symbols = ['🛒','🛠️','🥬','🛍️','🥐','🧲','🧴','🍷','🐟','💊','🏪','🥩','🧀','☕','🐾','🌷','🎁','🏠','🚗','📦']
const initialPlaces = ['Строительный магазин','Рынок','Пятёрочка','Кафе-пекарня','Магнит','Магнит Косметик','КБ','Рыбный','Аптека']
  .map((name,i)=>({name,id:i+1,badge:symbols[i+1]}))
  .map(p=>p.id===3?{...p,badge:'pyaterochka'}:p.id===5?{...p,badge:'magnit'}:p.id===6?{...p,badge:'magnitcos'}:p.id===7?{...p,badge:'kb'}:p.id===9?{...p,badge:'pharmacy'}:p)
  .concat({name:'Прочее',id:10,badge:'📦'},{name:'Ozon',id:11,badge:'ozon'},{name:'Wildberries',id:12,badge:'wildberries'})
const logoBadges = {kb:'/kb.svg',magnit:'/magnit.svg',magnitcos:'/magnit-cosmetics.svg',wildberries:'/wildberries.svg',ozon:'/ozon.svg',pyaterochka:'/pyaterochka.svg',pharmacy:'/pharmacy.svg'}
const badgeHtml = badge => logoBadges[badge] ? `<img class="brand-mark" src="${logoBadges[badge]}" alt="">` : safe(badge)
const itemVisual = item => item.image && item.image.startsWith('/catalog-img/') ? `<img class="product-photo" src="${safe(item.image)}" alt="">` : food(productIcon(item.name,item.category))
const unassigned = {name:'Без магазина',id:0,badge:'🛒'}
let selectedStore = 0
let editingPlace
function renderPlaces(){
  const all = [unassigned,...places]
  if (!all.some(p=>p.id===selectedStore)) selectedStore = 0
  const previous = +$('store').value
  $('store').innerHTML = all.map(({name,id,badge})=>`<option value="${id}">${logoBadges[badge]?'':safe(badge)+' '}${safe(name)}</option>`).join('')
  $('store').value = all.some(p=>p.id===previous)?previous:0
  $('stores').innerHTML = all.map(({name,id,badge})=>`<button type="button" aria-pressed="${id===selectedStore}" data-store="${id}">${badgeHtml(badge)} ${safe(name)}</button>`).join('')
  $('placeList').innerHTML = places.map(({name,id,badge},i)=>`<div data-id="${id}">
    <button data-action="edit">${badgeHtml(badge)} ${safe(name)}</button>
    <button data-action="up" aria-label="Выше: ${safe(name)}" ${i?'':'disabled'}>↑</button>
    <button data-action="down" aria-label="Ниже: ${safe(name)}" ${i===places.length-1?'disabled':''}>↓</button>
  </div>`).join('')
}
function changePlace(action,place){
  const index = places.findIndex(p=>p.id===place.id)
  if (index<0 && action!=='create') return
  if (action==='create') places.push(place)
  else if (action==='rename') places[index]=place
  else if (action==='remove'){
    places.splice(index,1)
    for (const list of lists){
      if (list.status==='done') continue
      list.items = list.items.map(i=>i.store===place.id?{...i,store:0}:i)
      delete list.notes[place.id]
    }
    if (editingNote===place.id && $('note').open) $('note').close()
    folded.delete(0)
  } else {
    const next = index+(action==='up'?-1:1)
    if (!places[next]) return
    places.splice(next,0,...places.splice(index,1))
  }
  queue.push({id:uid(),resource:'store',action,store:place.id,name:place.name,badge:place.badge})
  save()
  renderPlaces()
  render()
  sync()
}
function openPlace(place){
  editingPlace = place
  $('placeTitle').textContent = place?'Изменить место':'Новое место'
  $('placeName').value = place?.name??''
  $('placeName').setCustomValidity('')
  const badge = place?.badge??'🏪'
  const known = symbols.includes(badge) || !!logoBadges[badge]
  $('placeBadge').value = known?badge:'custom'
  $('customBadge').value = known?'':badge
  showCustomBadge()
  $('deletePlace').hidden = !place
  $('place').showModal()
}
$('manage').onclick = ()=>{
  $('options').close()
  $('places').showModal()
}
$('placeBadge').innerHTML = '<option value="pyaterochka">Логотип Пятёрочка</option><option value="kb">Логотип КБ</option><option value="magnit">Логотип Магнит</option><option value="magnitcos">Логотип Магнит Косметик</option><option value="wildberries">Логотип Wildberries</option><option value="ozon">Логотип Ozon</option><option value="pharmacy">Зелёный крест со змеёй</option><option value="custom">Свой эмодзи…</option>'+symbols.map(s=>`<option>${s}</option>`).join('')
function showCustomBadge(){
  const custom = $('placeBadge').value==='custom'
  $('customBadgeField').hidden = !custom
  $('customBadge').disabled = !custom
  $('customBadge').setCustomValidity('')
}
$('placeBadge').onchange = ()=>{
  showCustomBadge()
  if (!$('customBadge').disabled) $('customBadge').focus()
}
$('customBadge').oninput = ()=>$('customBadge').setCustomValidity('')
function isEmoji(text){
  if ([...text].length>12) return false
  return /^(?:\p{Regional_Indicator}{2}|[0-9#*]\uFE0F?\u20E3|\p{Extended_Pictographic}\uFE0F?\p{Emoji_Modifier}?(?:\u200D\p{Extended_Pictographic}\uFE0F?\p{Emoji_Modifier}?)*|🏴[\u{E0020}-\u{E007E}]+\u{E007F})$/u.test(text)
}
$('newPlace').onclick = ()=>openPlace(null)
$('placeList').onclick = e=>{
  const button = e.target.closest('button')
  if (!button) return
  const p = places.find(p=>p.id===+button.parentElement.dataset.id)
  if (button.dataset.action==='edit') openPlace(p)
  else changePlace(button.dataset.action,p)
}
$('placeName').oninput = ()=>$('placeName').setCustomValidity('')
$('placeForm').onsubmit = e=>{
  e.preventDefault()
  const field = $('placeName'), name = field.value.trim()
  if (!name || [unassigned,...places].some(p=>p.id!==editingPlace?.id && p.name.toLowerCase()===name.toLowerCase())){
    field.setCustomValidity(name?'Такое место уже есть':'Введите название')
    return field.reportValidity()
  }
  const custom = $('customBadge')
  const badge = custom.disabled ? $('placeBadge').value : custom.value.trim()
  if (!custom.disabled && !isEmoji(badge)){
    custom.setCustomValidity('Введите один эмодзи, например 🥨')
    return custom.reportValidity()
  }
  // Assign an ID locally so offline items can reference a new place immediately.
  const id = editingPlace?.id ?? parseInt(crypto.randomUUID().replaceAll('-','').slice(0,12),16)+10
  changePlace(editingPlace?'rename':'create',{id,name,badge})
  $('place').close()
}
$('deletePlace').onclick = ()=>{
  if (!confirm(`Удалить «${editingPlace.name}»? Товары перейдут в «Без магазина».`)) return
  changePlace('remove',editingPlace)
  $('place').close()
}
$('stores').onclick = event=>{
  const btn = event.target.closest('button')
  if (!btn) return
  selectedStore = +btn.dataset.store
  for (const chip of $('stores').children) chip.setAttribute('aria-pressed',chip===btn)
  btn.scrollIntoView({block:'nearest',inline:'nearest'})
}

let stored = {}
try { stored = JSON.parse(localStorage.getItem('basket-v2') || '{}') } catch {}
let lists = Array.isArray(stored.lists) ? stored.lists : []
let chips = Array.isArray(stored.chips) ? stored.chips : []
let queue = Array.isArray(stored.queue) ? stored.queue : []
let places = Array.isArray(stored.places) && stored.places.length ? stored.places : initialPlaces
let currentHash = ''
let busy = false, loaded = lists.length > 0, editing, editingNote, manual, toastTimer, listDialogMode
const current = () => lists.find(l=>l.hash===currentHash)
const activeCurrent = () => { const c=current(); return c && c.status!=='done' ? c : null }

function save(){
  localStorage.setItem('basket-v2', JSON.stringify({lists,chips,queue,places}))
}

// Keep edits in order, even when a request times out while the phone is offline.
async function sync(){
  if (busy) return
  busy = true
  try {
    do {
      const op = queue[0]
      const resource = op?.resource || (op?.action?.startsWith('note_')?'note':op?.store?'store':'item')
      const endpoint = resource==='note'?'/api/notes':resource==='store'?'/api/stores':resource==='list'?'/api/lists':'/api/items'
      const response = await fetch(endpoint,{
        method:op?'POST':'GET', body:op?JSON.stringify(op):undefined,
        headers:{'Content-Type':'application/json'},cache:'no-store',signal:AbortSignal.timeout(8000)
      })
      if (!response.ok) throw Error(response.status)
      const state = await response.json()
      if (op) queue.shift()
      if (!queue.length) {
        const wasLoaded = loaded
        const hadCurrent = currentHash && lists.some(l=>l.hash===currentHash)
        const placesChanged = state.stores && JSON.stringify(places)!==JSON.stringify(state.stores)
        if (placesChanged){
          places = state.stores
          renderPlaces()
          if (editingPlace && $('place').open && !places.some(p=>p.id===editingPlace.id)) $('place').close()
        }
        const listsChanged = state.lists && JSON.stringify(lists)!==JSON.stringify(state.lists)
        if (state.lists) lists = state.lists
        chips = state.chips || []
        loaded = true
        let missing = false
        if (currentHash && !lists.some(l=>l.hash===currentHash)){
          missing = true
          currentHash = ''
          history.replaceState(null,'','#/lists')
        }
        if (missing) toast(hadCurrent?'Список удалён или недоступен':'Список не найден')
        if (placesChanged || listsChanged || !wasLoaded || missing) render()
        const c = current()
        if (editingNote!=null && $('note').open && (!c || c.status==='done' || (editingNote!==0 && !places.some(p=>p.id===editingNote)))) $('note').close()
        if ($('edit').open && (!c || c.status==='done' || !c.items.some(i=>i.id===editing))) $('edit').close()
      }
      save()
      $('status').textContent = ''
    } while (queue.length)
  } catch (e) {
    $('status').textContent = queue.length ? 'Нет связи с сервером. Изменения сохранены на телефоне.' : 'Нет связи с сервером'
    if (!loaded) $('progress').textContent = 'Списки пока недоступны'
  } finally {busy = false}
}

function queueChange(action, rows){
  const c = activeCurrent()
  if (!c || !rows.length) return false
  queue.push({id:uid(),resource:'item',list:c.hash,action,items:rows})
  if (action === 'delete') c.items = c.items.filter(i => !rows.includes(i))
  else if (action === 'add' || action === 'restore') c.items.push(...rows)
  else c.items = c.items.map(i => rows.find(r => r.id === i.id) || i)
  loaded = true
  return true
}
function change(action, rows){
  if (!queueChange(action, rows)) return
  save()
  render()
  sync()
}

function toast(text, undo){
  const box = $('toast'), btn = box.querySelector('button')
  clearTimeout(toastTimer)
  box.querySelector('span').textContent = text
  box.hidden = false
  btn.hidden = !undo
  btn.onclick = () => {box.hidden = true; if (undo) undo()}
  toastTimer = setTimeout(()=>box.hidden = true,undo ? 6500 : 2200)
}

function row(item, shopping){
  const name = safe(item.name)
  return `<div class="row ${item.bought?'done':''}" data-id="${safe(item.id)}">
    <button class="check" aria-label="${item.bought?'Вернуть':'Куплено'}: ${name}" aria-pressed="${!!item.bought}"><span class="circle">${item.bought?icon('tick'):''}</span></button>
    <button class="name" title="${shopping?'Отметить':'Изменить товар'}">${itemVisual(item)}<span>${name}</span></button>
    <div class="step">
      <button data-step="-1" aria-label="Уменьшить: ${name}">${icon('minus')}</button>
      <button class="amount" title="Изменить количество">${amount(item)}</button>
      <button data-step="1" aria-label="Увеличить: ${name}">${icon('plus')}</button>
    </div>
  </div>`
}

function renderHome(loading){
  document.body.className = 'home'
  $('title').textContent = 'Списки покупок'
  document.title = 'Мои покупки — Все списки'
  $('track').hidden = true
  $('listStatus').hidden = true
  $('copyLink').hidden = true
  $('share').hidden = true
  $('doneBar').hidden = true
  $('home').hidden = loading
  $('list').innerHTML = ''
  if (loading){
    $('progress').textContent = 'Загрузка…'
    return
  }
  const active = lists.filter(l=>l.status!=='done').length
  $('progress').textContent = lists.length ? `Списков: ${lists.length} · активных: ${active}` : 'Создайте первый список покупок'
  $('homeLists').innerHTML = lists.map(c=>{
    const total = c.items.length, bought = c.items.filter(i=>i.bought).length
    const detail = !total ? 'Пока пусто' : c.status==='done' ? `Завершён ${localTime(c.finished_at)}` : c.status==='shopping' ? `Куплено ${bought} из ${total}` : `Товаров: ${total}${bought?` · куплено ${bought}`:''}`
    return `<article class="list-card">
      <button class="list-open" data-open="${safe(c.hash)}">
        <span class="list-card-head"><span class="status-chip status-${c.status}">${statuses[c.status]}</span>${total?`<span class="count">${total}</span>`:''}</span>
        <b>${safe(c.title)}</b>
        <small>${safe(detail)}</small>
      </button>
      <button class="list-share" data-copy="${safe(c.hash)}" aria-label="Скопировать ссылку: ${safe(c.title)}">${icon('link')}Скопировать ссылку</button>
    </article>`
  }).join('') || '<div class="empty"><h2>Списков пока нет</h2>Создайте список покупок и делитесь им по ссылке.</div>'
}

function render(){
  const c = current()
  if (!c){ renderHome(!loaded); return }
  const shopping = c.status==='shopping', done = c.status==='done'
  if (shopping && loaded && !c.items.length && c.status!=='planning'){
    c.status = 'planning'
    c.finished_at = null
    queue.push({id:uid(),resource:'list',action:'set_status',list:c.hash,status:'planning'})
    save()
    setTimeout(sync,0)
    return render()
  }
  const items = c.items, notes = c.notes || {}, doneItems = items.filter(i=>i.bought)
  document.body.className = done ? 'done' : shopping ? 'shopping' : ''
  $('title').textContent = c.title
  document.title = `Мои покупки — ${c.title}`
  $('progress').innerHTML = items.length ? `Куплено <b>${doneItems.length} из ${items.length}</b>` : 'Добавьте первый товар'
  $('track').hidden = false
  $('bar').style.width = `${100*doneItems.length/(items.length||1)}%`
  $('listStatus').hidden = false
  $('listStatus').textContent = statuses[c.status]
  $('listStatus').className = `status-chip status-${c.status}`
  $('copyLink').hidden = false
  $('share').hidden = false
  $('home').hidden = true
  $('doneBar').hidden = !done
  $('doneDate').textContent = done && c.finished_at ? localTime(c.finished_at) : ''
  $('mode').hidden = done || (!shopping && (!items.length || doneItems.length===items.length))
  $('mode').querySelector('span').textContent = shopping?'К редактированию':'Иду в магазин'
  $('mode').querySelector('use').setAttribute('href',shopping?'#pen':'#cart')
  $('share').disabled = $('clearAll').disabled = $('finishBtn').disabled = !items.length
  $('clearBought').disabled = !doneItems.length
  const suggestions = [...new Set([...chips,...Object.keys(defaults)])]
  $('chips').innerHTML = suggestions.map(name => {
    const code = productIcon(name)
    return `<button>${food(code)}${safe(name)}${icon('plus')}</button>`
  }).join('')
  let html = ''
  if (done){
    for (const {id:k,name,badge} of c.places || [unassigned]){
      const group = items.filter(i=>(i.store??0)===k)
      if (!group.length) continue
      const note = notes[k] || ''
      html += `<section class="card trip-group">
        <h3><span class="badge" aria-hidden="true">${badgeHtml(badge)}</span><span>${safe(name)}</span><span class="count">${group.length}</span></h3>
        ${note?`<p class="note">${safe(note)}</p>`:''}
        ${group.map(item=>`<div class="trip-item">
          <span class="trip-mark ${item.bought?'done':''}" aria-label="${item.bought?'Куплено':'Не куплено'}">${item.bought?icon('tick'):''}</span>
          <span class="trip-name">${itemVisual(item)} ${safe(item.name)}</span>
          <span class="trip-amount">${amount(item)}</span>
        </div>`).join('')}
      </section>`
    }
  } else {
    if (doneItems.length===items.length) html = items.length ?
      '<div class="empty"><h2>Всё куплено!</h2>Можно идти на кассу</div>' :
      '<div class="empty"><h2>Список пока пуст</h2>Нажмите на подсказку или напишите внизу, что купить.</div>'
    for (const {id:k,name,badge} of [...places,unassigned,{id:-1,name:'Куплено'}]){
      const bought = k===-1
      const group = bought ? doneItems : items.filter(i=>!i.bought && (i.store??0)===k)
      if (!group.length) continue
      const label = safe(name)
      const open = !folded.has(k)
      const note = bought ? '' : notes[k] || ''
      html += `<section class="card">
        <div class="group-head">
          <button class="heading" data-k="${k}" aria-expanded="${open}">
            <span class="badge" aria-hidden="true">${bought?icon('tick'):badgeHtml(badge)}</span>
            ${label}<span class="count">${group.length}</span>${icon('down')}
          </button>${bought?'':`<button class="note-btn" data-note="${k}" aria-label="${note?'Изменить записку':'Добавить записку'}: ${label}" title="Записка">${icon('pen')}</button>`}
        </div>${note?`<p class="note">${safe(note)}</p>`:''}${open ? group.map(item=>row(item,shopping)).join('') : ''}</section>`
    }
  }
  $('list').innerHTML = html
}

function remove(rows){
  if (!rows.length) return
  change('delete',rows)
  toast(rows.length===1 ? 'Товар удалён' : `Удалено: ${rows.length}`,()=>change('restore',rows))
}

function queueNote(store,text){
  const c = activeCurrent()
  if (!c) return false
  const value = text.trim()
  if (value) c.notes = {...c.notes,[store]:value}
  else { const next = {...c.notes}; delete next[store]; c.notes = next }
  queue.push({id:uid(),resource:'note',list:c.hash,action:value?'note_set':'note_delete',store,text:value})
  return true
}
function writeNote(store,text){
  if (!queueNote(store,text)) return
  save(); render(); sync()
}
function openNote(store){
  const c = activeCurrent()
  const place = store===0 ? unassigned : places.find(p=>p.id===store)
  if (!c || !place) return
  editingNote = store
  $('notePlace').textContent = `Группа «${place.name}»`
  $('noteText').value = c.notes[store] || ''
  $('deleteNote').hidden = !c.notes[store]
  $('note').showModal()
}
$('noteForm').onsubmit = e=>{
  e.preventDefault()
  if (editingNote==null) return
  writeNote(editingNote,$('noteText').value.trim())
  $('note').close()
}
$('deleteNote').onclick = ()=>{
  if (editingNote==null) return
  writeNote(editingNote,'')
  $('note').close()
}

function clearList(){
  const c = activeCurrent()
  if (!c) return
  const rows = c.items.slice(), savedNotes = {...c.notes}
  change('delete',rows)
  for (const store of Object.keys(savedNotes)) queueNote(+store,'')
  save(); render(); sync()
  toast('Список очищен',()=>{
    change('restore',rows)
    for (const [store,text] of Object.entries(savedNotes)) queueNote(+store,text)
    save(); render(); sync()
  })
}

function toggle(item){
  const updated = {...item,bought: item.bought?0:1}
  change('toggle',[updated])
  navigator.vibrate?.(12)
  toast(updated.bought ? `Куплено: ${item.name}` : `В списке: ${item.name}`,()=>change('toggle',[item]))
}

function edit(item){
  editing = item.id
  $('product').value = item.name
  $('group').value = item.category
  $('store').value = item.store??0
  $('number').value = item.qty
  $('unit').value = item.unit
  $('edit').showModal()
}

$('group').innerHTML = categories.map(([label],k)=>`<option value="${k}">${label}</option>`).join('')
$('unit').innerHTML = units.map(u=>`<option>${u}</option>`).join('')
$('details').onsubmit = e => {
  e.preventDefault()
  const c = activeCurrent()
  const name = $('product').value.trim(), qty = Number($('number').value.replace(',','.'))
  if (!name) return $('product').focus()
  if (qty<.01 || qty>99999) return $('number').select()
  const item = c?.items.find(i=>i.id===editing)
  $('edit').close()
  if (!item) return toast('Товар уже удалён')
  const category = +$('group').value
  const store = +$('store').value
  folded.delete(store)
  change('edit',[{...item,name,qty,category,store,unit:$('unit').value}])
}
$('remove').onclick = () => {
  $('edit').close()
  const c = activeCurrent()
  const item = c?.items.find(i=>i.id===editing)
  if (item) remove([item])
}
$('list').onclick = event => {
  const btn = event.target.closest('button')
  if (btn?.dataset.note !== undefined){
    openNote(+btn.dataset.note)
    return
  }
  if (btn?.dataset.k !== undefined){
    const k = +btn.dataset.k
    folded.has(k) ? folded.delete(k) : folded.add(k)
    return render()
  }
  const c = activeCurrent()
  if (!c) return
  const item = c.items.find(i=>i.id===event.target.closest('.row')?.dataset.id)
  if (!item) return
  if (c.status==='shopping') return toggle(item)
  if (btn?.dataset.step){
    const step = ['г','мл'].includes(item.unit) ? 50 : 1
    const qty = +(item.qty + step*Number(btn.dataset.step)).toFixed(2)
    if (qty<=0) return remove([item])
    if (qty<=99999) change('quantity',[{...item,qty}])
  } else edit(item)
}
let start
$('list').ontouchstart = e => {start = e.touches[0]}
$('list').ontouchend = e => {
  const end = e.changedTouches[0]
  if (!start) return
  const c = current()
  if (!c || c.status!=='planning') return
  if (Math.abs(end.clientY-start.clientY)>35 || start.clientX-end.clientX<85) return
  const item = c.items.find(i=>i.id===e.target.closest('.row')?.dataset.id)
  if (item) remove([item])
}

function parse(text){
  const match = text.trim().match(/^(.+?)\s+(\d{1,5}(?:[.,]\d{1,2})?)\s*(шт|кг|г|л|мл|уп|связка)?\.?$/i)
  const qty = match && Number(match[2].replace(',','.'))
  if (!qty || qty>99999) return {name:text.trim(),qty:1,unit:'шт'}
  return {name:match[1].trim(),qty,unit:match[3]?.toLowerCase()||'шт'}
}
function add(text,chosen){
  const c = activeCurrent()
  if (!c) return
  const data = parse(text)
  if (!data.name) return $('entry').focus()
  const category = chosen ?? classify(data.name)
  const existing = c.items.find(i=>!i.bought && (i.store??0)===selectedStore && i.name.toLowerCase()===data.name.toLowerCase())
  folded.delete(selectedStore)
  if (existing && (existing.unit===data.unit || data.name===text) && (chosen==null || chosen===existing.category)){
    const increment = data.name===text && ['г','мл'].includes(existing.unit) ? 50 : data.qty
    const qty = Math.min(99999,+(existing.qty+increment).toFixed(2))
    change('quantity',[{...existing,qty}])
    toast(`${data.name} · ${amount({...existing,qty})}`,()=>change('quantity',[existing]))
  } else {
    const item = {...data,category,store:selectedStore,bought:0,id:uid()}
    change('add',[item])
    toast(`Добавлено: ${item.name}`,()=>change('delete',c.items.filter(i=>i.id===item.id)))
  }
}
$('chips').onclick = e => {
  const btn = e.target.closest('button')
  if (btn) add(btn.textContent)
}
function scrollHint(){
  const strip = $('chips')
  const back = strip.scrollLeft + strip.clientWidth >= strip.scrollWidth - 2
  $('next').classList.toggle('back',back)
  $('next').setAttribute('aria-label',back?'К началу подсказок':'Ещё подсказки')
}
$('chips').onscroll = scrollHint
$('next').onclick = () => {
  const strip = $('chips')
  strip.scrollLeft = $('next').classList.contains('back') ? 0 : strip.scrollLeft + strip.clientWidth*.8
}
$('add').onsubmit = e => {
  e.preventDefault()
  add($('entry').value, manual)
  $('entry').value = ''
  $('entry').oninput()
  $('entry').focus()
}
function hint(){
  const text = $('entry').value.trim()
  const k = manual ?? (text ? classify(text) : null)
  $('category').innerHTML = k==null ? icon('pen') : food(productIcon(text,k))
  $('category').title = k==null ? 'Выбрать категорию' : categories[k][0]
}
$('entry').oninput = () => {
  if (!$('entry').value.trim()) manual = null
  hint()
}
$('grid').innerHTML = categories.map(([label,code],k)=>`<button data-k="${k}">${food(code)}${label}</button>`).join('')+'<button>Автоматически</button>'
$('category').onclick = ()=>$('picker').showModal()
$('grid').onclick = e => {
  const btn = e.target.closest('button')
  if (!btn) return
  manual = btn.dataset.k===undefined ? null : +btn.dataset.k
  hint()
  $('picker').close()
  $('entry').focus()
}


let catalogCategory = '', catalogTimer, catalogData
const parseCatalogName = name => {
  const match = name.trim().match(/^(.+?)\s*(\d{1,4}(?:[.,]\d{1,2})?)\s*(шт|кг|г|л|мл|уп|связка)\.?$/i)
  const qty = match && Number(match[2].replace(',','.'))
  if (!qty || qty>99999 || !match[1].trim()) return {name:name.trim(),qty:1,unit:'шт'}
  return {name:match[1].trim(),qty,unit:match[3].toLowerCase()}
}
async function fetchCatalog(query='', category=''){
  const params = new URLSearchParams()
  if (query) params.set('q',query)
  if (category) params.set('category',category)
  const suffix = params.toString() ? '?'+params : ''
  const response = await fetch('/api/catalog'+suffix,{cache:'no-store',signal:AbortSignal.timeout(8000)})
  if (!response.ok) throw Error(response.status)
  return response.json()
}
function renderCatalogCats(cats){
  $('catalogCats').innerHTML = ['',...cats].map(cat=>`<button type="button" data-cat="${safe(cat)}" aria-pressed="${cat===catalogCategory}">${cat?safe(cat):'Все'}</button>`).join('')
}
function renderCatalogProducts(products){
  if (!products.length){
    $('catalogList').innerHTML = catalogData?.total ?
      '<div class="catalog-empty">Ничего не найдено</div>' :
      '<div class="catalog-empty"><b>Каталог пока пуст</b><br>Нажмите «Обновить каталог», чтобы загрузить товары из 5ka.ru.</div>'
    return
  }
  $('catalogList').innerHTML = products.map(product=>{
    const picture = product.image && product.image.startsWith('/catalog-img/') ?
      `<img src="${safe(product.image)}" alt="" loading="lazy">` :
      `<span class="catalog-fallback">${food(productIcon(product.name))}</span>`
    return `<button type="button" class="catalog-item" data-product="${safe(product.id)}">${picture}<span><b>${safe(product.name)}</b><small>${safe(product.category||'')}</small></span>${icon('plus')}</button>`
  }).join('')
}
async function loadCatalog(){
  const query = $('catalogSearch').value.trim()
  try {
    const data = await fetchCatalog(query,catalogCategory)
    if (catalogCategory && !data.categories.includes(catalogCategory)){
      catalogCategory = ''
      return loadCatalog()
    }
    catalogData = data
    renderCatalogCats(data.categories)
    renderCatalogProducts(data.products)
    $('catalogMeta').textContent = data.total ? `${data.total} товаров${data.updated_at?` · обновлён ${localTime(data.updated_at)}`:''}` : 'Каталог пока пуст'
    if (!data.total) $('catalogNotice').textContent = ''
  } catch {
    catalogData = null
    $('catalogList').innerHTML = '<div class="catalog-empty">Каталог недоступен без связи с сервером.</div>'
    $('catalogMeta').textContent = ''
  }
}
function addCatalogProduct(product){
  const c = activeCurrent()
  if (!c) return
  const data = parseCatalogName(product.name)
  const image = product.image && product.image.startsWith('/catalog-img/') ? product.image : ''
  const existing = c.items.find(i=>!i.bought && (i.store??0)===selectedStore && i.unit===data.unit && i.name.toLowerCase()===data.name.toLowerCase())
  folded.delete(selectedStore)
  let notice
  if (existing){
    const qty = Math.min(99999,+(existing.qty+data.qty).toFixed(2))
    change('edit',[{...existing,qty,image:existing.image||image}])
    notice = `Количество обновлено: ${data.name}`
  } else {
    const item = {...data,category:classify(product.name),store:selectedStore,bought:0,id:uid(),image}
    change('add',[item])
    notice = `Добавлено: ${item.name}`
  }
  $('catalogNotice').textContent = notice
  setTimeout(()=>{ if ($('catalogNotice').textContent===notice) $('catalogNotice').textContent = '' },2500)
}
async function refreshCatalogStatus(){
  try {
    const data = await fetchCatalog()
    $('catalogImportStatus').textContent = data.total ?
      `В каталоге ${data.total} товаров${data.updated_at?` · обновлён ${localTime(data.updated_at)}`:''}` :
      'Каталог пока пуст'
    return data
  } catch {
    $('catalogImportStatus').textContent = 'Нет связи с сервером'
  }
}
$('catalogBtn').onclick = ()=>{
  if (!activeCurrent()) return
  catalogCategory = ''
  $('catalogSearch').value = ''
  $('catalogNotice').textContent = ''
  $('catalogDialog').showModal()
  loadCatalog()
}
$('catalogSearch').oninput = ()=>{
  clearTimeout(catalogTimer)
  catalogTimer = setTimeout(loadCatalog,250)
}
$('catalogCats').onclick = e=>{
  const btn = e.target.closest('button')
  if (!btn) return
  catalogCategory = btn.dataset.cat
  loadCatalog()
}
$('catalogList').onclick = e=>{
  const btn = e.target.closest('[data-product]')
  if (!btn || !catalogData) return
  const product = catalogData.products.find(p=>p.id===btn.dataset.product)
  if (product) addCatalogProduct(product)
}
$('catalogImportBtn').onclick = ()=>{
  $('catalogDialog').close()
  $('catalogImport').showModal()
  refreshCatalogStatus()
}
$('checkCatalog').onclick = refreshCatalogStatus
$('copyCollector').onclick = async ()=>{
  try {
    const code = (await (await fetch('/catalog-collector.js',{cache:'no-store'})).text())
      .replaceAll('__APP_ORIGIN__',location.origin)
    try {
      await navigator.clipboard.writeText(code)
      $('catalogImportStatus').textContent = 'Код сборщика скопирован. Вставьте его в консоль на странице 5ka.ru.'
    } catch {
      $('copy').querySelector('h2').textContent = 'Скопируйте код сборщика'
      const field = $('copy').querySelector('textarea')
      field.value = code
      $('copy').showModal()
      field.select()
    }
  } catch {
    $('catalogImportStatus').textContent = 'Не удалось загрузить код сборщика'
  }
}

function setStatus(status){
  const c = activeCurrent()
  if (!c) return
  c.status = status
  c.finished_at = null
  if (status==='done'){
    c.finished_at = new Date().toISOString().slice(0,19)+'Z'
    c.places = [...places.map(p=>({id:p.id,name:p.name,badge:p.badge})),{...unassigned}]
  }
  queue.push({id:uid(),resource:'list',list:c.hash,action:'set_status',status})
  save()
  render()
  sync()
}
$('mode').onclick = () => {
  const c = activeCurrent()
  if (!c) return
  setStatus(c.status==='shopping'?'planning':'shopping')
  $('mode').scrollIntoView({block:'nearest'})
}

function openListDialog(mode){
  const c = current()
  if (mode==='rename' && !c) return
  listDialogMode = mode
  $('listDialogTitle').textContent = mode==='rename'?'Переименовать список':'Новый список'
  $('listTitle').value = mode==='rename' ? c.title : ''
  $('listTitle').setCustomValidity('')
  $('listDialog').showModal()
  $('listTitle').focus()
}
$('newList').onclick = ()=>openListDialog('create')
$('cancelList').onclick = ()=>$('listDialog').close()
$('listTitle').oninput = ()=>$('listTitle').setCustomValidity('')
$('listForm').onsubmit = e=>{
  e.preventDefault()
  const title = $('listTitle').value.trim()
  if (!title){
    $('listTitle').setCustomValidity('Введите название списка')
    return $('listTitle').reportValidity()
  }
  $('listDialog').close()
  if (listDialogMode==='rename'){
    const c = current()
    if (!c || c.title===title) return
    c.title = title
    queue.push({id:uid(),resource:'list',action:'rename',list:c.hash,title})
    save(); render(); sync()
    toast('Список переименован')
    return
  }
  const hash = newHash()
  const list = {hash,title,status:'planning',created_at:new Date().toISOString().slice(0,19)+'Z',finished_at:null,places:null,items:[],notes:{}}
  lists.unshift(list)
  queue.push({id:uid(),resource:'list',action:'create',list:hash,title})
  save()
  location.hash = '#/list/'+hash
  sync()
}
$('homeLists').onclick = e => {
  const copy = e.target.closest('[data-copy]')
  if (copy){
    const list = lists.find(l=>l.hash===copy.dataset.copy)
    if (list) copyText(location.origin+'/#/list/'+list.hash,'Скопируйте ссылку','Ссылка на список скопирована')
    return
  }
  const open = e.target.closest('[data-open]')
  if (open) location.hash = '#/list/'+open.dataset.open
}
$('allListsBtn').onclick = ()=>{
  $('options').close()
  location.hash = '#/lists'
}
$('renameListBtn').onclick = ()=>{
  $('options').close()
  openListDialog('rename')
}
function deleteCurrentList(){
  const c = current()
  if (!c) return
  if (!confirm(`Удалить список «${c.title}»? Товары и записки будут удалены без возможности восстановления.`)) return
  lists = lists.filter(l=>l.hash!==c.hash)
  queue.push({id:uid(),resource:'list',action:'delete',list:c.hash})
  currentHash = ''
  save()
  history.replaceState(null,'','#/lists')
  render()
  toast('Список удалён')
  sync()
}
$('deleteListBtn').onclick = ()=>{
  $('options').close()
  deleteCurrentList()
}

function repeatCurrent(){
  const source = current()
  if (!source || source.status!=='done' || !source.items.length) return
  const hash = newHash()
  const title = (`Повтор: ${source.title}`).slice(0,60)
  const items = [], notes = {}
  for (const group of source.places || []){
    const target = group.id===0 ? 0 : (places.find(p=>p.name.toLowerCase()===group.name.toLowerCase())?.id ?? 0)
    for (const item of source.items.filter(i=>(i.store??0)===group.id)){
      items.push({...item,id:uid(),bought:0,store:target})
    }
    if (source.notes[group.id] && notes[target]===undefined) notes[target] = source.notes[group.id]
  }
  if (!items.length) return
  const list = {hash,title,status:'planning',created_at:new Date().toISOString().slice(0,19)+'Z',finished_at:null,places:null,items,notes}
  lists.unshift(list)
  queue.push({id:uid(),resource:'list',action:'create',list:hash,title})
  queue.push({id:uid(),resource:'item',action:'add',list:hash,items:items.map(i=>({...i}))})
  for (const [store,text] of Object.entries(notes)) queue.push({id:uid(),resource:'note',action:'note_set',list:hash,store:+store,text})
  save()
  location.hash = '#/list/'+hash
  toast(`Создан список из ${items.length} товаров`)
  sync()
}
$('repeatTrip').onclick = repeatCurrent

$('menu').onclick = ()=>{
  const c = current(), inList = !!c
  $('allListsBtn').hidden = !inList
  $('renameListBtn').hidden = !inList
  $('finishBtn').hidden = !inList || c.status==='done'
  $('finishBtn').disabled = !inList || !c.items.length
  $('deleteListBtn').hidden = !inList
  $('clearBought').hidden = !inList || c.status==='done'
  $('clearBought').disabled = !inList || !c.items.some(i=>i.bought)
  $('clearAll').hidden = !inList || c.status==='done'
  $('clearAll').disabled = !inList || !c.items.length
  $('options').showModal()
}
$('clearAll').onclick = () => {
  $('options').close()
  const c = activeCurrent()
  if (!c || !c.items.length) return
  $('clearConfirm').showModal()
}
$('cancelClear').onclick = ()=>$('clearConfirm').close()
$('confirmClear').onclick = ()=>{ $('clearConfirm').close(); const c=activeCurrent(); if (c && c.items.length) clearList() }
$('clearBought').onclick = () => {
  $('options').close()
  const c = activeCurrent()
  if (c) remove(c.items.filter(i=>i.bought))
}
$('finishBtn').onclick = ()=>{
  $('options').close()
  const c = current()
  if (!c || !c.items.length || c.status==='done') return
  const done = c.items.filter(i=>i.bought).length
  $('finishText').textContent = `Куплено ${done} из ${c.items.length} товаров. Список перейдёт в статус «Завершён»: его можно будет посмотреть или повторить.`
  $('finishTrip').showModal()
}
$('cancelFinish').onclick = ()=>$('finishTrip').close()
$('confirmFinish').onclick = ()=>{ $('finishTrip').close(); setStatus('done'); toast('Список завершён') }
$('aboutBtn').onclick = ()=>{
  $('options').close()
  $('about').showModal()
}

document.querySelectorAll('dialog').forEach(dialog=>{
  dialog.querySelector('.close').onclick = ()=>dialog.close()
  dialog.onclick = e=>{
    const r = dialog.getBoundingClientRect()
    if(e.target===dialog && (e.clientX<r.left || e.clientX>r.right || e.clientY<r.top || e.clientY>r.bottom)) dialog.close()
  }
})

async function copyText(text, title, success){
  try { await navigator.clipboard.writeText(text); toast(success) }
  catch {
    $('copy').querySelector('h2').textContent = title
    $('copy').showModal()
    const field = $('copy').querySelector('textarea')
    field.value = text
    field.select()
  }
}
$('copyLink').onclick = ()=>{
  if (!current()) return
  copyText(location.origin+'/#/list/'+currentHash,'Скопируйте ссылку','Ссылка на список скопирована')
}
$('share').onclick = async () => {
  const c = current()
  if (!c) return
  const groups = c.status==='done' ? (c.places || [unassigned]) : [...places, unassigned]
  const sections = groups.map(({id,name})=>{
    const rows = c.items.filter(i=>(i.store??0)===id)
    if (!rows.length) return ''
    const note = c.notes[id] ? `\n💬 ${c.notes[id]}` : ''
    return name+note+'\n'+rows.map(i=>`${i.bought?'✓':'•'} ${i.name} — ${amount(i)}`).join('\n')
  })
  const text = [c.title,...sections.filter(Boolean)].join('\n\n')
  if (navigator.share){
    try {await navigator.share({text});return}
    catch(e){if(e.name==='AbortError')return}
  }
  copyText(text,'Скопируйте список','Список скопирован')
}

function applyRoute(){
  const m = location.hash.match(/^#\/list\/([a-z0-9]{8,32})$/)
  if (m) currentHash = m[1]
  else {
    currentHash = ''
    if (location.hash!=='#/lists') history.replaceState(null,'','#/lists')
  }
  render()
}
window.addEventListener('hashchange',()=>{
  document.querySelectorAll('dialog[open]').forEach(d=>d.close())
  applyRoute()
})

$('aboutVersion').textContent = self.APP_VERSION
renderPlaces()
applyRoute()
sync()
setInterval(()=>{if(!document.hidden) sync()},5000)
window.addEventListener('online',sync)
window.addEventListener('focus',sync)
if ('serviceWorker' in navigator){
  const hadController = !!navigator.serviceWorker.controller
  let reloading = false
  navigator.serviceWorker.addEventListener('controllerchange',()=>{
    if (hadController && !reloading){ reloading = true; location.reload() }
  })
  navigator.serviceWorker.register('/sw.js',{updateViaCache:'none'}).then(registration=>{
    registration.update()
    const check = ()=>{ if (!document.hidden) registration.update() }
    document.addEventListener('visibilitychange',check)
    window.addEventListener('online',check)
  })
}
