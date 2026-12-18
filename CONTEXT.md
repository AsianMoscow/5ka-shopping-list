# Контекст проекта

Краткая выжимка для ИИ-агентов. Читай вместе с [TASKS.md](TASKS.md); подробности — в [README.md](README.md) и [AGENTS.md](AGENTS.md).

_Обновлено: 2026-12-18_

## Что это

«Мои покупки» — мобильный PWA-сайт с одним общим списком покупок. Русский интерфейс, светлая тёплая зелёная тема, без авторизации и аккаунтов.

## Текущее состояние

- Production работает: <https://5ka.big-black.store> (HTTPS Let's Encrypt, редирект с HTTP через Caddy).
- Служба `5ka` слушает `127.0.0.1:8000`, база `/var/lib/shopping/list.sqlite`, схема v5. Места в `stores` редактируются через `POST /api/stores`, история походов хранится в `trips` и управляется через `POST /api/trips`; всё идёт через общую офлайн-очередь. Группы по порядку мест, затем 0 без места и купленное.
- Репозиторий публичный, ветка `main`, remote `origin` — <https://github.com/AsianMoscow/5ka-shopping-list>.
- Мобильный тест `tests/mobile.py` проходит.

## Архитектура

- `frontend/` — vanilla HTML/CSS/JS без сборщика; шрифт Manrope, Twemoji и иллюстрации локальные.
- `frontend/sw.js` — кэш `shopping-v10`; при изменении статики поднимать `version`. Иконки товаров выбирает `productIcon`, у места `badge` — готовый или свой эмодзи.
- «Иду в магазин» скрывает ввод и подсказки. Режим хранится локально (`shopping-mode`), пустой список возвращает редактирование.
- `frontend/app.js` — интерфейс, категории и разбор ввода, оптимистичные изменения, очередь в `localStorage` (`basket-v1`), синхронизация раз в 5 секунд при видимой вкладке.
- `backend/main.py` — FastAPI + `sqlite3`; таблицы `items`, `frequent`, `operations`, `stores`, `trips`; `GET /api/items`, идемпотентные `POST /api/items`, `POST /api/stores`, `POST /api/trips`; статика отдаётся из `frontend/`.
- История: «Завершить покупки» сохраняет весь список снимком по местам и очищает текущий список; «История покупок» показывает походы, позволяет посмотреть состав, повторить покупки и удалить поход. Названия и значки мест в походе фиксируются на момент завершения.
- `deploy/5ka.service` — systemd-служба от пользователя `opencode`; `deploy/Caddyfile` — блок сайта для Caddy.

## Где что менять

| Задача | Файлы |
| --- | --- |
| Интерфейс, стили, поведение | `frontend/index.html`, `frontend/style.css`, `frontend/app.js` |
| Офлайн-кэш | `frontend/sw.js` |
| API, валидация, SQLite | `backend/main.py` |
| Деплой и прокси | `deploy/5ka.service`, `deploy/Caddyfile` |
| Тесты | `tests/mobile.py` |
| Документация | `README.md`, `CONTEXT.md`, `TASKS.md`, `AGENTS.md` |

## Ключевые инварианты

- Каждое изменение — коммит в `main` и `git push origin main`.
- Операции API идемпотентны по `id`; действия товаров: `add`, `edit`, `toggle`, `quantity`, `delete`, `restore`; действий истории: `finish`, `delete_trip`.
- Пользовательский текст в HTML экранируется через `safe()` либо выводится через `textContent`.
- Схема БД меняется миграцией через `PRAGMA user_version`; production-базу не удалять.
- Порты 80/443 заняты Caddy; сайт `cz1.big-black.store` в `/etc/caddy/Caddyfile` трогать нельзя.
- Не коммитить `.venv/`, `data/`, SQLite, ключи и логи.

## Production

- Сервер: `195.181.210.161`, проект: `/opt/projects/5ka`.
- Установленная служба: `/etc/systemd/system/5ka.service`; логи: `journalctl -u 5ka -n 50 --no-pager`.
- Конфиг Caddy: `/etc/caddy/Caddyfile`; проверка: `caddy validate --config /etc/caddy/Caddyfile`.
- В текущем окружении root-команды выполняются через `ssh -F /tmp/opencode/5ka_ssh_config 5ka-vps`.
- Базу товаров не резервировать, в том числе перед миграциями и деплоем.

## Команды

```sh
# Разработка (не занимать порт 8000)
LIST_DB=/tmp/list.sqlite EXAMPLES=1 .venv/bin/python -m uvicorn backend.main:app --host 127.0.0.1 --port 8001

# Тесты
LD_LIBRARY_PATH=/tmp/opencode/libs/usr/lib/x86_64-linux-gnu .venv/bin/python tests/mobile.py

# Проверка production
curl -fsS https://5ka.big-black.store/api/items
```

## Последние изменения

- 2026-12-18 — places «Прочее» и Ozon с локальным логотипом, схема БД v5, кэш `shopping-v10`.
- 2026-12-18 — «Очистить список» подтверждается диалогом.
- 2026-12-18 — добавлена история покупок: завершение похода, просмотр, повтор и удаление, схема БД v4.
- 2026-12-18 — сайт развёрнут, репозиторий опубликован, добавлены правила ИИ-агентов, контекст и трекер задач.

## Известные ограничения

- Нет авторизации: любой посетитель может менять список.
- При одновременном редактировании одного поля побеждает последняя пришедшая запись.
- Рекомендуется одна вкладка приложения на устройство; офлайн-очередь хранится в `localStorage` и не синхронизируется между вкладками.

## Как обновлять

- Обновляй этот файл после значимых изменений: состояние, архитектуру, команды, ограничения.
- Держи файл кратким; подробности выноси в `README.md` и `AGENTS.md`.
- Актуальные задачи и статусы веди в [TASKS.md](TASKS.md).
