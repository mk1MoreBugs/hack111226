# Деплой на VPS: docker compose + nginx + Let's Encrypt

Интернет → контейнер `nginx` (80/443) → `web` и `api` по именам сервисов внутри
compose-сети. Наружу опубликованы только 80/443, поэтому порт 8080 в файрволе
провайдера не нужен, а CORS и mixed content не возникают: у фронта и API один origin.

```
                       ┌──────────────── docker compose ────────────────┐
  :80 :443  ──────────►│ nginx (deploy/nginx/)                          │
                       │   /api/ /static/ /health /docs ─► api:8000     │
                       │   всё остальное ──────────────► web:3000       │
                       │ certbot: renew каждые 12ч ─► том certs         │
                       │ api:8000 ─► db:5432 (том db_data)              │
                       └────────────────────────────────────────────────┘
```

## 1. DNS (один раз)

A-записи `@` и `www` → IP VPS, AAAA удалить, если у сервера нет IPv6:

```bash
dig +short A yasnoprosto.ru @8.8.8.8     # должен быть IP VPS
dig +short AAAA yasnoprosto.ru @8.8.8.8  # должно быть пусто
```

## 2. Освободить 80/443 на хосте

Если на сервере остался nginx из прошлых инструкций — он займёт порты:

```bash
systemctl disable --now nginx 2>/dev/null || true
```

## 3. Запуск стека

```bash
cp .env.prod.example .env    # DOMAIN, NEXT_PUBLIC_API_BASE_URL, LETSENCRYPT_EMAIL, GIGA_API_KEY
docker compose -f compose.prod.yaml up -d --build
docker compose -f compose.prod.yaml ps

# демо-данные — только если том db_data создан впервые
docker compose -f compose.prod.yaml exec api python -m app.seed

curl -sI http://yasnoprosto.ru/__nginx_health | head -1   # 200
curl -sI http://yasnoprosto.ru/api/v1/docs | head -1      # 200
```

На этом шаге сайт уже открывается по HTTP (конфиг `site.http.conf`), сертификата
ещё нет — nginx подставляет его автоматически, когда файл появится.

## 4. Сертификат

```bash
./deploy/certbot/init-letsencrypt.sh
```

Скрипт проверит, что домен смотрит на этот сервер, запросит сертификат через
webroot-челлендж, перезапустит nginx (он сам выберет `site.ssl.conf`) и включит
автопродление.

Проверка:

```bash
curl -sI https://yasnoprosto.ru/health | head -1           # 200
curl -s  https://yasnoprosto.ru/health                     # {"status":"ok"}
curl -sI http://yasnoprosto.ru/ | head -2                  # 301 -> https
curl -s  https://yasnoprosto.ru/api/v1/docs | head -c 120   # HTML Swagger UI
```

## 5. Обновления кода

```bash
git pull
docker compose -f compose.prod.yaml up -d --build          # пересборка изменившихся сервисов
```

Если менялся только фронт или `.env` — `up -d --build web` (домен и прочие
`NEXT_PUBLIC_*` вшиваются в бандл на этапе сборки). После `up -d` nginx не нужно
перезапускать: имена `web`/`api` переразрешаются через Docker-DNS.

## Файлы

| Файл | Назначение |
|---|---|
| `compose.prod.yaml` | db, web, api, nginx, certbot |
| `.env.prod.example` | шаблон `.env` (`DOMAIN`, адрес API, почта LE) |
| `deploy/nginx/nginx.conf` | базовый конфиг контейнера nginx (gzip, логи, Docker-DNS, общие заголовки) |
| `deploy/nginx/entrypoint.sh` | выбирает HTTP- или HTTPS-server-блок при старте контейнера |
| `deploy/nginx/sites/site.http.conf` | :80 — ACME + прокси (используется до выпуска сертификата) |
| `deploy/nginx/sites/site.ssl.conf` | :80 редирект + :443 прокси (после выпуска) |
| `deploy/certbot/init-letsencrypt.sh` | первый выпуск сертификата |

## Частые поломки

- **`nginx: [emerg] cannot load certificate`** — лежит HTTPS-конфиг без сертификата.
  Entrypoint выбирает конфиг по наличию `fullchain.pem`; после выпуска нужен
  `docker compose restart nginx`.
- **`bind: address already in use` на :80** — на хосте работает свой nginx
  (см. шаг 2) или другой контейнер с опубликованным 80.
- **502 от nginx** — контейнер `api`/`web` не поднялся: `docker compose ps`,
  `docker compose logs -f api`.
- **Фронт стучится на `http://localhost:8000`** — не пересобрали `web` после
  смены `NEXT_PUBLIC_API_BASE_URL`.
- **Swagger без стилей** — потерялась `location /static/`.
- **Осталась AAAA-запись старого хостинга** — браузер уходит в IPv6 и сайт не открывается.
- **504 на шагах диагностики** — уменьшили `proxy_read_timeout` (нужно 180s для GigaChat).
