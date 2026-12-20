import json
import logging
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Literal
from uuid import uuid4
from secrets import token_hex

from fastapi import BackgroundTasks, FastAPI, HTTPException, Query, Request, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, ConfigDict
from py_vapid import Vapid01, b64urlencode
from pywebpush import WebPushException, webpush
from cryptography.hazmat.primitives import serialization

ROOT = Path(__file__).resolve().parents[1]
DB = Path(os.getenv("LIST_DB", ROOT / "data/list.sqlite"))
DB.parent.mkdir(parents=True, exist_ok=True)
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
UNASSIGNED = {"id": 0, "name": "Без магазина", "badge": "🛒"}
HASH = r"^[a-z0-9]{8,32}$"
VAPID_SUBJECT = os.getenv("VAPID_SUBJECT", "mailto:admin@5ka.big-black.store")
_vapid = None


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def get_vapid():
    global _vapid
    if _vapid is None:
        private = os.getenv("VAPID_PRIVATE_KEY", "").strip()
        if private:
            _vapid = Vapid01.from_string(private)
        else:
            _vapid = Vapid01()
            _vapid.generate_keys()
            logging.warning("VAPID_PRIVATE_KEY не задан: сгенерирован временный ключ")
    return _vapid


def vapid_public_key():
    return b64urlencode(get_vapid().public_key.public_bytes(
        serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint))


@contextmanager
def database():
    db = sqlite3.connect(DB, timeout=10)
    db.row_factory = sqlite3.Row
    try:
        with db:
            db.execute("BEGIN IMMEDIATE")
            yield db
    finally:
        db.close()


with database() as db:
    db.execute("""CREATE TABLE IF NOT EXISTS items(
        id TEXT PRIMARY KEY, name TEXT, qty REAL, unit TEXT, category INTEGER, bought INTEGER)""")
    db.execute("CREATE TABLE IF NOT EXISTS frequent(name TEXT PRIMARY KEY, hits INTEGER)")
    db.execute("CREATE TABLE IF NOT EXISTS operations(id TEXT PRIMARY KEY)")
    if not db.execute("PRAGMA user_version").fetchone()[0]:
        if os.getenv("EXAMPLES", "1") == "1":
            examples = [
                ("Помидоры", 1, "кг", 0, 0), ("Огурцы", 3, "шт", 0, 0),
                ("Бананы", 1, "связка", 0, 0), ("Молоко", 2, "л", 1, 0),
                ("Сыр", 300, "г", 1, 0), ("Хлеб", 1, "шт", 2, 0),
                ("Куриное филе", 1, "кг", 3, 0), ("Яблоки", 1, "кг", 0, 1),
                ("Яйца", 10, "шт", 1, 1), ("Рис", 1, "кг", 4, 1)]
            db.executemany("INSERT INTO items VALUES(?,?,?,?,?,?)",
                           [(uuid4().hex, *row) for row in examples])
        db.execute("PRAGMA user_version=1")
    if db.execute("PRAGMA user_version").fetchone()[0] == 1:
        db.execute("ALTER TABLE items ADD COLUMN store INTEGER NOT NULL DEFAULT 0 CHECK(store BETWEEN 0 AND 8)")
        db.execute("PRAGMA user_version=2")
    if db.execute("PRAGMA user_version").fetchone()[0] == 2:
        db.execute("""CREATE TABLE stores(id INTEGER PRIMARY KEY, name TEXT NOT NULL,
                    badge TEXT NOT NULL, position INTEGER NOT NULL)""")
        initial = [("Строительный магазин","🛠️"), ("Рынок","🥬"), ("Пятёрочка","🛍️"),
                   ("Кафе-пекарня","🥐"), ("Магнит","🧲"), ("Магнит Косметик","🧴"),
                   ("КБ","🍷"), ("Рыбный","🐟"), ("Аптека","💊")]
        db.executemany("INSERT INTO stores VALUES(?,?,?,?)",
                       [(i, name, badge, i) for i, (name, badge) in enumerate(initial, 1)])
        # Replace the fixed 0..8 constraint inside the migration transaction.
        db.execute("""CREATE TABLE items_v3(id TEXT PRIMARY KEY, name TEXT, qty REAL,
                    unit TEXT, category INTEGER, bought INTEGER, store INTEGER NOT NULL DEFAULT 0)""")
        db.execute("INSERT INTO items_v3 SELECT * FROM items ORDER BY rowid")
        db.execute("DROP TABLE items")
        db.execute("ALTER TABLE items_v3 RENAME TO items")
        db.execute("PRAGMA user_version=3")
    if db.execute("PRAGMA user_version").fetchone()[0] == 3:
        db.execute("""CREATE TABLE trips(id TEXT PRIMARY KEY, finished_at TEXT NOT NULL, data TEXT NOT NULL)""")
        db.execute("PRAGMA user_version=4")
    if db.execute("PRAGMA user_version").fetchone()[0] == 4:
        position = db.execute("SELECT COALESCE(MAX(position),0) FROM stores").fetchone()[0]
        for key, name, badge in [(10, "Прочее", "📦"), (11, "Ozon", "ozon")]:
            if db.execute("SELECT 1 FROM stores WHERE id=?", (key,)).fetchone() is None:
                position += 1
                db.execute("INSERT INTO stores VALUES(?,?,?,?)", (key, name, badge, position))
        db.execute("PRAGMA user_version=5")
    if db.execute("PRAGMA user_version").fetchone()[0] == 5:
        db.execute("""CREATE TABLE notes(store INTEGER PRIMARY KEY, text TEXT NOT NULL)""")
        db.execute("PRAGMA user_version=6")
    if db.execute("PRAGMA user_version").fetchone()[0] == 6:
        db.execute("""CREATE TABLE lists(hash TEXT PRIMARY KEY, title TEXT NOT NULL,
                    status TEXT NOT NULL, created_at TEXT NOT NULL, finished_at TEXT, places TEXT)""")
        db.execute("ALTER TABLE items ADD COLUMN list TEXT NOT NULL DEFAULT ''")
        db.execute("""CREATE TABLE notes_v7(list TEXT NOT NULL, store INTEGER NOT NULL,
                    text TEXT NOT NULL, PRIMARY KEY(list, store))""")
        current = token_hex(8)
        created = now()
        db.execute("INSERT INTO lists VALUES(?,?,?,?,?,?)",
                   (current, "Мои покупки", "planning", created, None, None))
        db.execute("UPDATE items SET list=?", (current,))
        db.execute("INSERT INTO notes_v7 SELECT ?,store,text FROM notes", (current,))
        db.execute("DROP TABLE notes")
        db.execute("ALTER TABLE notes_v7 RENAME TO notes")
        for trip in db.execute("SELECT id,finished_at,data FROM trips ORDER BY finished_at,rowid").fetchall():
            data = json.loads(trip["data"])
            groups = data.get("places", [])
            snap, seen = [], set()
            for group in groups:
                key = int(group.get("id", 0))
                if key not in seen:
                    seen.add(key)
                    snap.append({"id": key, "name": group.get("name", "Без магазина"), "badge": group.get("badge", "🛒")})
            if 0 not in seen:
                snap.append(UNASSIGNED)
            finished = trip["finished_at"]
            try:
                day = datetime.fromisoformat(finished.replace("Z", "+00:00")).strftime("%d.%m.%Y")
            except ValueError:
                day = finished[:10]
            key = token_hex(8)
            db.execute("INSERT INTO lists VALUES(?,?,?,?,?,?)",
                       (key, f"Покупки от {day}", "done", finished, finished, json.dumps(snap, ensure_ascii=False)))
            for group in groups:
                store = int(group.get("id", 0))
                for item in group.get("items", []):
                    db.execute("""INSERT INTO items(id,name,qty,unit,category,bought,store,list)
                                  VALUES(?,?,?,?,?,?,?,?)""",
                               (uuid4().hex, item["name"], item["qty"], item["unit"],
                                item.get("category", 10), int(item.get("bought", 0)), store, key))
                if group.get("note"):
                    db.execute("INSERT OR IGNORE INTO notes VALUES(?,?,?)", (key, store, group["note"]))
        db.execute("DROP TABLE trips")
        db.execute("PRAGMA user_version=7")
    if db.execute("PRAGMA user_version").fetchone()[0] == 7:
        for key, old_badge, new_badge in [(5, "🧲", "magnit"), (6, "🧴", "magnitcos"), (7, "🍷", "kb")]:
            db.execute("UPDATE stores SET badge=? WHERE id=? AND badge=?", (new_badge, key, old_badge))
        if db.execute("SELECT 1 FROM stores WHERE id=12").fetchone() is None:
            position = db.execute("SELECT COALESCE(MAX(position),0) FROM stores").fetchone()[0]
            db.execute("INSERT INTO stores VALUES(?,?,?,?)", (12, "Wildberries", "wildberries", position + 1))
        db.execute("PRAGMA user_version=8")
    if db.execute("PRAGMA user_version").fetchone()[0] == 8:
        for key, old_badge, new_badge in [(3, "🛍️", "pyaterochka"), (9, "💊", "pharmacy")]:
            db.execute("UPDATE stores SET badge=? WHERE id=? AND badge=?", (new_badge, key, old_badge))
        db.execute("PRAGMA user_version=9")
    version = db.execute("PRAGMA user_version").fetchone()[0]
    if version in (9, 10):
        if db.execute("SELECT 1 FROM stores WHERE id=13").fetchone() is None:
            position = db.execute("SELECT COALESCE(MAX(position),0) FROM stores").fetchone()[0]
            db.execute("INSERT INTO stores VALUES(?,?,?,?)", (13, "Рубль", "ruble", position + 1))
        db.execute("PRAGMA user_version=11")
    if db.execute("PRAGMA user_version").fetchone()[0] == 11:
        db.execute("""CREATE TABLE IF NOT EXISTS push_subscriptions(
            endpoint TEXT PRIMARY KEY, p256dh TEXT NOT NULL, auth TEXT NOT NULL,
            list TEXT NOT NULL, created_at TEXT NOT NULL)""")
        db.execute("CREATE INDEX IF NOT EXISTS push_subscriptions_list ON push_subscriptions(list)")
        db.execute("PRAGMA user_version=12")


class Item(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    id: str = Field(min_length=1, max_length=50)
    name: str = Field(min_length=1, max_length=80)
    qty: float = Field(ge=0.01, le=99999)
    unit: Literal["шт", "кг", "г", "л", "мл", "уп", "связка"]
    category: int = Field(ge=0, le=10)
    bought: bool
    store: int = Field(default=0, ge=0, le=2**53-1)


class Change(BaseModel):
    id: str = Field(min_length=1, max_length=50)
    list: str = Field(pattern=HASH)
    action: Literal["add", "edit", "toggle", "quantity", "delete", "restore"]
    items: List[Item] = Field(min_length=1, max_length=5000)


def list_rows(db, row):
    items = [dict(r) for r in db.execute(
        "SELECT id,name,qty,unit,category,bought,store FROM items WHERE list=? ORDER BY rowid", (row["hash"],))]
    notes = {str(r["store"]): r["text"] for r in db.execute(
        "SELECT store,text FROM notes WHERE list=? ORDER BY store", (row["hash"],))}
    return {**dict(row), "places": json.loads(row["places"]) if row["places"] else None, "items": items, "notes": notes}


def snapshot(db):
    rows = db.execute("""SELECT hash,title,status,created_at,finished_at,places FROM lists
                         ORDER BY CASE status WHEN 'shopping' THEN 0 WHEN 'planning' THEN 1 ELSE 2 END,
                                  COALESCE(finished_at,created_at) DESC, rowid DESC""").fetchall()
    return {"lists": [list_rows(db, row) for row in rows],
            "stores": [dict(row) for row in db.execute("SELECT id,name,badge FROM stores ORDER BY position,id")],
            "chips": [r[0] for r in db.execute("SELECT name FROM frequent ORDER BY hits DESC,rowid DESC LIMIT 10")]}


def subscriptions_for(db, list_hash):
    return [dict(r) for r in db.execute(
        "SELECT endpoint,p256dh,auth,list FROM push_subscriptions WHERE list=?", (list_hash,))]


def push_payload(title, body, list_hash=None):
    return {"title": title, "body": body,
            "url": f"/#/list/{list_hash}" if list_hash else "/#/lists",
            "tag": f"list-{list_hash}" if list_hash else "lists"}


def summarize(items, limit=3):
    names = [item.name for item in items]
    text = ", ".join(names[:limit])
    return text if len(names) <= limit else f"{text} и ещё {len(names) - limit}"


def deliver_push(subscriptions, payload):
    if not subscriptions:
        return
    body = json.dumps(payload, ensure_ascii=False)
    for sub in subscriptions:
        info = {"endpoint": sub["endpoint"],
                "keys": {"p256dh": sub["p256dh"], "auth": sub["auth"]}}
        expired = False
        try:
            webpush(info, data=body, vapid_private_key=get_vapid(),
                    vapid_claims={"sub": VAPID_SUBJECT}, ttl=600, timeout=5)
        except WebPushException as exc:
            response = getattr(exc, "response", None)
            expired = response is not None and response.status_code in (404, 410)
            if not expired:
                logging.warning("Не удалось отправить push: %s", exc)
        except Exception:
            logging.exception("Ошибка отправки push")
        if expired:
            try:
                with database() as db:
                    db.execute("DELETE FROM push_subscriptions WHERE endpoint=? AND list=?",
                               (sub["endpoint"], sub["list"]))
            except Exception:
                logging.exception("Не удалось удалить push-подписку")


@app.get("/api/items")
def read(response: Response):
    response.headers["Cache-Control"] = "no-store"
    with database() as db:
        return snapshot(db)


@app.post("/api/items")
def apply(change: Change, response: Response, background: BackgroundTasks):
    response.headers["Cache-Control"] = "no-store"
    push = None
    # A phone may retry an offline operation after losing the response.
    with database() as db:
        if db.execute("INSERT OR IGNORE INTO operations VALUES(?)", (change.id,)).rowcount:
            target = db.execute("SELECT title,status FROM lists WHERE hash=?", (change.list,)).fetchone()
            if target and target["status"] != "done":
                valid = {row[0] for row in db.execute("SELECT id FROM stores")}
                changed = 0
                for item in change.items:
                    data = item.model_dump()
                    data["list"] = change.list
                    if item.store not in valid:
                        data["store"] = 0
                    if change.action in ("add", "restore"):
                        inserted = db.execute("""INSERT OR IGNORE INTO items(id,name,qty,unit,category,bought,store,list)
                                      VALUES(:id,:name,:qty,:unit,:category,:bought,:store,:list)""", data).rowcount
                        changed += inserted
                        if change.action == "add" and inserted:
                            db.execute("""INSERT INTO frequent VALUES(:name,1)
                                          ON CONFLICT(name) DO UPDATE SET hits=hits+1""", data)
                    elif change.action == "delete":
                        changed += db.execute("DELETE FROM items WHERE id=:id AND list=:list", data).rowcount
                    elif change.action == "toggle":
                        changed += db.execute("UPDATE items SET bought=:bought WHERE id=:id AND list=:list", data).rowcount
                    elif change.action == "quantity":
                        changed += db.execute("UPDATE items SET qty=:qty WHERE id=:id AND list=:list", data).rowcount
                    else:
                        # Older offline clients omit store. Preserve the current value.
                        if "store" not in item.model_fields_set:
                            data["store"] = None
                        changed += db.execute("""UPDATE items SET name=:name,qty=:qty,unit=:unit,
                                      category=:category,store=COALESCE(:store,store)
                                      WHERE id=:id AND list=:list""", data).rowcount
                if changed:
                    names = summarize(change.items)
                    messages = {
                        "add": f"Добавлено: {names}",
                        "edit": f"Изменён товар: {names}",
                        "quantity": f"Изменено количество: {names}",
                        "delete": f"Удалено: {names}",
                        "restore": f"Возвращено в список: {names}",
                        "toggle": f"{'Куплено' if change.items[0].bought else 'Возвращено в список'}: {names}",
                    }
                    subs = subscriptions_for(db, change.list)
                    if subs:
                        push = (subs, push_payload(target["title"], messages[change.action], change.list))
        result = snapshot(db)
    if push:
        background.add_task(deliver_push, *push)
    return result


class StoreChange(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    id: str = Field(min_length=1, max_length=50)
    action: Literal["create", "rename", "up", "down", "remove"]
    store: int = Field(ge=1, le=2**53-1)
    name: str = Field(min_length=1, max_length=40)
    badge: str = Field(min_length=1, max_length=12)


@app.post("/api/stores")
def update_store(change: StoreChange, response: Response):
    response.headers["Cache-Control"] = "no-store"
    key = change.store
    with database() as db:
        if db.execute("INSERT OR IGNORE INTO operations VALUES(?)", (change.id,)).rowcount:
            if change.action == "create":
                db.execute("""INSERT OR IGNORE INTO stores
                            SELECT ?,?,?,COALESCE(MAX(position),0)+1 FROM stores""",
                           (key, change.name, change.badge))
            elif change.action == "rename":
                db.execute("UPDATE stores SET name=?,badge=? WHERE id=?", (change.name, change.badge, key))
            elif change.action == "remove":
                active = "SELECT hash FROM lists WHERE status!='done'"
                db.execute(f"UPDATE items SET store=0 WHERE store=? AND list IN ({active})", (key,))
                db.execute(f"DELETE FROM notes WHERE store=? AND list IN ({active})", (key,))
                db.execute("DELETE FROM stores WHERE id=?", (key,))
            else:
                ids = [r[0] for r in db.execute("SELECT id FROM stores ORDER BY position,id")]
                if key in ids:
                    i = ids.index(key)
                    j = i + (1 if change.action == "down" else -1)
                    if 0 <= j < len(ids):
                        ids[i], ids[j] = ids[j], ids[i]
                        db.executemany("UPDATE stores SET position=? WHERE id=?", enumerate(ids, 1))
        return snapshot(db)


class ListChange(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    id: str = Field(min_length=1, max_length=50)
    action: Literal["create", "rename", "set_status", "delete"]
    list: str = Field(pattern=HASH)
    title: str = Field(default="", max_length=60)
    status: Literal["planning", "shopping", "done"] = "planning"


@app.post("/api/lists")
def update_list(change: ListChange, response: Response, background: BackgroundTasks):
    response.headers["Cache-Control"] = "no-store"
    key = change.list
    push = None
    with database() as db:
        if db.execute("INSERT OR IGNORE INTO operations VALUES(?)", (change.id,)).rowcount:
            row = db.execute("SELECT * FROM lists WHERE hash=?", (key,)).fetchone()
            if change.action == "create":
                title = change.title or "Новый список"
                db.execute("INSERT OR IGNORE INTO lists VALUES(?,?,?,?,?,?)",
                           (key, title, "planning", now(), None, None))
            elif row is None:
                pass
            elif change.action == "rename":
                if change.title and change.title != row["title"]:
                    db.execute("UPDATE lists SET title=? WHERE hash=?", (change.title, key))
                    subs = subscriptions_for(db, key)
                    if subs:
                        push = (subs, push_payload(change.title, "Список переименован", key))
            elif change.action == "set_status":
                new_status = change.status
                if row["status"] != "done" and row["status"] != new_status:
                    if change.status == "done":
                        stores = [dict(r) for r in db.execute("SELECT id,name,badge FROM stores ORDER BY position,id")]
                        places = json.dumps([*stores, UNASSIGNED], ensure_ascii=False)
                        db.execute("UPDATE lists SET status='done',finished_at=?,places=? WHERE hash=?",
                                   (now(), places, key))
                        message = "Покупки завершены"
                    else:
                        db.execute("UPDATE lists SET status=?,finished_at=NULL,places=NULL WHERE hash=?",
                                   (change.status, key))
                        message = "Иду в магазин" if change.status == "shopping" else "Возвращён в планирование"
                    subs = subscriptions_for(db, key)
                    if subs:
                        push = (subs, push_payload(row["title"], message, key))
            elif change.action == "delete":
                subs = subscriptions_for(db, key)
                db.execute("DELETE FROM items WHERE list=?", (key,))
                db.execute("DELETE FROM notes WHERE list=?", (key,))
                db.execute("DELETE FROM push_subscriptions WHERE list=?", (key,))
                db.execute("DELETE FROM lists WHERE hash=?", (key,))
                if subs:
                    push = (subs, push_payload(row["title"], "Список удалён", key))
        result = snapshot(db)
    if push:
        background.add_task(deliver_push, *push)
    return result


class NoteChange(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    id: str = Field(min_length=1, max_length=50)
    list: str = Field(pattern=HASH)
    action: Literal["note_set", "note_delete"]
    store: int = Field(ge=0, le=2**53-1)
    text: str = Field(default="", max_length=200)


@app.post("/api/notes")
def update_note(change: NoteChange, response: Response, background: BackgroundTasks):
    response.headers["Cache-Control"] = "no-store"
    push = None
    with database() as db:
        if db.execute("INSERT OR IGNORE INTO operations VALUES(?)", (change.id,)).rowcount:
            target = db.execute("SELECT title,status FROM lists WHERE hash=?", (change.list,)).fetchone()
            active = target and target["status"] != "done"
            valid = change.store == 0 or db.execute("SELECT 1 FROM stores WHERE id=?", (change.store,)).fetchone()
            changed = 0
            if active and change.action == "note_set" and change.text and valid:
                changed = db.execute("""INSERT INTO notes VALUES(?,?,?) ON CONFLICT(list,store)
                              DO UPDATE SET text=excluded.text""", (change.list, change.store, change.text)).rowcount
                message = f"Новая записка: {change.text[:80]}"
            elif active:
                changed = db.execute("DELETE FROM notes WHERE list=? AND store=?",
                                     (change.list, change.store)).rowcount
                message = "Записка удалена"
            if changed:
                subs = subscriptions_for(db, change.list)
                if subs:
                    push = (subs, push_payload(target["title"], message, change.list))
        result = snapshot(db)
    if push:
        background.add_task(deliver_push, *push)
    return result


class PushSubscribe(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    list: str = Field(pattern=HASH)
    endpoint: str = Field(min_length=1, max_length=2048)
    p256dh: str = Field(min_length=1, max_length=512)
    auth: str = Field(min_length=1, max_length=256)


class PushUnsubscribe(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    list: str = Field(pattern=HASH)
    endpoint: str = Field(min_length=1, max_length=2048)


@app.get("/api/push/config")
def push_config(response: Response):
    response.headers["Cache-Control"] = "no-store"
    return {"publicKey": vapid_public_key()}


@app.post("/api/push/subscribe")
def push_subscribe(change: PushSubscribe, response: Response):
    response.headers["Cache-Control"] = "no-store"
    with database() as db:
        if db.execute("SELECT 1 FROM lists WHERE hash=?", (change.list,)).fetchone() is None:
            raise HTTPException(status_code=404, detail="List not found")
        db.execute("""INSERT INTO push_subscriptions(endpoint,p256dh,auth,list,created_at)
                      VALUES(?,?,?,?,?)
                      ON CONFLICT(endpoint) DO UPDATE SET
                      p256dh=excluded.p256dh,auth=excluded.auth,list=excluded.list,created_at=excluded.created_at""",
                   (change.endpoint, change.p256dh, change.auth, change.list, now()))
    return {"subscribed": True}


@app.post("/api/push/unsubscribe")
def push_unsubscribe(change: PushUnsubscribe, response: Response):
    response.headers["Cache-Control"] = "no-store"
    with database() as db:
        db.execute("DELETE FROM push_subscriptions WHERE endpoint=? AND list=?",
                   (change.endpoint, change.list))
    return {"subscribed": False}


@app.get("/api/push/status")
def push_status(response: Response, list: str = Query(pattern=HASH),
                endpoint: str = Query(min_length=1, max_length=2048)):
    response.headers["Cache-Control"] = "no-store"
    with database() as db:
        found = db.execute("SELECT 1 FROM push_subscriptions WHERE endpoint=? AND list=?",
                           (endpoint, list)).fetchone() is not None
    return {"subscribed": found}


@app.middleware("http")
async def no_browser_cache(request: Request, call_next):
    response = await call_next(request)
    if not request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


app.mount("/", StaticFiles(directory=ROOT / "frontend", html=True))
