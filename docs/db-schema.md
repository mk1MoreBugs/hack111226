# Схема БД (28 таблиц)

Источники истины: `supabase/schema.sql` (DDL, накатывается при создании тома Postgres)
и ORM-модели `backend/app/core/models.py` + `backend/app/modules/*/models.py`.

## Нотация Mermaid `erDiagram`

| Символ | Значение |
|---|---|
| `A \|\|--o{ B` | у одной `A` — ноль или много `B` (у `B` ровно одна `A`) |
| `A \|o--o{ B` | `A` опциональна: FK в `B` может быть NULL |
| `A \|\|--o\| B` | связь 1:1 (в `B` UNIQUE FK) |
| `A }o--o{ B` | много-ко-многим (через join-таблицу) |
| текст после `:` | что означает связь («прогоны подбора») |

Читается слева направо: `LEADS ||--o{ MATCHINGS : "прогоны подбора"` — один лид,
много прогонов мэтчинга.

```mermaid
erDiagram
    %% ─────────── Идентичность и доступ ───────────
    USERS ||--o{ USER_ROLES : "имеет"
    ROLES ||--o{ USER_ROLES : "назначается"
    ORGANIZATIONS ||--o{ ORGANIZATION_MEMBERS : "состоит из"
    USERS ||--o{ ORGANIZATION_MEMBERS : "участник"
    ORGANIZATIONS ||--o| PERFORMER_PROFILES : "профиль исполнителя (1:1)"
    USERS ||--o{ MENTOR_MENTEE_LINKS : "наставник"
    USERS ||--o{ MENTOR_MENTEE_LINKS : "стажёр"
    ORGANIZATIONS |o--o{ MENTOR_MENTEE_LINKS : "в рамках орг."
    USERS ||--o{ DEMO_PERSONAS : "демо-персона"
    USERS |o--o{ FUNNEL_EVENTS : "актор"

    %% ─────────── Диагностика и лид ───────────
    USERS ||--o{ DIAGNOSTIC_SESSIONS : "заказчик"
    ORGANIZATIONS ||--o{ DIAGNOSTIC_SESSIONS : "от лица орг."
    DIAGNOSTIC_SESSIONS ||--o{ DIAGNOSTIC_MESSAGES : "сообщения"
    DIAGNOSTIC_SESSIONS ||--o| LEADS : "порождает лид (1:1)"
    ORGANIZATIONS ||--o{ LEADS : "клиент"
    USERS ||--o{ LEADS : "автор"

    %% ─────────── Мэтчинг и предложения ───────────
    LEADS ||--o{ MATCHINGS : "прогоны подбора"
    MATCHINGS ||--o{ MATCHING_CANDIDATES : "кандидаты"
    PERFORMER_PROFILES |o--o{ MATCHING_CANDIDATES : "исполнитель"
    MENTOR_MENTEE_LINKS |o--o{ MATCHING_CANDIDATES : "связка ментор+стажёр"
    LEADS ||--o{ PROPOSALS : "отклики"
    USERS ||--o{ PROPOSALS : "автор отклика"
    PERFORMER_PROFILES |o--o{ PROPOSALS : "от чьего имени"
    MENTOR_MENTEE_LINKS |o--o{ PROPOSALS : "связка"
    PERFORMER_PROFILES ||--o{ PORTFOLIO_CASES : "портфолио"
    PERFORMER_PROFILES ||--o{ PROFILE_CALIBRATIONS : "калибровки"

    %% ─────────── Пилоты, этапы, эскроу ───────────
    LEADS ||--o| PILOTS : "пилот (1:1)"
    PROPOSALS |o--o{ PILOTS : "по отклику"
    PERFORMER_PROFILES ||--o{ PILOTS : "исполнитель"
    MENTOR_MENTEE_LINKS |o--o{ PILOTS : "связка"
    PILOTS ||--o{ MILESTONES : "этапы"
    PILOTS ||--o| ESCROW_ACCOUNTS : "эскроу (1:1)"
    ORGANIZATIONS ||--o{ ESCROW_ACCOUNTS : "плательщик"
    ESCROW_ACCOUNTS ||--o{ ESCROW_LEDGER : "проводки"
    MILESTONES |o--o{ ESCROW_LEDGER : "транш"
    PILOTS ||--o{ DISPUTES : "споры"
    MILESTONES |o--o{ DISPUTES : "по этапу"
    USERS ||--o{ DISPUTES : "открыл"
    PILOTS |o--o{ PORTFOLIO_CASES : "кейс из пилота"
    MILESTONES |o--o{ PORTFOLIO_CASES : "по этапу"
    USERS |o--o{ PORTFOLIO_CASES : "ментор / стажёр"

    %% ─────────── Песочница ───────────
    SANDBOX_DATASETS ||--o{ SANDBOX_RUNS : "набор данных"
    PILOTS ||--o{ SANDBOX_RUNS : "прогоны"
    MILESTONES |o--o{ SANDBOX_RUNS : "по этапу"
    PERFORMER_PROFILES ||--o{ SANDBOX_RUNS : "исполнитель"
    SANDBOX_RUNS ||--o| SANDBOX_RUN_RESULTS : "результат (1:1)"
    SANDBOX_RUNS ||--o| SANDBOX_VALIDATIONS : "валидация (1:1)"

    %% ─────────── Обучение ───────────
    LEARNING_CARDS ||--o{ LEARNING_PROGRESS : "карточка"
    USERS ||--o{ LEARNING_PROGRESS : "прогресс"
    PILOTS |o--o{ LEARNING_PROGRESS : "привязка к пилоту"
```

## Группы таблиц

1. **Идентичность и доступ**: `roles`, `users`, `user_roles`, `organizations`,
   `organization_members`, `performer_profiles`, `mentor_mentee_links`,
   `demo_personas`, `funnel_events` (журнал домена + transactional outbox).
2. **Диагностика → лид**: `diagnostic_sessions`, `diagnostic_messages`, `leads`.
3. **Мэтчинг, отклики, портфолио**: `matchings`, `matching_candidates`,
   `proposals`, `portfolio_cases`, `profile_calibrations`.
4. **Пилоты, этапы, эскроу, споры**: `pilots`, `milestones`, `escrow_accounts`,
   `escrow_ledger`, `disputes`.
5. **Песочница**: `sandbox_datasets`, `sandbox_runs`, `sandbox_run_results`,
   `sandbox_validations`.
6. **Обучение**: `learning_cards`, `learning_progress`.

## Конвенции

- `RecordMixin` → `id UUID PK` (uuid7), `created_at`, `is_deleted` (soft delete).
- `UpdatedMixin` → `updated_at` (server_default + onupdate).
- Append-only журналы без soft delete: `diagnostic_messages`, `funnel_events`,
  `matching_candidates`, `escrow_ledger`, `sandbox_run_results`,
  `sandbox_validations`, `learning_progress`, `profile_calibrations`.
- Почти все FK — `ON DELETE CASCADE`; «мягкие» ссылки — `SET NULL`
  (`proposals→pilots`, `pilots→portfolio_cases`, `milestone_id` в
  ledger/disputes/sandbox_runs, `actor_user_id`).
- KPI, capability-профили, веса скоринга и снапшоты роадмапа — JSONB.

## Отдельный каталог датасета (не в рантайме)

`supabase/contractors_schema.sql` — 7 таблиц синтетического датасета
(`contractor_datasets`, `contractors`, `agent_systems`, `cases`, `sources`,
`matching_examples`, `implementation_references`). В compose не монтируется:
сид `backend/app/seed/contractors.py` читает `supabase/contractors_v2.json`
и раскладывает его в `organizations` / `performer_profiles` / `portfolio_cases`.
