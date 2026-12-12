# .agents — навыки проекта

Правила для AI-агентов и людей. Навык = `SKILL.md` (точка входа) +
модули, которые подгружаются по необходимости.

## Навыки

| Навык | Точка входа | Назначение |
|---|---|---|
| development | [skills/development/SKILL.md](skills/development/SKILL.md) | код: backend + frontend |
| testing | [skills/testing/SKILL.md](skills/testing/SKILL.md) | тест сценария демо |

## Общие модули

| Модуль | Содержание |
|---|---|
| [skills/development/shared/ARCHITECTURE.md](skills/development/shared/ARCHITECTURE.md) | слои, границы, контракты |
| [skills/development/shared/CLEAN_CODE.md](skills/development/shared/CLEAN_CODE.md) | принципы, размеры, имена, ошибки |

## Структура

```
.agents/
├── README.md
└── skills/
    ├── development/
    │   ├── SKILL.md
    │   ├── shared/               # ARCHITECTURE, CLEAN_CODE
    │   ├── backend/
    │   │   ├── PYTHON_STYLE.md
    │   │   ├── FASTAPI_LAYERS.md
    │   │   ├── DATABASE.md
    │   │   ├── DOCKER.md
    │   │   └── templates/        # Dockerfile, compose.yaml, base.py,
    │   │                         # alembic_env.py
    │   └── frontend/
    │       ├── TYPESCRIPT.md
    │       ├── VUE.md
    │       ├── PINIA.md
    │       └── API_LAYER.md
    └── testing/
        └── SKILL.md
```

`skills/` — обязательный уровень: goose ищет `SKILL.md` только в
`.agents/skills/<имя>/`.

## Правила поддержки

- **Правило живёт в одном месте.** Повтор запрещён: вместо копии —
  ссылка. Дубли расходуют контекст на каждой задаче.
- **Точка входа ≤ 100 строк**: инварианты + карта модулей + скоуп. Всё
  подробное — в модуль.
- **Модуль ≤ 120 строк**, одна тема.
- Ссылки между файлами — относительные и проверяемые.
- Правила держим в соответствии с фактическим кодом: после первых
  решений по стеку модули ревизуются, неприменимое удаляется.
- Меняешь правило — обнови карту модулей точки входа.
