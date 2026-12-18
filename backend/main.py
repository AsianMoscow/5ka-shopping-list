import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal
from uuid import uuid4

from fastapi import FastAPI, Request, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, ConfigDict

ROOT = Path(__file__).resolve().parents[1]
DB = Path(os.getenv("LIST_DB", ROOT / "data/list.sqlite"))
DB.parent.mkdir(parents=True, exist_ok=True)
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)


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
    action: Literal["add", "edit", "toggle", "quantity", "delete", "restore"]
    items: list[Item] = Field(min_length=1, max_length=5000)


def trips(db):
    result = []
    for row in db.execute("SELECT id,finished_at,data FROM trips ORDER BY finished_at DESC,rowid DESC"):
        trip = json.loads(row["data"])
        trip.update(id=row["id"], finished_at=row["finished_at"])
        result.append(trip)
    return result


def snapshot(db):
    return {"items": [dict(row) for row in db.execute("SELECT * FROM items ORDER BY rowid")],
            "stores": [dict(row) for row in db.execute("SELECT id,name,badge FROM stores ORDER BY position,id")],
            "chips": [r[0] for r in db.execute("SELECT name FROM frequent ORDER BY hits DESC,rowid DESC LIMIT 10")],
            "trips": trips(db),
            "notes": {str(row["store"]): row["text"] for row in db.execute("SELECT store,text FROM notes ORDER BY store")}}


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
            valid = {row[0] for row in db.execute("SELECT id FROM stores")}
            for item in change.items:
                data = item.model_dump()
                if item.store not in valid:
                    data["store"] = 0
                if change.action in ("add", "restore"):
                    db.execute("""INSERT OR IGNORE INTO items(id,name,qty,unit,category,bought,store)
                                  VALUES(:id,:name,:qty,:unit,:category,:bought,:store)""", data)
                    if change.action == "add":
                        db.execute("""INSERT INTO frequent VALUES(:name,1)
                                      ON CONFLICT(name) DO UPDATE SET hits=hits+1""", data)
                elif change.action == "delete":
                    db.execute("DELETE FROM items WHERE id=:id", data)
                elif change.action == "toggle":
                    db.execute("UPDATE items SET bought=:bought WHERE id=:id", data)
                elif change.action == "quantity":
                    db.execute("UPDATE items SET qty=:qty WHERE id=:id", data)
                else:
                    # Older offline clients omit store. Preserve the current value.
                    if "store" not in item.model_fields_set:
                        data["store"] = None
                    db.execute("""UPDATE items SET name=:name,qty=:qty,unit=:unit,
                                  category=:category,store=COALESCE(:store,store) WHERE id=:id""", data)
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
                db.execute("UPDATE items SET store=0 WHERE store=?", (key,))
                db.execute("DELETE FROM notes WHERE store=?", (key,))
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


class TripChange(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    id: str = Field(min_length=1, max_length=50)
    action: Literal["finish", "delete_trip"]
    items: list[Item] = Field(default_factory=list, max_length=5000)
    trip: str = Field(default="", max_length=50)


@app.post("/api/trips")
def update_trip(change: TripChange, response: Response):
    response.headers["Cache-Control"] = "no-store"
    with database() as db:
        if db.execute("INSERT OR IGNORE INTO operations VALUES(?)", (change.id,)).rowcount:
            if change.action == "finish":
                stores = [dict(row) for row in db.execute("SELECT id,name,badge FROM stores ORDER BY position,id")]
                valid = {place["id"] for place in stores}
                notes = {row["store"]: row["text"] for row in db.execute("SELECT store,text FROM notes")}
                groups = []
                for place in [*stores, {"id": 0, "name": "Без магазина", "badge": "🛒"}]:
                    rows = [{"name": item.name, "qty": item.qty, "unit": item.unit,
                             "category": item.category, "bought": int(item.bought)}
                            for item in change.items
                            if (item.store if item.store in valid else 0) == place["id"]]
                    if rows:
                        group = {**place, "items": rows}
                        if place["id"] in notes:
                            group["note"] = notes[place["id"]]
                        groups.append(group)
                if groups:
                    finished = datetime.now(timezone.utc).isoformat(timespec="seconds")
                    db.execute("INSERT OR IGNORE INTO trips VALUES(?,?,?)",
                               (change.id, finished, json.dumps({"places": groups}, ensure_ascii=False)))
                    db.execute("DELETE FROM items")
                    db.execute("DELETE FROM notes")
            else:
                db.execute("DELETE FROM trips WHERE id=?", (change.trip,))
        return snapshot(db)


class NoteChange(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    id: str = Field(min_length=1, max_length=50)
    action: Literal["note_set", "note_delete"]
    store: int = Field(ge=0, le=2**53-1)
    text: str = Field(default="", max_length=200)


@app.post("/api/notes")
def update_note(change: NoteChange, response: Response):
    response.headers["Cache-Control"] = "no-store"
    with database() as db:
        if db.execute("INSERT OR IGNORE INTO operations VALUES(?)", (change.id,)).rowcount:
            valid = change.store == 0 or db.execute("SELECT 1 FROM stores WHERE id=?", (change.store,)).fetchone()
            if change.action == "note_set" and change.text and valid:
                db.execute("INSERT INTO notes VALUES(?,?) ON CONFLICT(store) DO UPDATE SET text=excluded.text",
                           (change.store, change.text))
            else:
                db.execute("DELETE FROM notes WHERE store=?", (change.store,))
        return snapshot(db)


@app.middleware("http")
async def no_browser_cache(request: Request, call_next):
    response = await call_next(request)
    if not request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


app.mount("/", StaticFiles(directory=ROOT / "frontend", html=True))
