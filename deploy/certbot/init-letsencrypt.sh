#!/usr/bin/env bash
# Первый выпуск сертификата Let's Encrypt для домена из .env.
# Запускать на сервере ОДИН раз, после того как A-запись домена указывает на VPS:
#
#   cp .env.prod.example .env   # DOMAIN, LETSENCRYPT_EMAIL
#   docker compose -f compose.prod.yaml up -d --build
#   ./deploy/certbot/init-letsencrypt.sh
#
# Дальше продлением занимается сервис certbot (раз в 12 часов), а nginx
# перезагружается сам и подхватывает новый сертификат.
set -euo pipefail

cd "$(dirname "$0")/../.."

if [ -f .env ]; then
    set -a
    # shellcheck disable=SC1091
    . ./.env
    set +a
fi

DOMAIN="${DOMAIN:?DOMAIN не задан в .env}"
EMAIL="${LETSENCRYPT_EMAIL:?LETSENCRYPT_EMAIL не задан в .env}"
COMPOSE="docker compose -f compose.prod.yaml"

echo "==> Проверяю, что $DOMAIN уже смотрит на этот сервер"
resolved="$(getent hosts "$DOMAIN" | awk '{print $1; exit}' || true)"
public="$(curl -fsS --max-time 10 https://api.ipify.org || true)"
echo "    $DOMAIN -> ${resolved:-<нет ответа DNS>}, этот сервер: ${public:-<неизвестен>}"
if [ -n "$resolved" ] && [ -n "$public" ] && [ "$resolved" != "$public" ]; then
    echo "!! A-запись ведёт не на этот сервер — сертификат не выпустится." >&2
    echo "   Исправьте DNS и дождитесь обновления (dig +short A $DOMAIN @8.8.8.8)." >&2
    exit 1
fi

echo "==> Поднимаю nginx на :80 (нужен для ACME-челленджа)"
$COMPOSE up -d nginx

echo "==> Запрашиваю сертификат"
$COMPOSE run --rm --entrypoint certbot certbot certonly \
    --webroot -w /var/www/certbot \
    -d "$DOMAIN" -d "www.$DOMAIN" \
    --email "$EMAIL" --agree-tos --no-eff-email --non-interactive

echo "==> Перезапускаю nginx с HTTPS-конфигом"
$COMPOSE restart nginx

echo "==> Включаю автопродление"
$COMPOSE up -d certbot

echo "==> Готово: https://$DOMAIN"
