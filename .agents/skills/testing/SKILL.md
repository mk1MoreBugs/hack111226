---
name: testing
description: >
  Правила тестов backend на хакатон: один тест на сценарий демо, через
  httpx.AsyncClient + ASGITransport и реальный Postgres из compose.
  Загружай перед написанием тестов.
---

# Тесты

Тесты пишутся только на сценарии, которые будут показаны на демо. Один
тест на сценарий, через `httpx.AsyncClient` + `ASGITransport` и реальный
Postgres из compose. Без моков своих сервисов, без xdist, без маркеров,
без фабрик — до третьего реального дубля.
