'use strict'
const $ = id => document.getElementById(id)
const categories = [
  ['Овощи и фрукты','1f966','#e4f5d9',/помид|томат|огур|банан|яблок|груш|капуст|броккол|морков|карто|перец|зелень|лук|чеснок|салат|авокад|ягод|лимон|мандарин|апельсин|гриб|св[её]кл|виноград|киви|кабач/],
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
const icon = name => `<svg aria-hidden="true"><use href="#${name}"/></svg>`
const food = code => `<img alt="" src="/food/${code}.svg">`
const safe = str => str.replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('"','&quot;')
const uid = () => Array.from(crypto.getRandomValues(new Uint32Array(4))).join('-')
const amount = item => `${String(item.qty).replace('.',',')} ${item.unit}`
const classify = name => categories.findIndex(c => c[3].test(name.toLowerCase()))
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
  .concat({name:'Прочее',id:10,badge:'📦'},{name:'Ozon',id:11,badge:'ozon'})
const badgeHtml = badge => badge==='ozon' ? '<img class="ozon-mark" src="/ozon.svg" alt="">' : safe(badge)
const unassigned = {name:'Без магазина',id:0,badge:'🛒'}
let selectedStore = 0
let editingPlace
function renderPlaces(){
  const all = [unassigned,...places]
  if (!all.some(p=>p.id===selectedStore)) selectedStore = 0
  const previous = +$('store').value
  $('store').innerHTML = all.map(({name,id,badge})=>`<option value="${id}">${badge==='ozon'?'':safe(badge)+' '}${safe(name)}</option>`).join('')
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
    items = items.map(i=>i.store===place.id?{...i,store:0}:i)
    const nextNotes = {...notes}
    delete nextNotes[place.id]
    notes = nextNotes
    if (editingNote===place.id && $('note').open) $('note').close()
    folded.delete(0)
  } else {
    const next = index+(action==='up'?-1:1)
    if (!places[next]) return
    places.splice(next,0,...places.splice(index,1))
  }
  queue.push({id:uid(),action,store:place.id,name:place.name,badge:place.badge})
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
  const known = symbols.includes(badge) || badge==='ozon'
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
$('placeBadge').innerHTML = '<option value="ozon">Логотип Ozon</option><option value="custom">Свой эмодзи…</option>'+symbols.map(s=>`<option>${s}</option>`).join('')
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
let {items, chips, queue, places=initialPlaces, trips=[], notes={}} = JSON.parse(localStorage.getItem('basket-v1') || '{"items":[],"chips":[],"queue":[]}')
renderPlaces()
let busy = false, editing, manual, toastTimer, currentTrip, editingNote
let shopping = localStorage.getItem('shopping-mode') === '1'
let loaded = !!localStorage.getItem('basket-v1')

function save(){
  localStorage.setItem('basket-v1', JSON.stringify({items,chips,queue,places,trips,notes}))
}

// Keep edits in order, even when a request times out while the phone is offline.
async function sync(){
  if (busy) return
  busy = true
  try {
    do {
      const op = queue[0]
      const endpoint = ['finish','delete_trip'].includes(op?.action) ? '/api/trips' : op?.action?.startsWith('note_') ? '/api/notes' : op?.store ? '/api/stores' : '/api/items'
      const response = await fetch(endpoint,{
        method:op?'POST':'GET', body:JSON.stringify(op),
        headers:{'Content-Type':'application/json'},cache:'no-store',signal:AbortSignal.timeout(8000)
      })
      if (!response.ok) throw Error(response.status)
      const state = await response.json()
      if (op) queue.shift()
      if (!queue.length) {
        const placesChanged = state.stores && JSON.stringify(places)!==JSON.stringify(state.stores)
        if (placesChanged){
          places = state.stores
          renderPlaces()
          if (editingPlace && $('place').open && !places.some(p=>p.id===editingPlace.id)) $('place').close()
        }
        const tripsChanged = state.trips && JSON.stringify(trips)!==JSON.stringify(state.trips)
        if (tripsChanged) trips = state.trips
        const nextNotes = state.notes || {}
        const notesChanged = JSON.stringify(notes)!==JSON.stringify(nextNotes)
        if (notesChanged) notes = nextNotes
        if (notesChanged && editingNote!=null && $('note').open && editingNote!==0 && !places.some(p=>p.id===editingNote)) $('note').close()
        const changed = placesChanged || tripsChanged || notesChanged || !loaded || JSON.stringify([items,chips]) !== JSON.stringify([state.items,state.chips])
        items = state.items
        chips = state.chips
        loaded = true
        if (changed) render()
        if (tripsChanged){
          if ($('history').open) renderHistory()
          if ($('trip').open){
            const trip = trips.find(t=>t.id===currentTrip)
            if (trip) openTrip(trip,false)
            else { $('trip').close(); toast('Поход удалён с другого устройства') }
          }
        }
      }
      save()
      $('status').textContent = ''
    } while (queue.length)
  } catch (e) {
    $('status').textContent = queue.length ? 'Нет связи с сервером. Изменения сохранены на телефоне.' : 'Нет связи с сервером'
    if (!loaded) $('progress').textContent = 'Список пока недоступен'
  } finally {busy = false}
}

function change(action, rows){
  if (!rows.length) return
  queue.push({id:uid(),action,items:rows})
  if (action === 'delete') {
    items = items.filter(i => !rows.includes(i))
  } else if (action === 'add' || action === 'restore') {
    items.push(...rows)
  } else {
    items = items.map(i => rows.find(r => r.id === i.id) || i)
  }
  loaded = true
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
  btn.onclick = () => {box.hidden = true; undo()}
  toastTimer = setTimeout(()=>box.hidden = true,undo ? 6500 : 2200)
}

function row(item){
  const name = safe(item.name)
  return `<div class="row ${item.bought?'done':''}" data-id="${safe(item.id)}">
    <button class="check" aria-label="${item.bought?'Вернуть':'Куплено'}: ${name}" aria-pressed="${!!item.bought}"><span class="circle">${item.bought?icon('tick'):''}</span></button>
    <button class="name" title="${shopping?'Отметить':'Изменить товар'}">${food(productIcon(item.name,item.category))}<span>${name}</span></button>
    <div class="step">
      <button data-step="-1" aria-label="Уменьшить: ${name}">${icon('minus')}</button>
      <button class="amount" title="Изменить количество">${amount(item)}</button>
      <button data-step="1" aria-label="Увеличить: ${name}">${icon('plus')}</button>
    </div>
  </div>`
}

function render(){
  const done = items.filter(i=>i.bought)
  if (shopping && loaded && !items.length){
    shopping = false
    localStorage.removeItem('shopping-mode')
  }
  document.body.classList.toggle('shopping',shopping)
  $('mode').hidden = !shopping && done.length===items.length
  $('mode').querySelector('span').textContent = shopping?'К редактированию':'Иду в магазин'
  $('mode').querySelector('use').setAttribute('href',shopping?'#pen':'#cart')
  $('progress').innerHTML = items.length ? `Куплено <b>${done.length} из ${items.length}</b>` : 'Добавьте первый товар'
  $('bar').style.width = `${100*done.length/(items.length||1)}%`
  $('share').disabled = $('clearAll').disabled = $('finishBtn').disabled = !items.length
  $('clearBought').disabled = !done.length
  const suggestions = [...new Set([...chips,...Object.keys(defaults)])]
  $('chips').innerHTML = suggestions.map(name => {
    const code = productIcon(name)
    return `<button>${food(code)}${safe(name)}${icon('plus')}</button>`
  }).join('')
  let html = ''
  if (loaded && done.length===items.length) html = items.length ?
    '<div class="empty"><h2>Всё куплено!</h2>Можно идти на кассу</div>' :
    '<div class="empty"><h2>Список пока пуст</h2>Нажмите на подсказку или напишите внизу, что купить.</div>'
  for (const {id:k,name,badge} of [...places,unassigned,{id:-1,name:'Куплено'}]){
    const bought = k===-1
    const group = bought ? done : items.filter(i=>!i.bought && (i.store??0)===k)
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
      </div>${note?`<p class="note">${safe(note)}</p>`:''}${open ? group.map(row).join('') : ''}</section>`
  }
  $('list').innerHTML = html
}

function remove(rows){
  change('delete',rows)
  toast(rows.length===1 ? 'Товар удалён' : `Удалено: ${rows.length}`,()=>change('restore',rows))
}

function queueNote(store,text){
  const value = text.trim()
  if (value) notes = {...notes,[store]:value}
  else { const next = {...notes}; delete next[store]; notes = next }
  queue.push({id:uid(),action:value?'note_set':'note_delete',store,text:value})
}
function writeNote(store,text){
  queueNote(store,text)
  save(); render(); sync()
}
function openNote(store){
  const place = store===0 ? unassigned : places.find(p=>p.id===store)
  if (!place) return
  editingNote = store
  $('notePlace').textContent = `Группа «${place.name}»`
  $('noteText').value = notes[store] || ''
  $('deleteNote').hidden = !notes[store]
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
  const rows = items.slice(), savedNotes = {...notes}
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
  const name = $('product').value.trim(), qty = Number($('number').value.replace(',','.'))
  if (!name) return $('product').focus()
  if (qty<.01 || qty>99999) return $('number').select()
  const item = items.find(i=>i.id===editing)
  $('edit').close()
  if (!item) return toast('Товар уже удалён')
  const category = +$('group').value
  const store = +$('store').value
  folded.delete(store)
  change('edit',[{...item,name,qty,category,store,unit:$('unit').value}])
}
$('remove').onclick = () => {
  $('edit').close()
  const item = items.find(i=>i.id===editing)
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
  const item = items.find(i=>i.id===event.target.closest('.row')?.dataset.id)
  if (!item) return
  if (shopping) return toggle(item)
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
  if (!start || shopping || Math.abs(end.clientY-start.clientY)>35 || start.clientX-end.clientX<85) return
  const item = items.find(i=>i.id===e.target.closest('.row')?.dataset.id)
  if (item) remove([item])
}

function parse(text){
  const match = text.trim().match(/^(.+?)\s+(\d{1,5}(?:[.,]\d{1,2})?)\s*(шт|кг|г|л|мл|уп|связка)?\.?$/i)
  const qty = match && Number(match[2].replace(',','.'))
  if (!qty || qty>99999) return {name:text.trim(),qty:1,unit:'шт'}
  return {name:match[1].trim(),qty,unit:match[3]?.toLowerCase()||'шт'}
}
function add(text,chosen){
  const data = parse(text)
  if (!data.name) return $('entry').focus()
  const category = chosen ?? classify(data.name)
  const existing = items.find(i=>!i.bought && (i.store??0)===selectedStore && i.name.toLowerCase()===data.name.toLowerCase())
  folded.delete(selectedStore)
  if (existing && (existing.unit===data.unit || data.name===text) && (chosen==null || chosen===existing.category)){
    const increment = data.name===text && ['г','мл'].includes(existing.unit) ? 50 : data.qty
    const qty = Math.min(99999,+(existing.qty+increment).toFixed(2))
    change('quantity',[{...existing,qty}])
    toast(`${data.name} · ${amount({...existing,qty})}`,()=>change('quantity',[existing]))
  } else {
    const item = {...data,category,store:selectedStore,bought:0,id:uid()}
    change('add',[item])
    toast(`Добавлено: ${item.name}`,()=>change('delete',items.filter(i=>i.id===item.id)))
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
$('mode').onclick = () => {
  shopping = !shopping
  localStorage.setItem('shopping-mode',shopping?'1':'0')
  render()
  $('mode').scrollIntoView({block:'nearest'})
}
$('menu').onclick = ()=>$('options').showModal()
$('clearAll').onclick = () => {
  $('options').close()
  if (!items.length) return
  $('clearConfirm').showModal()
}
$('cancelClear').onclick = ()=>$('clearConfirm').close()
$('confirmClear').onclick = ()=>{ $('clearConfirm').close(); if (items.length) clearList() }
$('clearBought').onclick = () => { $('options').close(); remove(items.filter(i=>i.bought)) }
function tripStats(trip){
  let total = 0, bought = 0
  for (const group of trip.places){
    total += group.items.length
    bought += group.items.filter(i=>i.bought).length
  }
  return {total, bought}
}
const tripDate = value => new Date(value).toLocaleString('ru-RU',{day:'numeric',month:'long',year:'numeric',hour:'2-digit',minute:'2-digit'})
function renderHistory(){
  const html = trips.map(trip=>{
    const {total,bought} = tripStats(trip)
    const names = trip.places.map(group=>group.name).join(' · ')
    return `<button class="trip-card" data-trip="${safe(trip.id)}">
      <b>${safe(tripDate(trip.finished_at))}</b>
      <span>Куплено ${bought} из ${total} товаров</span>
      <small>${safe(names)}</small>
    </button>`
  }).join('')
  $('historyList').innerHTML = html || '<div class="history-empty"><b>История пока пуста</b><span>Завершённые походы появятся здесь.</span></div>'
}
function renderTrip(trip){
  const {total,bought} = tripStats(trip)
  $('tripMeta').textContent = `${tripDate(trip.finished_at)} · Куплено ${bought} из ${total} товаров`
  $('tripBody').innerHTML = trip.places.map(group=>`<section class="trip-group">
    <h3><span class="badge" aria-hidden="true">${badgeHtml(group.badge)}</span><span>${safe(group.name)}</span><span class="count">${group.items.length}</span></h3>
    ${group.note?`<p class="note">${safe(group.note)}</p>`:''}
    ${group.items.map(item=>`<div class="trip-item">
      <span class="trip-mark ${item.bought?'done':''}" aria-label="${item.bought?'Куплено':'Не куплено'}">${item.bought?icon('tick'):''}</span>
      <span class="trip-name">${safe(item.name)}</span>
      <span class="trip-amount">${amount(item)}</span>
    </div>`).join('')}
  </section>`).join('')
}
function openTrip(trip, show=true){
  currentTrip = trip.id
  renderTrip(trip)
  if (show && !$('trip').open) $('trip').showModal()
}
function makeTrip(id){
  const groups = []
  for (const place of [...places,unassigned]){
    const rows = items.filter(i=>(i.store??0)===place.id)
      .map(({name,qty,unit,category,bought})=>({name,qty,unit,category,bought:+!!bought}))
    if (rows.length){
      const group = {id:place.id,name:place.name,badge:place.badge,items:rows}
      if (notes[place.id]) group.note = notes[place.id]
      groups.push(group)
    }
  }
  return {id,finished_at:new Date().toISOString().slice(0,19)+'Z',places:groups}
}
function finishTrip(){
  if (!items.length) return
  const id = uid()
  queue.push({id,action:'finish',items:items.map(i=>({...i}))})
  trips.unshift(makeTrip(id))
  items = []
  notes = {}
  selectedStore = 0
  folded.clear()
  manual = null
  shopping = false
  localStorage.removeItem('shopping-mode')
  $('entry').value = ''
  save()
  renderPlaces()
  render()
  toast('Покупки сохранены в истории')
  sync()
}
$('finishBtn').onclick = ()=>{
  $('options').close()
  if (!items.length) return
  const done = items.filter(i=>i.bought).length
  $('finishText').textContent = `Куплено ${done} из ${items.length} товаров. Список будет сохранён в истории и очищен.`
  $('finishTrip').showModal()
}
$('cancelFinish').onclick = ()=>$('finishTrip').close()
$('confirmFinish').onclick = ()=>{ $('finishTrip').close(); finishTrip() }
$('aboutBtn').onclick = ()=>{
  $('options').close()
  $('about').showModal()
}
$('historyBtn').onclick = ()=>{
  $('options').close()
  renderHistory()
  $('history').showModal()
}
$('historyList').onclick = e => {
  const card = e.target.closest('[data-trip]')
  const trip = trips.find(t=>t.id===card?.dataset.trip)
  if (trip) openTrip(trip)
}
$('repeatTrip').onclick = ()=>{
  const trip = trips.find(t=>t.id===currentTrip)
  if (!trip) return
  const rows = [], restoredNotes = []
  for (const group of trip.places){
    const place = places.find(p=>p.name.toLowerCase()===group.name.toLowerCase())
    const store = place?.id ?? 0
    if (group.note && !notes[store]) restoredNotes.push([store,group.note])
    for (const item of group.items) rows.push({...item,id:uid(),bought:0,store})
  }
  if (!rows.length) return
  if (shopping){
    shopping = false
    localStorage.removeItem('shopping-mode')
  }
  folded.clear()
  $('trip').close()
  $('history').close()
  change('add',rows)
  for (const [store,text] of restoredNotes) queueNote(store,text)
  if (restoredNotes.length){ save(); render(); sync() }
  toast(`Добавлено из истории: ${rows.length}`)
}
$('deleteTrip').onclick = ()=>{
  const trip = trips.find(t=>t.id===currentTrip)
  if (!trip || !confirm('Удалить поход из истории?')) return
  queue.push({id:uid(),action:'delete_trip',trip:trip.id})
  trips = trips.filter(t=>t.id!==trip.id)
  save()
  renderHistory()
  $('trip').close()
  sync()
}
document.querySelectorAll('dialog').forEach(dialog=>{
  dialog.querySelector('.close').onclick = ()=>dialog.close()
  dialog.onclick = e=>{
    const r = dialog.getBoundingClientRect()
    if(e.target===dialog && (e.clientX<r.left || e.clientX>r.right || e.clientY<r.top || e.clientY>r.bottom)) dialog.close()
  }
})
$('share').onclick = async () => {
  const sections = [...places,unassigned].map(({id,name})=>{
    const rows = items.filter(i=>(i.store??0)===id)
    if (!rows.length) return ''
    const note = notes[id] ? `\n💬 ${notes[id]}` : ''
    return name+note+'\n'+rows.map(i=>`${i.bought?'✓':'•'} ${i.name} — ${amount(i)}`).join('\n')
  })
  const text = ['Покупки на сегодня',...sections.filter(Boolean)].join('\n\n')
  if (navigator.share){
    try {await navigator.share({text});return}
    catch(e){if(e.name==='AbortError')return}
  }
  try {await navigator.clipboard.writeText(text);toast('Список скопирован')}
  catch {
    $('copy').showModal()
    const field = $('copy').querySelector('textarea')
    field.value = text
    field.select()
  }
}
$('aboutVersion').textContent = self.APP_VERSION
render()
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
