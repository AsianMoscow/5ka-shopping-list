# Контекст проекта

Краткая выжимка для ИИ-агентов. Читай вместе с [TASKS.md](TASKS.md); подробности — в [README.md](README.md) и [AGENTS.md](AGENTS.md).

_Обновлено: 2026-12-18_

## Что это

«Мои покупки» — мобильный PWA-сайт с общими списками покупок. У каждого списка свой hash и ссылка `/#/list/<hash>`, статус (`planning`, `shopping`, `done`), товары и записки. Русский интерфейс, светлая тёплая зелёная тема, без авторизации и аккаунтов; все списки публичны.

## Текущее состояние

- Production работает: <https://5ka.big-black.store> (HTTPS Let's Encrypt, редирект с HTTP через Caddy).
- Служба `5ka` слушает `127.0.0.1:8000`, база `/var/lib/shopping/list.sqlite`. Схема v10: таблица `lists`, товары и записки привязаны к hash списка; `trips` перенесены в завершённые списки; места `stores` общие, записки `notes(list, store)`. В v8 стандартные значки мест 5–7 заменены на логотипы (`magnit`, `magnitcos`, `kb`), добавлено место Wildberries (ID 12, `wildberries`); в v9 значки мест 3 и 9 заменены на `pyaterochka` и `pharmacy`; v10 добавляет `items.image`, таблицы `catalog` и `catalog_import`, файлы фото в `catalog/` рядом с БД. Пользовательские значки не перезаписываются.
- Репозиторий публичный, ветка `main`, remote `origin` — <https://github.com/AsianMoscow/5ka-shopping-list>.
- Мобильный тест `tests/mobile.py` проходит.

## Архитектура

- `frontend/` — vanilla HTML/CSS/JS без сборщика; шрифт Manrope, Twemoji, иллюстрации и SVG-логотипы и значки мест (`ozon.svg`, `kb.svg`, `magnit.svg`, `magnit-cosmetics.svg`, `wildberries.svg`, `pyaterochka.svg`, `pharmacy.svg`) локальные. Логотипы подключаются через `logoBadges`/`badgeHtml` в `app.js`.
- `frontend/version.js` — единый источник версии приложения (сейчас `1.5.1`), показывается в «О приложении»; `frontend/sw.js` — кэш `shopping-<версия>` (`shopping-1.5.1`), network-first с офлайн-фолбэком. При каждом изменении приложения повышать версию и записывать в `CHANGELOG.md`. Статика отдаётся с `Cache-Control: no-store`.
- Главная `#/lists` показывает все списки со статусами, созданием и карточками (`#homeLists`); у каждой карточки кнопки «Открыть» и «Скопировать ссылку». При входе без hash открывается главная; ссылка `#/list/<hash>` сразу открывает список. Надпись «Мои покупки» в шапке — ссылка `.brand` на главную. После удаления списка открывается главная. Если списков нет, главная показывает предложение создать первый. Кнопка копирования ссылки в списке — иконка `#copyLink` в шапке.
- Статусы: `planning` (редактирование), `shopping` («Иду в магазин», общий режим отметок), `done` (только просмотр и повтор). «Завершить покупки» переводит в `done`, сохраняет товары, записки и снимок мест в `lists.places`. «Повторить покупки» создаёт новый список в `planning`.
- `frontend/app.js` — интерфейс, разбор ввода, оптимистичные изменения, очередь в `localStorage` (`basket-v2`, ключ `current-list`), синхронизация раз в 5 секунд при видимой вкладке. Операции очереди помечены `resource` (`item`, `list`, `store`, `note`).
- `backend/main.py` — FastAPI + `sqlite3`; таблицы `items`, `frequent`, `operations`, `stores`, `lists`, `notes`, `catalog`, `catalog_import`; `GET /api/items`, идемпотентные `POST /api/items`, `POST /api/lists`, `POST /api/stores`, `POST /api/notes`; каталог: `GET /api/catalog`, `POST /api/catalog/import` (CORS для 5ka.ru), `GET /catalog-img/<файл>`.
- Каталог 5ka: кнопка `#catalogBtn` у поля ввода, окно `#catalogDialog` (поиск, категории, фото), импорт через `frontend/catalog-collector.js` в браузере на 5ka.ru и диалог `#catalogImport`. Фото товара (`item.image` = `/catalog-img/...`) хранится в офлайн-кэше `catalog-images` service worker.
- Записки к группам живут один поход: в активном списке редактируются, при завершении сохраняются в списке, при очистке списка удаляются.
- `deploy/5ka.service` — systemd-служба от пользователя `opencode`; `deploy/Caddyfile` — блок сайта для Caddy.

## Где что менять

| Задача | Файлы |
| --- | --- |
| Интерфейс, стили, поведение | `frontend/index.html`, `frontend/style.css`, `frontend/app.js` |
| Версия приложения | `frontend/version.js`, `CHANGELOG.md` |
| Офлайн-кэш | `frontend/sw.js` |
| API, валидация, SQLite | `backend/main.py` |
| Деплой и прокси | `deploy/5ka.service`, `deploy/Caddyfile` |
| Тесты | `tests/mobile.py` |
| Документация | `README.md`, `CONTEXT.md`, `TASKS.md`, `AGENTS.md` |

## Ключевые инварианты

- Каждое изменение — коммит в `main` и `git push origin main`.
- Операции API идемпотентны по `id`; действия товаров: `add`, `edit`, `toggle`, `quantity`, `delete`, `restore`; списков: `create`, `rename`, `set_status`, `delete`; статусы: `planning`, `shopping`, `done`. Завершённый список и его записки только для чтения.
- Пользовательский текст в HTML экранируется через `safe()` либо выводится через `textContent`.
- Схема БД меняется миграцией через `PRAGMA user_version`; production-базу не удалять и не резервировать.
- Порты 80/443 заняты Caddy; сайт `cz1.big-black.store` в `/etc/caddy/Caddyfile` трогать нельзя.
- Не коммитить `.venv/`, `data/`, SQLite, ключи и логи.

## Production

- Сервер: `195.181.210.161`, проект: `/opt/projects/5ka`.
- Установленная служба: `/etc/systemd/system/5ka.service`; логи: `journalctl -u 5ka -n 50 --no-pager`.
- Конфиг Caddy: `/etc/caddy/Caddyfile`; проверка: `caddy validate --config /etc/caddy/Caddyfile`.
- В текущем окружении root-команды выполняются через `ssh -F /tmp/opencode/5ka_ssh_config 5ka-vps`.
- Базу товаров не резервировать, в том числе перед миграциями и деплоем. После изменения бэкенда перезапускать `5ka`.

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

- 2026-12-19 — исправлен сборщик каталога (заголовки 5ka API, повторы, пропуск проблемных категорий), версия 1.5.1, кэш `shopping-1.5.1`.
- 2026-12-19 — каталог 5ka с поиском, фото товаров и браузерным сборщиком, схема БД v10, версия 1.5.0, кэш `shopping-1.5.1`.
- 2026-12-19 — логотип Пятёрочки и зелёный крест со змеёй для Аптеки, схема БД v9, версия 1.4.0, кэш `shopping-1.5.1`.
- 2026-12-19 — оригинальные логотипы КБ, Магнит, Магнит Косметик, Wildberries; место Wildberries, схема БД v8, версия 1.3.0, кэш `shopping-1.5.1`.
- 2026-12-19 — главная со всеми списками, ссылка «Мои покупки» на главную, кнопка ссылки на карточках, версия 1.2.0, кэш `shopping-1.5.1`.
- 2026-12-18 — главная снова открывает текущий список, все списки в меню, ссылка в шапке, версия 1.1.1, кэш `shopping-1.5.1`.
- 2026-12-18 — отдельные списки с hash и ссылками, три статуса, экран «Все списки», повтор и снимок мест, схема БД v7, `basket-v2`, версия 1.1.0, кэш `shopping-1.5.1`.
- 2026-12-18 — версия приложения 1.0.0 в «О приложении», `frontend/version.js`, `CHANGELOG.md`.
- 2026-12-18 — окно «О приложении», файл `LICENSE`.
- 2026-12-18 — запрет браузерного кэша оболочки и автообновление service worker.
- 2026-12-18 — записки к группам, места «Прочее» и Ozon, история покупок.

## Известные ограничения

- Нет авторизации: любой посетитель может читать и менять списки, зная адрес сайта; hash не является защитой доступа.
- При одновременном редактировании одного поля побеждает последняя пришедшая запись.
- Рекомендуется одна вкладка приложения на устройство; офлайн-очередь хранится в `localStorage` и не синхронизируется между вкладками.

## Как обновлять

- Обновляй этот файл после значимых изменений: состояние, архитектуру, команды, ограничения.
- Держи файл кратким; подробности выноси в `README.md` и `AGENTS.md`.
- Актуальные задачи и статусы веди в [TASKS.md](TASKS.md).
