# AI Funnel Platform

B2B-платформа управляемой воронки внедрения ИИ: от «боли» бизнеса до подтверждённого
кейса. Заказчик описывает проблему, AI собирает ТЗ и KPI, платформа подбирает
ИИ-исполнителей с объяснением, а оплата уходит только после приёмки результата через
эскроу.

---

## Что делает платформа

Ключевой сценарий — путь заказчика от первого описания проблемы до подтверждённого
результата:

1. **AI-диагностика** — 9 вопросов (роль, отрасль, цель, боль, текущий процесс,
   данные, ограничения, KPI, бюджет) превращаются в структурированную заявку:
   черновик ТЗ, целевые KPI и бюджет пилота.
2. **Публикация заявки** — заказчик публикует задачу в каталог.
3. **Умный подбор** — детерминированный движок ранжирует исполнителей и объясняет,
   почему именно этот кандидат подходит.
4. **Выбор и пилот** — заказчик назначает исполнителя, создаётся пилот с дорожной
   картой: этапы, транши, целевые KPI.
5. **Эскроу** — бюджет резервируется на площадке и высвобождается по траншам только
   после подтверждения KPI этапа.
6. **Кейс** — подтверждённый результат пополняет портфолио исполнителя и влияет на
   его позицию в будущих подборках.


---

## Роли и кабинеты

| Кабинет | Путь | Что умеет |
|---|---|---|
| Главная / каталог | `/` | Витрина активных задач и исполнителей, рейтинг, верификация |
| Кабинет заказчика | `/customer` | AI-диагностика, заявки, подбор, назначение исполнителя, пилоты, эскроу, споры |
| Кабинет исполнителя | `/performer` | Лента задач, отклики, проекты, портфолио, калибровка, обучение |
| Кабинет оператора | `/operator` | Воронка, журнал событий, все заявки и пилоты, разбор споров |
| Профиль исполнителя | `/profile/[id]` | Публичная карточка: портфолио, KPI, отзывы |

Навигация — в левой панели `AppShell` (на мобильных — нижняя панель).

---

## Ключевые возможности

### AI-диагностика
Вопросник из 9 шагов (`frontend/lib/diagnostics.ts`, `backend/app/modules/diagnostic`).
Ответы формируют `diagnostic_profile`: отрасль, боль, черновик ТЗ, ожидаемый эффект и
целевые KPI. На базе профиля заказчик публикует заявку или сохраняет черновик.

### Умный подбор (`matching`)

```
normalize + TF-IDF (char n-gram) → filter → score → calibrate → diversify
→ explain → self-check
```

- **8 компонентов скоринга**: `semantic`, `domain`, `evidence`, `systems`,
  `commercial`, `trust`, `availability`, `responsiveness`.
- **4 весовых профиля**: `balanced`, `cheap`, `fast`, `quality`.
- Каждый кандидат получает не только балл, но и **объяснение**: компоненты, плюсы,
  минусы, предупреждения, контрфактуалы и ссылки на подтверждающие кейсы.
- **Self-check** проверяет согласованность объяснения с результатом, а **diversifier**
  следит, чтобы подборка не состояла из одинаковых исполнителей.
- Скоринг детерминированный: без `random`/`now()`, дата снапшота берётся из данных.

### Эскроу и пилотные проекты (`pilots_escrow`)
Бюджет пилота резервируется на эскроу-счёте и делится на **транши** по этапам
дорожной карты. Транш высвобождается только после подтверждения KPI этапа
заказчиком. Поддерживаются операции `HOLD`, `RELEASE`, `REFUND` и журнал проводок.
Спорные этапы попадают в **споры**, которые разбирает оператор платформы.

### Портфолио и кейсы
Подтверждённые пилоты становятся кейсами портфолио исполнителя с план/факт KPI.
Кейсы используются движком подбора как доказательная база (`evidence`) и показаны
на публичном профиле исполнителя.

---

## Технологический стек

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
| Язык | TypeScript 5.7 |
| UI | Material UI v9 + Emotion |
| Графики | Recharts |

**Данные и инфраструктура**

- PostgreSQL 16 — основная БД платформы (контейнер `db`, образ `postgres:16-alpine`).
- Docker Compose для локального стека (`db`, `api`, `web`).

---

## Архитектура

Backend построен по модулям (`backend/app/modules/`), каждый модуль разделён на
слои:

- `domain/` — доменные правила и порты (интерфейсы);
- `infra/` — реализация портов (репозитории, движок, адаптеры);
- `service.py` — use-case'ы;
- `schemas.py` — DTO/Pydantic-схемы;
- `router.py` — HTTP-слой.

Модули: `diagnostic`, `matching`, `pilots_escrow`, `roadmap`, `sandbox`, `learning`,
`analytics`, `cabinets` (кабинеты заказчика/исполнителя/оператора).

Основные инварианты кода:

- правило — в сервисе/домене, SQL — в репозитории, HTTP — в роуте;
- границы слоёв не пересекают `dict`/`any`;
- одна транзакция на use-case, побочные эффекты — после коммита;
- ошибки типизированы и конвертируются в HTTP на границе.

Frontend — Next.js App Router + MUI. Демо работает «офлайн»: хук `useRemote`
прозрачно подставляет встроенные фикстуры (`frontend/lib/demoData.ts`), если шлюз
недоступен или вернул пустой список. API-клиент ходит в FastAPI через
`NEXT_PUBLIC_API_BASE_URL` и передаёт демо-персону заголовком `X-Demo-Persona`.

---

## Структура репозитория

```
.
├── backend/
│   ├── app/
│   │   ├── core/            # конфиг, модели, ошибки, сессия, outbox, swagger
│   │   ├── db/              # Base, session
│   │   ├── modules/         # diagnostic, matching, pilots_escrow, roadmap,
│   │   │                    #   sandbox, learning, analytics, cabinets
│   │   ├── seed/            # idempotent seed: базовые персоны, датасет, демо-лид
│   │   └── main.py          # FastAPI-приложение
│   ├── alembic/             # миграции
│   ├── tests/               # pytest (движок + API через ASGITransport)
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
├── compose.yaml             # dev-стек: db + api + web
└── compose.prod.yaml        # прод-сборка
```

---

## Запуск

### Через Docker Compose

```bash
docker compose up --build
```

Первый запуск создаёт БД и применяет схему (`supabase/schema.sql` + `supabase/seed.sql`).
Далее правки подхватываются hot-reload'ом.

| Сервис | Адрес |
|---|---|
| Web (Next.js) | http://localhost:8080 |
| API (FastAPI) | http://localhost:8000 |
| Swagger UI | http://localhost:8000/api/v1/docs |
| Health | http://localhost:8000/health |
| PostgreSQL | localhost:5433 (внутри сети — `db:5432`) |

Заполнить демо-данными (персоны, датасет исполнителей, демо-лид):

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
`NEXT_PUBLIC_API_BASE_URL=http://localhost:8000`.

---

## Тесты

```bash
# Backend (нужен Postgres из compose для API-тестов)
cd backend
.venv/bin/python -m pytest -q

# Только движок мэтчинга (без БД)
.venv/bin/python -m pytest tests/test_golden.py tests/test_components.py -q

# Линтер
.venv/bin/ruff check backend/app

# Frontend
cd frontend
npx tsc --noEmit
npx eslint .
```

Тесты покрывают:

- **golden-set** мэтчинга — ранжирование сверяется с эталоном из датасета
  (`precision@1`, `nDCG@3`);
- **компоненты** движка — фильтр, скорер, калибратор, диверсификатор, explainer;
- **API-сценарий** — назначение исполнителя через `httpx.AsyncClient + ASGITransport`
  и реальный Postgres.
