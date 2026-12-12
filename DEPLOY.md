# Деплой на VPS (демо)

Стек: `db` (Postgres 16) + `api` (FastAPI) + `web` (Next.js standalone).
Наружу открыты два порта: **8080** — сайт, **8000** — API.

## 0. Что должно быть на сервере

```bash
docker --version && docker compose version
```

Если Docker не установлен:

```bash
curl -fsSL https://get.docker.com | sh
```

## 1. Код на сервере

```bash
git clone --branch dev ssh://git@ssh.github.com:443/mk1MoreBugs/hack111226.git
cd hack111226
```

> Ветка `dev` — рабочая. Если переключились на `main`, проверьте, что там свежий код:
> `git log --oneline -1`.

## 2. Прод-окружение

```bash
cp .env.prod.example .env
nano .env
```

Замените `203.0.113.10` на публичный IP (или домен) сервера:

* `NEXT_PUBLIC_API_BASE_URL` — адрес **API**, который открывает браузер → `http://<IP>:8000`
* `CORS_ORIGINS` — адрес **сайта** → `["http://<IP>:8080"]`

## 3. Сборка и запуск

```bash
docker compose -f compose.prod.yaml up -d --build
docker compose -f compose.prod.yaml ps
```

Первый старт создаёт том `db_data` и накатывает `supabase/schema.sql` + `seed.sql`.

## 4. Демо-данные (обязательно)

Базовый SQL-сид даёт только роли/организации. Персоны, исполнители, заявки и
пилоты создаёт Python-сид:

```bash
docker compose -f compose.prod.yaml exec api python -m app.seed
```

Команда идемпотентна — можно запускать повторно.

## 5. Проверка

```bash
curl -s http://localhost:8000/health          # {"status":"ok"}
curl -s -o /dev/null -w '%{http_code}\n' http://localhost:8080/
```

С ноутбука (не с сервера):

* сайт: `http://<IP>:8080`
* Swagger: `http://<IP>:8000/api/v1/docs`

## 6. Файрвол

Открыть 8080 и 8000 (пример для ufw):

```bash
sudo ufw allow 22/tcp
sudo ufw allow 8080/tcp
sudo ufw allow 8000/tcp
sudo ufw enable
```

Если у облачного провайдера есть внешний файрвол/security group — те же два порта
нужно открыть и там.

## Обслуживание

```bash
# логи
docker compose -f compose.prod.yaml logs -f api web

# обновить код и пересобрать
git pull
docker compose -f compose.prod.yaml up -d --build

# полный сброс БД (демо-данные пересоздадутся из schema.sql + seed)
docker compose -f compose.prod.yaml down -v
docker compose -f compose.prod.yaml up -d --build
docker compose -f compose.prod.yaml exec api python -m app.seed
```

## Частые проблемы

| Симптом | Причина | Решение |
|---|---|---|
| Сайт открывается, но данные не грузятся, в консоли CORS | `CORS_ORIGINS` не содержит адрес сайта | поправить `.env`, `up -d` (api перезапустится) |
| Запросы уходят на `localhost:8000` | `NEXT_PUBLIC_API_BASE_URL` не передан в `build.args` / сборка старая | `docker compose -f compose.prod.yaml up -d --build web` |
| Пустые списки заявок/исполнителей | не выполнен шаг 4 | `exec api python -m app.seed` |
| Порт занят | на VPS уже слушает nginx/другой сервис | `sudo ss -tlnp \| grep -E ':8080\|:8000'` |
