# SPEC.md — Mini-SRM

Система автоматизации снабжения (закупок) для строительной компании.
Спецификация v1 — фиксируется до написания кода (spec-first).

> Статус документа: **на ревью (шаг 1)**. Код не пишется, пока этот файл не утверждён.

---

## 1. Назначение и границы

Mini-SRM автоматизирует цикл закупки материалов: от создания заявки заказчиком
до согласования, размещения заказа поставщику и подтверждения доставки.

**В границах v1:**
- Управление справочниками: поставщики, номенклатура (материалы).
- Заявки на закупку с позициями и полным жизненным циклом статусов.
- Заказы поставщикам (1 заявка → 1 заказ).
- Две роли (requester / approver), JWT-аутентификация, два сид-пользователя.
- Кэш справочника материалов в Redis, фоновый сводный отчёт (CSV), rate limiting.

**Вне границ v1 (осознанно):**
- Регистрация пользователей, восстановление пароля, refresh-токены.
- Multi-tenancy (одна компания).
- Мультивалютность (одна валюта — рубли, хранение в минорных единицах не требуется, см. §3).
- Разбиение заявки на несколько заказов / нескольких поставщиков.
- Прикрепление файлов, вложения, история изменений полей (аудит-лог) — кроме лога переходов статусов.

---

## 2. Роли и права

| Роль | Кодовое имя | Права |
|------|-------------|-------|
| Заказчик | `requester` | Создаёт/редактирует свои заявки в статусе `draft`; отправляет на согласование (`draft → pending_approval`); отзывает свою заявку (`pending_approval → draft`). Читает свои заявки и справочники. |
| Снабженец / руководитель | `approver` | Согласует/отклоняет заявки; создаёт заказы поставщикам; ведёт заявку по цепочке `approved → ordered → delivered → closed`. Управляет справочниками (CRUD поставщиков и материалов). Читает все заявки. Запускает генерацию отчёта. |

Правила видимости:
- `requester` видит **только свои** заявки (`author_id == current_user.id`).
- `approver` видит **все** заявки.

Матрица «кто какой переход выполняет» — в §6.

---

## 3. Доменная модель (сущности и поля)

Общие поля для всех таблиц: `id` (PK, BigInteger, autoincrement), `created_at`, `updated_at` (timestamptz, server default / onupdate).

### 3.1 User
| Поле | Тип | Ограничения | Описание |
|------|-----|-------------|----------|
| id | BigInt | PK | |
| email | str(255) | unique, not null | Логин |
| full_name | str(255) | not null | ФИО |
| hashed_password | str(255) | not null | bcrypt-хэш (никогда не отдаётся в API) |
| role | enum(`requester`,`approver`) | not null | Роль |
| is_active | bool | default true | |

### 3.2 Supplier (Поставщик)
| Поле | Тип | Ограничения | Описание |
|------|-----|-------------|----------|
| id | BigInt | PK | |
| name | str(255) | not null | Название |
| inn | str(12) | unique, not null | ИНН (10 или 12 цифр, валидация формата) |
| contact_person | str(255) | nullable | Контактное лицо |
| phone | str(32) | nullable | Телефон |
| email | str(255) | nullable | Email (валидация формата, если задан) |

### 3.3 Material (Номенклатура)
| Поле | Тип | Ограничения | Описание |
|------|-----|-------------|----------|
| id | BigInt | PK | |
| name | str(255) | not null | Название |
| unit | str(32) | not null | Единица измерения (шт, м, м², кг, м³, т …) |
| category | str(128) | not null, indexed | Категория |
| base_price | Numeric(14,2) | not null, >= 0 | Базовая цена за единицу |
| is_active | bool | default true | Скрытие из выбора без удаления |

> Кэшируется в Redis (см. §7).

### 3.4 PurchaseRequest (Заявка на закупку)
| Поле | Тип | Ограничения | Описание |
|------|-----|-------------|----------|
| id | BigInt | PK | |
| author_id | FK → User.id | not null | Автор (requester) |
| status | enum (см. §5) | not null, default `draft` | Текущий статус |
| comment | Text | nullable | Комментарий |
| rejection_reason | Text | nullable | Причина отклонения (обязательна при переходе в `rejected`) |
| items | relationship | | Список позиций (1..N) |

Инварианты:
- Отправка на согласование (`draft → pending_approval`) запрещена, если у заявки 0 позиций → 422.
- Позиции редактируются только в статусе `draft`.

### 3.5 RequestItem (Позиция заявки)
| Поле | Тип | Ограничения | Описание |
|------|-----|-------------|----------|
| id | BigInt | PK | |
| request_id | FK → PurchaseRequest.id | not null, ondelete CASCADE | |
| material_id | FK → Material.id | not null | |
| quantity | Numeric(14,3) | not null, > 0 | Количество |
| expected_price | Numeric(14,2) | not null, >= 0 | Ожидаемая цена за единицу |

Вычисляемое (не хранится): `line_total = quantity * expected_price`.

### 3.6 PurchaseOrder (Заказ поставщику)
| Поле | Тип | Ограничения | Описание |
|------|-----|-------------|----------|
| id | BigInt | PK | |
| request_id | FK → PurchaseRequest.id | unique, not null | 1↔1 с заявкой |
| supplier_id | FK → Supplier.id | not null | |
| approver_id | FK → User.id | not null | Кто создал заказ |
| order_date | date | not null, default today | |
| delivery_status | enum(`pending`,`shipped`,`delivered`) | default `pending` | Статус доставки |

> Заказ создаётся при переходе заявки `approved → ordered` (см. §6). Один заказ на одну заявку (unique constraint на `request_id`).

---

## 4. Отношения (ER, кратко)

```
User 1──N PurchaseRequest ──N RequestItem N──1 Material
                │
                │ 1──1
                ▼
          PurchaseOrder N──1 Supplier
```

- `User (requester)` — автор многих заявок.
- `PurchaseRequest` — содержит 1..N `RequestItem`; имеет 0..1 `PurchaseOrder`.
- `RequestItem` — ссылается на один `Material`.
- `PurchaseOrder` — ссылается на один `Supplier`, создаётся одним `User (approver)`.

---

## 5. Жизненный цикл заявки — ядро проекта

Статусы:
`draft → pending_approval → approved → ordered → delivered → closed`
плюс ветка: `pending_approval → rejected`.

```
 draft ──submit──▶ pending_approval ──approve──▶ approved ──place_order──▶ ordered
   ▲                    │                                                    │
   └──withdraw──────────┤                                                    │
                        │                                              mark_delivered
                        ▼                                                    ▼
                     rejected                                            delivered
                                                                             │
                                                                           close
                                                                             ▼
                                                                           closed
```

`rejected` и `closed` — **терминальные** (исходящих переходов нет).

### 5.1 Таблица разрешённых переходов (single source of truth)

Реализуется как явная структура данных (`dict[Status, dict[str, Transition]]`),
**не** набором `if`. Пример эталонной таблицы:

| Переход (action) | from | → to | Кто (роль) | Условия / побочные эффекты |
|------------------|------|------|-----------|----------------------------|
| `submit` | draft | pending_approval | requester (автор) | items ≥ 1, иначе 422 |
| `withdraw` | pending_approval | draft | requester (автор) | — |
| `approve` | pending_approval | approved | approver | — |
| `reject` | pending_approval | rejected | approver | `rejection_reason` обязателен, иначе 422 |
| `place_order` | approved | ordered | approver | Требуется тело с `supplier_id`; создаёт `PurchaseOrder` |
| `mark_delivered` | ordered | delivered | approver | Ставит `PurchaseOrder.delivery_status = delivered` |
| `close` | delivered | closed | approver | Терминальный |

Любая пара (from, action), которой нет в таблице → **409 Conflict**
с телом `{"detail": "Transition '<action>' from '<from>' to '<to>' is not allowed"}`.

Отдельно ведётся `StatusTransitionLog` (лог фактических переходов): `id, request_id, from_status, to_status, action, actor_id, created_at`. Нужен для отчёта и отладки.

### 5.2 Валидация — контракт сервиса
```
transition(request, action, actor, payload) ->
  1. lookup (request.status, action) в таблице; нет → 409
  2. проверка роли actor против таблицы; нет прав → 403
  3. проверка авторства (для requester-переходов) → 403
  4. проверка условий (items ≥ 1, rejection_reason, supplier_id) → 422
  5. применить побочные эффекты + сменить статус + записать лог (одна транзакция)
```

---

## 6. Матрица прав по переходам (сводно)

| Действие | requester | approver |
|----------|:---------:|:--------:|
| submit | ✅ (свои) | ❌ |
| withdraw | ✅ (свои) | ❌ |
| approve | ❌ | ✅ |
| reject | ❌ | ✅ |
| place_order | ❌ | ✅ |
| mark_delivered | ❌ | ✅ |
| close | ❌ | ✅ |

(Решение: весь «правый хвост» цикла — за approver. См. DECISIONS.md.)

---

## 7. Использование Redis

1. **Кэш справочника материалов.** `GET /materials` (и `GET /materials/{id}`) кэшируются под ключом `materials:list:<hash(query)>` / `materials:item:<id>`, TTL 300с. Любой мутирующий эндпоинт материалов (`POST/PUT/PATCH/DELETE /materials`) **инвалидирует** кэш (удаление ключей по префиксу `materials:*`).
2. **Фоновая задача — сводный отчёт (CSV).** `POST /reports/purchases` ставит задачу в RQ. Воркер агрегирует заказы/заявки за период, генерирует CSV, кладёт файл во временное хранилище и метаданные (`status`, `path`, `error`) в Redis под ключом `report:<job_id>`, TTL 1ч. Клиент опрашивает `GET /reports/{job_id}` (статус) и `GET /reports/{job_id}/download` (файл).
3. **Rate limiting.** На публичные эндпоинты (`POST /auth/login` и все запросы генерации отчётов) — лимит на основе Redis (например, `slowapi` или собственный счётчик с TTL). Дефолт: login — 10 req/min на IP; reports — 5 req/min на пользователя. Превышение → **429**.

---

## 8. API-эндпоинты

Базовый префикс: `/api/v1`. Все ответы — JSON (кроме download отчёта — `text/csv`).
Аутентификация: `Authorization: Bearer <JWT>` на всех эндпоинтах, кроме `/auth/login` и `/health`.

### Auth
| Метод | Путь | Роль | Описание |
|-------|------|------|----------|
| POST | `/auth/login` | — | Логин по email+password, возвращает `access_token` (JWT) |
| GET | `/auth/me` | любая | Текущий пользователь |

### Suppliers (справочник)
| Метод | Путь | Роль | Описание |
|-------|------|------|----------|
| GET | `/suppliers` | любая | Список (пагинация, поиск по name/inn) |
| GET | `/suppliers/{id}` | любая | Один поставщик |
| POST | `/suppliers` | approver | Создать |
| PUT | `/suppliers/{id}` | approver | Обновить |
| DELETE | `/suppliers/{id}` | approver | Удалить (409, если есть связанные заказы) |

### Materials (справочник, кэш)
| Метод | Путь | Роль | Описание |
|-------|------|------|----------|
| GET | `/materials` | любая | Список (фильтр по category, поиск, пагинация); **кэш** |
| GET | `/materials/{id}` | любая | Один материал; **кэш** |
| POST | `/materials` | approver | Создать; **инвалидация кэша** |
| PUT | `/materials/{id}` | approver | Обновить; **инвалидация кэша** |
| DELETE | `/materials/{id}` | approver | Мягкое удаление (`is_active=false`); **инвалидация кэша** |

### Purchase Requests
| Метод | Путь | Роль | Описание |
|-------|------|------|----------|
| GET | `/requests` | любая | Список с фильтром `?status=`, поиском, пагинацией. requester видит свои, approver — все |
| GET | `/requests/{id}` | любая | Заявка с позициями и заказом |
| POST | `/requests` | requester | Создать заявку (draft) с позициями |
| PUT | `/requests/{id}` | requester (автор) | Обновить заявку/позиции — **только в статусе draft**, иначе 409 |
| DELETE | `/requests/{id}` | requester (автор) | Удалить — только draft |
| POST | `/requests/{id}/transition` | по §6 | **Универсальный переход**: тело `{action, payload?}`. Валидация по таблице §5 |

> Переходы реализованы **одним** эндпоинтом `/transition` с полем `action`, а не набором URL вида `/approve`, `/reject` — чтобы вся логика проходила через единую таблицу переходов. (Альтернатива обсуждается в DECISIONS.md.)

### Purchase Orders
| Метод | Путь | Роль | Описание |
|-------|------|------|----------|
| GET | `/orders` | approver | Список заказов (фильтр по delivery_status) |
| GET | `/orders/{id}` | approver | Один заказ |

> Создание заказа происходит не напрямую, а через переход заявки `place_order` (§5). Обновление `delivery_status` — через переход `mark_delivered`.

### Reports (фоновые)
| Метод | Путь | Роль | Описание |
|-------|------|------|----------|
| POST | `/reports/purchases` | approver | Запуск генерации отчёта за период `{date_from, date_to}` → `{job_id}` (202). **Rate limited** |
| GET | `/reports/{job_id}` | approver | Статус задачи (`queued`/`started`/`finished`/`failed`) |
| GET | `/reports/{job_id}/download` | approver | Скачать CSV (404, если не готов) |

### Service
| Метод | Путь | Роль | Описание |
|-------|------|------|----------|
| GET | `/health` | — | Liveness (проверка БД + Redis) |

---

## 9. Стандарт ошибок

Единый формат: `{"detail": "<message>"}` (совместимо с FastAPI по умолчанию).

| Код | Когда |
|-----|-------|
| 400 | Некорректный запрос (битый JSON и т.п.) |
| 401 | Нет/невалидный JWT |
| 403 | Роль/авторство не позволяют действие |
| 404 | Ресурс не найден |
| 409 | **Недопустимый переход статуса**; удаление связанной сущности; редактирование не-draft |
| 422 | Нарушение бизнес-условия (нет позиций, нет rejection_reason, нет supplier_id) или ошибка валидации Pydantic |
| 429 | Превышен rate limit |

---

## 10. Структура проекта (предварительно)

```
mini-srm/
├── backend/
│   ├── app/
│   │   ├── api/            # роутеры (v1): auth, suppliers, materials, requests, orders, reports
│   │   ├── core/           # config, security (JWT), deps, rate_limit
│   │   ├── db/             # session (async), base
│   │   ├── models/         # SQLAlchemy 2.0 ORM
│   │   ├── schemas/        # Pydantic v2
│   │   ├── services/       # бизнес-логика: transitions.py (таблица!), materials_cache.py …
│   │   ├── workers/        # RQ задачи: reports.py
│   │   └── main.py
│   ├── alembic/
│   ├── tests/
│   ├── pyproject.toml      # ruff, зависимости
│   └── Dockerfile
├── frontend/               # React + TS + Vite + TanStack Query
│   ├── src/
│   └── Dockerfile
├── docker-compose.yml      # api, db, redis, web, worker
├── .env.example
├── .github/workflows/ci.yml
├── SPEC.md
├── DECISIONS.md
└── README.md
```

---

## 11. Зафиксированные технические решения (детали — в DECISIONS.md)

- Очередь задач: **RQ** (простота, минимум зависимостей).
- Формат отчёта: **CSV**.
- Связь заявка↔заказ: **1↔1** (unique на `PurchaseOrder.request_id`).
- Правый хвост жизненного цикла (`ordered → delivered → closed`): **весь за approver**.
- Деньги: `Numeric` в БД (не float), одна валюта, без хранения в копейках.
- Переходы: один эндпоинт `/transition` + декларативная таблица.

---

## 12. Открытые вопросы к ревью

1. Нужна ли пагинация с курсором или достаточно `limit/offset`? (предлагаю offset для простоты)
2. Достаточно ли CSV-отчёта с полями: `request_id, status, supplier, material, quantity, expected_price, line_total, order_date, delivery_status`? Или нужны агрегаты (итого по категориям/поставщикам)?
3. TTL кэша материалов 300с — ок?
4. Rate limit: значения 10/min (login) и 5/min (reports) — подходят?
5. Нужен ли `PATCH` для частичного обновления заявки, или достаточно `PUT`?
