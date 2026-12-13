#!/bin/sh
# Выполняется официальным entrypoint-ом образа nginx из /docker-entrypoint.d
# ДО старта самого nginx.
#
# Задача: подложить server-блок сайта.
#   * сертификата нет  -> только :80 (нужен, чтобы выпустить сертификат через ACME);
#   * сертификат есть  -> :80 (ACME + редирект) и :443 (прокси на web/api).
# Плейсхолдер @DOMAIN@ заменяется на значение переменной окружения DOMAIN.
set -eu

DOMAIN="${DOMAIN:-www.example.com}"
SITES=/etc/nginx/sites
CONFD=/etc/nginx/conf.d

mkdir -p "$CONFD"
# Дефолтный server из образа слушает 80 и перехватывал бы запросы.
rm -f "$CONFD/default.conf"

if [ -f "/etc/letsencrypt/live/$DOMAIN/fullchain.pem" ]; then
    echo "site-config: сертификат для $DOMAIN найден -> HTTP + HTTPS"
    sed "s/@DOMAIN@/$DOMAIN/g" "$SITES/site.ssl.conf" > "$CONFD/00-site.conf"
else
    echo "site-config: сертификата для $DOMAIN нет -> только HTTP (для выпуска через certbot)"
    sed "s/@DOMAIN@/$DOMAIN/g" "$SITES/site.http.conf" > "$CONFD/00-site.conf"
fi

# Раз в 6 часов перезагружаем nginx, чтобы подхватить продлённый сертификат
# без ручного `docker compose restart nginx`.
( while sleep 6h; do nginx -s reload 2>/dev/null || true; done ) &
