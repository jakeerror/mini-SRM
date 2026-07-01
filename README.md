# Mini-SRM — система автоматизации снабжения

Небольшая система управления закупками для строительной компании: заявки на закупку
проходят полный жизненный цикл со строгой серверной валидацией переходов статусов,
согласованием, формированием заказов поставщикам и сводной отчётностью.

Pet-проект, показывающий полный цикл разработки по принципу **spec-first**: от
формализации требований ([SPEC.md](SPEC.md)) и доменной модели до production-ready
решения в контейнерах с тестами и CI/CD. Ключевые архитектурные решения и найденные
по ходу ошибки задокументированы в [DECISIONS.md](DECISIONS.md).

## Возможности

- **Жизненный цикл заявки** (ядро проекта): `draft → pending_approval → approved → ordered → delivered → closed` (+ `rejected`). Переходы валидируются **декларативной таблицей** на сервере — недопустимый переход отклоняется с кодом `409`.
- **Роли и права**: `requester` (создаёт/редактирует черновики, отправляет на согласование) и `approver` (согласует/отклоняет, создаёт заказы, ведёт до закрытия). JWT-аутентификация.
- **Справочники**: поставщики и номенклатура (материалы) с кэшированием в Redis и инвалидацией при изменении.
- **Фоновый отчёт**: сводный CSV-отчёт по закупкам за период считается в воркере (RQ) и отдаётся файлом.
- **Rate limiting** на логин и генерацию отчётов (Redis).
- **Фронтенд**: таблица заявок с фильтрами и поиском, форма создания с позициями, **канбан-доска с drag-and-drop** (перетаскивание = смена статуса через API), страница справочников.

## Технологический стек

| Слой | Технологии |
|------|-----------|
| Бэкенд | Python 3.12, FastAPI, SQLAlchemy 2.0 (async), Pydantic v2, Alembic |
| БД / кэш / очередь | PostgreSQL, Redis, RQ |
| Фронтенд | React 18, TypeScript (strict), Vite, TanStack Query, @dnd-kit |
| Инфраструктура | Docker, Docker Compose, nginx |
| Качество | pytest, ruff, ESLint, GitHub Actions |

## Архитектура

```mermaid
flowchart LR
    web["web (nginx + React SPA)"] -->|REST /api/v1| api["api (FastAPI/uvicorn)"]
    api --> db[("PostgreSQL")]
    api --> redis[("Redis")]
    api -->|enqueue| redis
    worker["worker (RQ)"] -->|jobs| redis
    worker --> db
```

- **api** — REST-API, бизнес-логика, слои роутеры → сервисы → модели.
- **worker** — фоновые задачи (генерация отчётов), тот же образ, что и `api`.
- **redis** — кэш справочника материалов, очередь RQ, хранилище результатов отчётов, счётчики rate limit.
- **web** — собранный React-бандл, отдаётся nginx; в браузере ходит на `api`.

### Жизненный цикл заявки

```mermaid
stateDiagram-v2
    [*] --> draft
    draft --> pending_approval: submit (requester)
    pending_approval --> draft: withdraw (requester)
    pending_approval --> approved: approve (approver)
    pending_approval --> rejected: reject (approver)
    approved --> ordered: place_order (approver)
    ordered --> delivered: mark_delivered (approver)
    delivered --> closed: close (approver)
    rejected --> [*]
    closed --> [*]
```

Единственный источник истины — таблица переходов в
[`backend/app/services/transitions.py`](backend/app/services/transitions.py).

## Скриншоты

Вход в систему:

![Страница входа](docs/screenshots/login.png)

Список заявок с фильтрами по статусу и поиском:

![Список заявок](docs/screenshots/requests.png)

Форма создания заявки с позициями:

![Создание заявки](docs/screenshots/request-create.png)

Канбан-доска — смена статуса перетаскиванием карточки:

![Канбан-доска](docs/screenshots/kanban.png)

Справочники (номенклатура и поставщики):

![Справочники](docs/screenshots/catalog.png)

## Быстрый старт (Docker Compose)

Требуется Docker с плагином Compose.

```bash
# 1. Подготовьте переменные окружения
cp .env.example .env
# отредактируйте JWT_SECRET (например: openssl rand -hex 32)

# 2. Поднимите всю систему
docker compose up --build
```

Что произойдёт: поднимутся PostgreSQL и Redis, `api` дождётся их готовности,
**применит миграции Alembic и засеет** двух пользователей и демо-данные, затем
запустятся сам API, воркер и веб.

| Сервис | URL |
|--------|-----|
| Веб-интерфейс | http://localhost:5173 |
| API + Swagger UI | http://localhost:8000/docs |
| Health-check | http://localhost:8000/api/v1/health |

### Демо-учётные записи

| Роль | Email | Пароль |
|------|-------|--------|
| Снабженец (approver) | `approver@example.com` | `password123` |
| Заказчик (requester) | `requester@example.com` | `password123` |

## Локальная разработка (без Docker)

Нужны запущенные PostgreSQL и Redis (или укажите свои DSN в переменных окружения).

**Бэкенд:**
```bash
cd backend
python -m venv .venv && source .venv/Scripts/activate   # Windows: .venv\Scripts\activate
pip install ".[dev]"
export JWT_SECRET=dev-secret DATABASE_URL=postgresql+asyncpg://srm:srm@localhost:5432/srm
alembic upgrade head
python -m app.seed
uvicorn app.main:app --reload
# воркер отчётов (в отдельном терминале):
rq worker -u redis://localhost:6379/0 reports
```

**Фронтенд:**
```bash
cd frontend
npm install
npm run dev   # http://localhost:5173
```

## Тесты и качество

```bash
# Бэкенд
cd backend
ruff check app tests
JWT_SECRET=test pytest -q        # тесты идут на sqlite, внешние сервисы не нужны

# Фронтенд
cd frontend
npm run lint
npm run build                    # tsc (strict) + vite build
```

Тесты покрывают таблицу переходов (включая запрет недопустимого перехода → 409),
роли/авторство (403), бизнес-правила (422), аутентификацию, справочники,
кэш материалов (через fakeredis) и генерацию отчёта.

## CI/CD

[GitHub Actions](.github/workflows/ci.yml) на каждый push/PR:

1. **backend** — `ruff` + `pytest`;
2. **frontend** — `eslint` + сборка;
3. **docker-build** — сборка всех образов (`docker compose build`).

## Основные API-эндпоинты

Полное описание — в Swagger UI (`/docs`). Кратко (префикс `/api/v1`):

| Метод | Путь | Описание |
|-------|------|----------|
| POST | `/auth/login` | Вход, выдача JWT |
| GET | `/requests` | Список заявок (фильтр `?status=`, поиск `?q=`) |
| POST | `/requests` | Создать заявку с позициями |
| POST | `/requests/{id}/transition` | Переход статуса (`{action, ...}`), валидация по таблице |
| GET/POST | `/materials`, `/suppliers` | Справочники (материалы кэшируются) |
| POST | `/reports/purchases` | Запустить фоновую генерацию CSV-отчёта |
| GET | `/reports/{job_id}/download` | Скачать готовый отчёт |

## Структура проекта

```
mini-srm/
├── backend/          # FastAPI: api/ services/ models/ schemas/ workers/ + alembic + tests
├── frontend/         # React + TS + Vite (pages/ components/ api/ auth/ lib/)
├── docker-compose.yml
├── .github/workflows/ci.yml
├── SPEC.md           # спецификация (доменная модель, таблица переходов, API)
├── DECISIONS.md      # журнал архитектурных решений и найденных багов
└── README.md
```

## Документация процесса

- [SPEC.md](SPEC.md) — зафиксированная спецификация (spec-first).
- [DECISIONS.md](DECISIONS.md) — ADR-решения и инциденты (переписанный код, найденные баги),
  например: несовместимость `passlib`/`bcrypt`, устаревшая связь в identity map,
  различия типов PK на sqlite/Postgres.
