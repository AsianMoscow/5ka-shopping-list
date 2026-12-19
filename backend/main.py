import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Literal
from uuid import uuid4
from secrets import token_hex

from fastapi import FastAPI, Request, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, ConfigDict

ROOT = Path(__file__).resolve().parents[1]
DB = Path(os.getenv("LIST_DB", ROOT / "data/list.sqlite"))
DB.parent.mkdir(parents=True, exist_ok=True)
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
UNASSIGNED = {"id": 0, "name": "Без магазина", "badge": "🛒"}
HASH = r"^[a-z0-9]{8,32}$"


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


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


@app.get("/api/items")
def read(response: Response):
    response.headers["Cache-Control"] = "no-store"
    with database() as db:
        return snapshot(db)


@app.post("/api/items")
def apply(change: Change, response: Response):
    response.headers["Cache-Control"] = "no-store"
    # A phone may retry an offline operation after losing the response.
    with database() as db:
        if db.execute("INSERT OR IGNORE INTO operations VALUES(?)", (change.id,)).rowcount:
            target = db.execute("SELECT status FROM lists WHERE hash=?", (change.list,)).fetchone()
            if target and target["status"] != "done":
                valid = {row[0] for row in db.execute("SELECT id FROM stores")}
                for item in change.items:
                    data = item.model_dump()
                    data["list"] = change.list
                    if item.store not in valid:
                        data["store"] = 0
                    if change.action in ("add", "restore"):
                        db.execute("""INSERT OR IGNORE INTO items(id,name,qty,unit,category,bought,store,list)
                                      VALUES(:id,:name,:qty,:unit,:category,:bought,:store,:list)""", data)
                        if change.action == "add":
                            db.execute("""INSERT INTO frequent VALUES(:name,1)
                                          ON CONFLICT(name) DO UPDATE SET hits=hits+1""", data)
                    elif change.action == "delete":
                        db.execute("DELETE FROM items WHERE id=:id AND list=:list", data)
                    elif change.action == "toggle":
                        db.execute("UPDATE items SET bought=:bought WHERE id=:id AND list=:list", data)
                    elif change.action == "quantity":
                        db.execute("UPDATE items SET qty=:qty WHERE id=:id AND list=:list", data)
                    else:
                        # Older offline clients omit store. Preserve the current value.
                        if "store" not in item.model_fields_set:
                            data["store"] = None
                        db.execute("""UPDATE items SET name=:name,qty=:qty,unit=:unit,
                                      category=:category,store=COALESCE(:store,store)
                                      WHERE id=:id AND list=:list""", data)
        return snapshot(db)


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
def update_list(change: ListChange, response: Response):
    response.headers["Cache-Control"] = "no-store"
    key = change.list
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
                if change.title:
                    db.execute("UPDATE lists SET title=? WHERE hash=?", (change.title, key))
            elif change.action == "set_status":
                if row["status"] != "done":
                    if change.status == "done":
                        stores = [dict(r) for r in db.execute("SELECT id,name,badge FROM stores ORDER BY position,id")]
                        places = json.dumps([*stores, UNASSIGNED], ensure_ascii=False)
                        db.execute("UPDATE lists SET status='done',finished_at=?,places=? WHERE hash=?",
                                   (now(), places, key))
                    else:
                        db.execute("UPDATE lists SET status=?,finished_at=NULL,places=NULL WHERE hash=?",
                                   (change.status, key))
            elif change.action == "delete":
                db.execute("DELETE FROM items WHERE list=?", (key,))
                db.execute("DELETE FROM notes WHERE list=?", (key,))
                db.execute("DELETE FROM lists WHERE hash=?", (key,))
        return snapshot(db)


class NoteChange(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    id: str = Field(min_length=1, max_length=50)
    list: str = Field(pattern=HASH)
    action: Literal["note_set", "note_delete"]
    store: int = Field(ge=0, le=2**53-1)
    text: str = Field(default="", max_length=200)


@app.post("/api/notes")
def update_note(change: NoteChange, response: Response):
    response.headers["Cache-Control"] = "no-store"
    with database() as db:
        if db.execute("INSERT OR IGNORE INTO operations VALUES(?)", (change.id,)).rowcount:
            target = db.execute("SELECT status FROM lists WHERE hash=?", (change.list,)).fetchone()
            active = target and target["status"] != "done"
            valid = change.store == 0 or db.execute("SELECT 1 FROM stores WHERE id=?", (change.store,)).fetchone()
            if active and change.action == "note_set" and change.text and valid:
                db.execute("""INSERT INTO notes VALUES(?,?,?) ON CONFLICT(list,store)
                              DO UPDATE SET text=excluded.text""", (change.list, change.store, change.text))
            elif active:
                db.execute("DELETE FROM notes WHERE list=? AND store=?", (change.list, change.store))
        return snapshot(db)


@app.middleware("http")
async def no_browser_cache(request: Request, call_next):
    response = await call_next(request)
    if not request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


app.mount("/", StaticFiles(directory=ROOT / "frontend", html=True))
