# Модуль: TypeScript

## Инструменты

- `tsc --noEmit` со `strict: true`; проверка типов — в CI.
- ESLint `@typescript-eslint`: `any`, `enum`, `!`, пустой `catch` —
  ошибки.

Эти инструменты ловят почти всё. Руками остаётся одно: варианты (ответ
API, сообщения) — discriminated union, а не строка с договорённостью.
