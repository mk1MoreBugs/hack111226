# ЯсноПросто

B2B-платформа управляемой воронки внедрения ИИ: от «боли» бизнеса до подтверждённого
кейса. Заказчик описывает проблему, платформа формирует ТЗ и целевые KPI, подбирает
ИИ-исполнителей с объяснением выбора, а оплата уходит только после приёмки результата
через эскроу.

---

## Что делает платформа

Ключевой сценарий — путь заказчика от первого описания проблемы до подтверждённого
результата:

1. **Диагностика** — опросник из 9 вопросов (роль, отрасль, цель, боль, текущий
   процесс, данные, ограничения, KPI, бюджет) превращается в структурированную
   заявку: черновик ТЗ, целевые KPI и бюджет внедрения.
2. **Публикация заявки** — заказчик публикует задачу в каталог (или сохраняет
   черновик).
3. **Умный подбор** — рекомендательная система ранжирует исполнителей и объясняет,
   почему именно этот кандидат подходит.
4. **Выбор и тестовый запуск** — заказчик назначает исполнителя, создаётся пилотный прект с дорожной
   картой: этапы, транши, целевые KPI.
5. **Кейс** — подтверждённый результат пополняет портфолио исполнителя и влияет на
   его позицию в будущих подборках.

---

## Роли и кабинеты

| Кабинет | Путь | Что умеет |
|---|---|---|
| Главная / каталог | `/` | Витрина активных задач и исполнителей, рейтинг, верификация |
| Кабинет заказчика | `/customer` | Диагностика, заявки (Черновик → Опубликован → Исполнитель выбран → В работе → Завершено), подбор, внедрения, эскроу, споры |
| Кабинет исполнителя | `/performer` | Лента задач, отклики, проекты, портфолио, калибровка, обучение |
| Сотрудник платформы | `/operator` | Воронка с конверсией по стадиям, журнал событий (аудит), все внедрения площадки, разбор споров |
| Профиль исполнителя | `/profile/[id]` | Публичная карточка: портфолио, KPI, отзывы |

Навигация — в левой панели `AppShell` (на мобильных — нижняя панель).

---

## Ключевые возможности

### Диагностика
Опросник из 9 шагов (`frontend/lib/diagnostics.ts` — интерфейс,
`backend/app/modules/diagnostic` — домен и API). Ответы формируют
`diagnostic_profile`: отрасль, боль, черновик ТЗ, ожидаемый эффект и целевые KPI.
На базе профиля заказчик публикует заявку или сохраняет черновик.

По умолчанию диагностика — **детерминированный заглушечный агент**
(`StubDiagnosticAgent`), а не внешняя LLM.

### Умный подбор (`matching`)

```
normalize + TF-IDF (char n-gram) → filter → score → calibrate → diversify
→ explain → self-check
```

- **8 компонентов скоринга**: `semantic`, `domain`, `evidence`, `systems`,
  `commercial`, `trust`, `availability`, `responsiveness`.
- **3 весовых профиля в движке**: `balanced`, `cheap`, `quality`.
  В интерфейсе заказчика пока доступны три: `balanced`, `cheap`, `quality`.
- Каждый кандидат получает не только балл, но и **объяснение**: компоненты, плюсы,
  минусы, предупреждения, контрфактуалы и ссылки на подтверждающие кейсы.
- **Self-check** проверяет согласованность объяснения с результатом, а **diversifier**
  следит, чтобы подборка не состояла из одинаковых исполнителей.
- Скоринг детерминированный: без `random`/`now()`, дата снапшота берётся из данных.

### Портфолио и кейсы
Подтверждённые проекты становятся кейсами портфолио исполнителя с план/факт KPI.
Кейсы используются движком подбора как доказательная база (`evidence`) и показаны
на публичном профиле исполнителя.

---

## Технологический стек

Версии приведены по фактически установленным зависимостям (см.
`frontend/package-lock.json` и `backend/requirements.txt`).

**Backend** (`backend/`)

| Слой | Технологии |
|---|---|
| Язык | Python 3.14 |
| Фреймворк | FastAPI, Uvicorn/Gunicorn |
| ORM | SQLAlchemy 2.x (async), asyncpg |
| Миграции | Alembic |
| Валидация | Pydantic v2, pydantic-settings |
| Мэтчинг | scikit-learn (символьные n-граммы + TF-IDF) |
| БД | PostgreSQL 16 |

**Frontend** (`frontend/`)

| Слой | Технологии |
|---|---|
| Фреймворк | Next.js 15 (App Router), React 19 |
| Язык | TypeScript 5 |
| UI | MUI 9 + Emotion |
| Графики | Recharts 3 |

**Данные и инфраструктура**

- PostgreSQL 16 — основная БД платформы (контейнер `db`, образ `postgres:16-alpine`).
- Docker Compose для локального стека (`db`, `api`, `web`) и прод-сборки
  (`compose.prod.yaml`).

---

## Архитектура

Backend построен по модулям (`backend/app/modules/`). Модули разделены на слои:

- `domain/` — доменные правила и порты (интерфейсы);
- `infra/` — реализации портов (репозитории/адаптеры, движок, заглушки);
- `service.py` — use-case'ы;
- `schemas.py` — DTO/Pydantic-схемы;
- `router.py` — HTTP-слой (в части модулей — в подмодуле `cabinets`).

Модули: `diagnostic`, `matching`, `pilots_escrow`, `roadmap`, `sandbox`, `learning`,
`analytics`, `cabinets` (кабинеты заказчика/исполнителя/оператора).

Основные инварианты кода:

- правило — в сервисе/домене, SQL — в репозитории, HTTP — в роуте;
- границы слоёв не пересекают `dict`/`any`;
- одна транзакция на use-case, побочные эффекты — после коммита;
- ошибки типизированы и конвертируются в HTTP на границе.

---

## Структура репозитория

```
.
├── backend/
│   ├── app/
│   │   ├── core/            # конфиг, модели, ошибки, сессия, outbox, swagger, DI
│   │   ├── db/              # Base, session, registry
│   │   ├── modules/         # diagnostic, matching, pilots_escrow, roadmap,
│   │   │                    #   sandbox, learning, analytics, cabinets
│   │   ├── seed/            # idempotent seed: датасет, демо-лид
│   │   ├── static/          # self-hosted Swagger UI и favicon
│   │   └── main.py          # FastAPI-приложение
│   ├── alembic/             # миграции
│   ├── tests/               # pytest (движок + API через ASGITransport)
│   ├── scripts/             # утилита трассировки мэтчинга
│   ├── requirements.txt
│   └── Dockerfile
├── frontend/
│   ├── app/                 # страницы (page, customer, performer, operator, profile)
│   ├── components/          # AppShell, market, MatchingDialog, AiDiagnosticsDialog, …
│   ├── lib/                 # api, types, demoData, diagnostics, matching, theme, …
│   └── Dockerfile
├── supabase/
│   ├── schema.sql / seed.sql            # прикладная схема и сид
│   ├── contractors_v2.json              # датасет ИИ-исполнителей (источник правды)
│   ├── contractors_schema.sql / contractors_seed.sql   # сгенерировано из JSON
│   └── generate_sql.py                  # генератор SQL из contractors_v2.json
├── compose.yaml             # dev-стек: db + api + web (с autoreload)
└── compose.prod.yaml        # прод-сборка
```

> Каталог `supabase/` исторически создавался под Supabase, но сейчас хостинг не
> используется: схема накатывается в локальный Postgres из compose. Название
> каталога сохранено, чтобы не менять пути в Docker.

---

## Запуск

### Через Docker Compose

```bash
docker compose up --build
```

Первый запуск создаёт БД и применяет схему (`supabase/schema.sql` +
`supabase/seed.sql`). Далее правки подхватываются hot-reload'ом.

| Сервис | Адрес |
|---|---|
| Web (Next.js) | http://localhost:8080 |
| API (FastAPI) | http://localhost:8000 |
| Swagger UI | http://localhost:8000/api/v1/docs |
| Health | http://localhost:8000/health |
| PostgreSQL | localhost:5433 (внутри сети — `db:5432`) |

Заполнить демо-данными (датасет исполнителей, демо-лид):

```bash
docker compose exec api python -m app.seed
```

Сид идемпотентный, его можно перезапускать.

### Локальная разработка

Backend:

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Frontend:

```bash
cd frontend
npm install
npm run dev
```

Для работы frontend'а с локальным API задайте
`NEXT_PUBLIC_API_BASE_URL=http://localhost:8000` (см. `frontend/.env.local`).

---

## Тесты

```bash
# Backend: движок без БД + API-тесты на реальном Postgres из compose
cd backend
.venv/bin/python -m pytest -q

# Только движок мэтчинга (без БД)
.venv/bin/python -m pytest tests/test_golden.py tests/test_components.py -q

# Линтер
.venv/bin/ruff check app

# Frontend
cd frontend
npx tsc --noEmit
npx eslint .
```

Тесты покрывают:
- **компоненты** движка — фильтр, скорер, калибратор, диверсификатор, explainer;
- **API-сценарии** — подбор и назначение исполнителя через
  `httpx.AsyncClient + ASGITransport` и реальный Postgres (`app_test` из compose).
