import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Literal
from uuid import uuid4

from fastapi import FastAPI, Response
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


class Item(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    id: str = Field(min_length=1, max_length=50)
    name: str = Field(min_length=1, max_length=80)
    qty: float = Field(ge=0.01, le=99999)
    unit: Literal["шт", "кг", "г", "л", "мл", "уп", "связка"]
    category: int = Field(ge=0, le=10)
    bought: bool
    store: int = Field(default=0, ge=0, le=8)


class Change(BaseModel):
    id: str = Field(min_length=1, max_length=50)
    action: Literal["add", "edit", "toggle", "quantity", "delete", "restore"]
    items: list[Item] = Field(min_length=1, max_length=5000)


def snapshot(db):
    return {"items": [dict(row) for row in db.execute("SELECT * FROM items ORDER BY rowid")],
            "chips": [r[0] for r in db.execute("SELECT name FROM frequent ORDER BY hits DESC,rowid DESC LIMIT 10")]}


@app.get("/api/items")
def read(response: Response):
    response.headers["Cache-Control"] = "no-store"
    with database() as db:
        return snapshot(db)


@app.post("/api/items")
def apply(change: Change):
    # A phone may retry an offline operation after losing the response.
    with database() as db:
        if db.execute("INSERT OR IGNORE INTO operations VALUES(?)", (change.id,)).rowcount:
            for item in change.items:
                data = item.model_dump()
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


app.mount("/", StaticFiles(directory=ROOT / "frontend", html=True))
