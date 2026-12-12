#!/usr/bin/env python3
"""Генератор SQL-скриптов для датасета синтетических ИИ-внедренцев.

Читает supabase/contractors_v2.json и создаёт:
  - supabase/contractors_schema.sql  (DDL: таблицы + индексы + RLS demo-политики)
  - supabase/contractors_seed.sql    (DML: идемпотентные INSERT ... ON CONFLICT DO NOTHING)

Ничего не применяет к БД — только пишет файлы.
"""
import json
import uuid
from pathlib import Path

BASE = Path(__file__).resolve().parent
SRC = BASE / "contractors_v2.json"
OUT_SCHEMA = BASE / "contractors_schema.sql"
OUT_SEED = BASE / "contractors_seed.sql"

NS = uuid.NAMESPACE_URL  # детерминированное пространство имён для uuid5


def uuid5_of(name: str) -> str:
    return str(uuid.uuid5(NS, name))


def sql_str(value) -> str:
    """SQL text literal (NULL-safe, стандартные строки: экранируем только ')."""
    if value is None:
        return "NULL"
    return "'" + value.replace("'", "''") + "'"


def jsonb_lit(value) -> str:
    """JSONB literal. json.dumps экранирует \n и \", дальше только кавычки SQL."""
    return sql_str(json.dumps(value, ensure_ascii=False)) + "::jsonb"


def sql_bool(value) -> str:
    return "true" if value else "false"


def sql_num(value) -> str:
    if value is None:
        return "NULL"
    return str(value)


def main():
    data = json.loads(SRC.read_text(encoding="utf-8"))

    dataset_id = data["dataset_id"]
    dataset_uuid = uuid5_of("dataset:" + dataset_id)

    # --- id-маппинги ---
    contractor_uuid = {c["id"]: uuid5_of("contractor:" + c["id"]) for c in data["contractors"]}
    agent_uuid = {a["id"]: uuid5_of("agent_system:" + a["id"]) for a in data["agent_systems"]}
    case_uuid = {c["id"]: uuid5_of("case:" + c["id"]) for c in data["cases"]}
    source_uuid = {s["id"]: uuid5_of("source:" + s["id"]) for s in data["sources"]}
    me_uuid = {m["id"]: uuid5_of("matching_example:" + m["id"]) for m in data["matching_examples"]}
    ref_uuid = {r["id"]: uuid5_of("implementation_reference:" + r["id"]) for r in data["implementation_references"]}

    # =========================================================================
    # DDL
    # =========================================================================
    ddl = []
    ddl.append("-- =============================================================================")
    ddl.append("-- Датасет синтетических ИИ-внедренцев (synthetic-ai-implementers-10-v2)")
    ddl.append("-- DDL: создание таблиц. Идемпотентно (create table if not exists).")
    ddl.append(f"-- Сгенерировано из {SRC.name}")
    ddl.append("-- =============================================================================")
    ddl.append("")
    ddl.append("begin;")
    ddl.append("")

    # contractor_datasets
    ddl.append("-- ---------------------------------------------------------------------------")
    ddl.append("-- contractor_datasets — метаданные набора данных")
    ddl.append("-- ---------------------------------------------------------------------------")
    ddl.append("create table if not exists contractor_datasets (")
    ddl.append("  id uuid primary key default gen_random_uuid(),")
    ddl.append("  schema_version text not null,")
    ddl.append("  dataset_id text not null unique,")
    ddl.append("  replaces_dataset_id text,")
    ddl.append("  created_at date not null,")
    ddl.append("  language text not null,")
    ddl.append("  is_synthetic boolean not null default true,")
    ddl.append("  demo_mode_required boolean not null default true,")
    ddl.append("  notice text,")
    ddl.append("  purpose text,")
    ddl.append("  evidence_policy jsonb not null default '{}'::jsonb")
    ddl.append(");")
    ddl.append("")

    # contractors
    ddl.append("-- ---------------------------------------------------------------------------")
    ddl.append("-- contractors — исполнители (ИИ-внедренцы)")
    ddl.append("-- ---------------------------------------------------------------------------")
    ddl.append("create table if not exists contractors (")
    ddl.append("  id uuid primary key default gen_random_uuid(),")
    ddl.append("  external_id text not null unique,")
    ddl.append("  dataset_id uuid not null references contractor_datasets(id) on delete cascade,")
    ddl.append("  display_name text not null,")
    ddl.append("  contractor_type text,")
    ddl.append("  legal_form text,")
    ddl.append("  professional_title text,")
    ddl.append("  about text,")
    ddl.append("  primary_department text,")
    ddl.append("  service_category text,")
    ddl.append("  experience_years integer,")
    ddl.append("  is_synthetic boolean not null default true,")
    ddl.append("  updated_at date,")
    ddl.append("  search_text text,")
    ddl.append("  location jsonb not null default '{}'::jsonb,")
    ddl.append("  languages jsonb not null default '[]'::jsonb,")
    ddl.append("  team jsonb not null default '{}'::jsonb,")
    ddl.append("  expertise jsonb not null default '{}'::jsonb,")
    ddl.append("  pricing jsonb not null default '{}'::jsonb,")
    ddl.append("  availability jsonb not null default '{}'::jsonb,")
    ddl.append("  delivery jsonb not null default '{}'::jsonb,")
    ddl.append("  quality jsonb not null default '{}'::jsonb,")
    ddl.append("  security_and_deployment jsonb not null default '{}'::jsonb,")
    ddl.append("  handover jsonb not null default '{}'::jsonb,")
    ddl.append("  communication jsonb not null default '{}'::jsonb,")
    ddl.append("  support jsonb not null default '{}'::jsonb,")
    ddl.append("  verification jsonb not null default '{}'::jsonb,")
    ddl.append("  contacts jsonb not null default '{}'::jsonb,")
    ddl.append("  business_processes jsonb not null default '[]'::jsonb,")
    ddl.append("  portfolio_case_ids jsonb not null default '[]'::jsonb,")
    ddl.append("  source_ids jsonb not null default '[]'::jsonb,")
    ddl.append("  agent_system_ids jsonb not null default '[]'::jsonb")
    ddl.append(");")
    ddl.append("create index if not exists idx_contractors_dataset_id on contractors(dataset_id);")
    ddl.append("create index if not exists idx_contractors_primary_department on contractors(primary_department);")
    ddl.append("create index if not exists idx_contractors_service_category on contractors(service_category);")
    ddl.append("")

    # agent_systems
    ddl.append("-- ---------------------------------------------------------------------------")
    ddl.append("-- agent_systems — ИИ-агенты/системы, которые внедряет исполнитель")
    ddl.append("-- ---------------------------------------------------------------------------")
    ddl.append("create table if not exists agent_systems (")
    ddl.append("  id uuid primary key default gen_random_uuid(),")
    ddl.append("  external_id text not null unique,")
    ddl.append("  contractor_id uuid not null references contractors(id) on delete cascade,")
    ddl.append("  name text not null,")
    ddl.append("  department text,")
    ddl.append("  trigger text,")
    ddl.append("  llm_role text,")
    ddl.append("  automation_role text,")
    ddl.append("  unavailable_information_policy text,")
    ddl.append("  is_synthetic boolean not null default true,")
    ddl.append("  workflow_steps jsonb not null default '[]'::jsonb,")
    ddl.append("  tools_and_connections jsonb not null default '[]'::jsonb,")
    ddl.append("  human_control jsonb not null default '[]'::jsonb,")
    ddl.append("  acceptance_checks jsonb not null default '[]'::jsonb,")
    ddl.append("  implementation_reference_ids jsonb not null default '[]'::jsonb")
    ddl.append(");")
    ddl.append("create index if not exists idx_agent_systems_contractor_id on agent_systems(contractor_id);")
    ddl.append("")

    # cases
    ddl.append("-- ---------------------------------------------------------------------------")
    ddl.append("-- cases — кейсы внедрения (портфолио)")
    ddl.append("-- ---------------------------------------------------------------------------")
    ddl.append("create table if not exists cases (")
    ddl.append("  id uuid primary key default gen_random_uuid(),")
    ddl.append("  external_id text not null unique,")
    ddl.append("  contractor_id uuid not null references contractors(id) on delete cascade,")
    ddl.append("  dataset_id uuid not null references contractor_datasets(id) on delete cascade,")
    ddl.append("  is_synthetic boolean not null default true,")
    ddl.append("  client_name text,")
    ddl.append("  client_label text,")
    ddl.append("  industry text,")
    ddl.append("  department text,")
    ddl.append("  title text,")
    ddl.append("  problem text,")
    ddl.append("  before_state text,")
    ddl.append("  after_state text,")
    ddl.append("  solution text,")
    ddl.append("  personal_contribution text,")
    ddl.append("  duration_days integer,")
    ddl.append("  implementation_cost_rub numeric(14,2),")
    ddl.append("  recurring_cost_rub_per_month numeric(14,2),")
    ddl.append("  finished_at date,")
    ddl.append("  evaluation_period text,")
    ddl.append("  items_per_month integer,")
    ddl.append("  time_actor text,")
    ddl.append("  estimated_capacity_gain_hours_per_month numeric(12,2),")
    ddl.append("  cash_savings_verified boolean not null default false,")
    ddl.append("  result_note text,")
    ddl.append("  in_operation_in_demo_story boolean not null default false,")
    ddl.append("  real_verification_status text,")
    ddl.append("  demo_evidence_stage text,")
    ddl.append("  agent_system_ids jsonb not null default '[]'::jsonb,")
    ddl.append("  agent_workflow jsonb not null default '{}'::jsonb,")
    ddl.append("  delivered_systems jsonb not null default '[]'::jsonb,")
    ddl.append("  recurring_cost_components jsonb not null default '{}'::jsonb,")
    ddl.append("  comparison jsonb not null default '{}'::jsonb,")
    ddl.append("  metrics jsonb not null default '[]'::jsonb,")
    ddl.append("  economics jsonb not null default '{}'::jsonb,")
    ddl.append("  limitations jsonb not null default '[]'::jsonb,")
    ddl.append("  source_ids jsonb not null default '[]'::jsonb,")
    ddl.append("  implementation_reference_ids jsonb not null default '[]'::jsonb")
    ddl.append(");")
    ddl.append("create index if not exists idx_cases_contractor_id on cases(contractor_id);")
    ddl.append("create index if not exists idx_cases_department on cases(department);")
    ddl.append("")

    # sources
    ddl.append("-- ---------------------------------------------------------------------------")
    ddl.append("-- sources — источники/подтверждения")
    ddl.append("-- ---------------------------------------------------------------------------")
    ddl.append("create table if not exists sources (")
    ddl.append("  id uuid primary key default gen_random_uuid(),")
    ddl.append("  external_id text not null unique,")
    ddl.append("  contractor_id uuid not null references contractors(id) on delete cascade,")
    ddl.append("  case_id uuid references cases(id) on delete set null,")
    ddl.append("  is_synthetic boolean not null default true,")
    ddl.append("  source_type text,")
    ddl.append("  source_url text,")
    ddl.append("  created_at date,")
    ddl.append("  text text,")
    ddl.append("  real_verification_status text")
    ddl.append(");")
    ddl.append("create index if not exists idx_sources_contractor_id on sources(contractor_id);")
    ddl.append("create index if not exists idx_sources_case_id on sources(case_id);")
    ddl.append("")

    # matching_examples
    ddl.append("-- ---------------------------------------------------------------------------")
    ddl.append("-- matching_examples — примеры мэтчинга (тестовые запросы)")
    ddl.append("-- ---------------------------------------------------------------------------")
    ddl.append("create table if not exists matching_examples (")
    ddl.append("  id uuid primary key default gen_random_uuid(),")
    ddl.append("  external_id text not null unique,")
    ddl.append("  request text not null,")
    ddl.append("  relevant_demo_ids jsonb not null default '[]'::jsonb,")
    ddl.append("  checks jsonb not null default '[]'::jsonb,")
    ddl.append("  expected_ranking_is_not_hardcoded boolean not null default false")
    ddl.append(");")
    ddl.append("")

    # implementation_references
    ddl.append("-- ---------------------------------------------------------------------------")
    ddl.append("-- implementation_references — эталонные материалы по внедрению")
    ddl.append("-- ---------------------------------------------------------------------------")
    ddl.append("create table if not exists implementation_references (")
    ddl.append("  id uuid primary key default gen_random_uuid(),")
    ddl.append("  external_id text not null unique,")
    ddl.append("  title text not null,")
    ddl.append("  url text,")
    ddl.append("  role text,")
    ddl.append("  does_not_verify_synthetic_clients_or_results boolean not null default true")
    ddl.append(");")
    ddl.append("")

    # RLS demo policies (matching existing schema.sql style)
    ddl.append("-- ---------------------------------------------------------------------------")
    ddl.append("-- Demo RLS policy: permissive (demo only). Replace with real policies in prod.")
    ddl.append("-- ---------------------------------------------------------------------------")
    ddl.append("do $$")
    ddl.append("declare t text;")
    ddl.append("begin")
    ddl.append("  for t in select unnest(array[")
    ddl.append("    'contractor_datasets','contractors','agent_systems','cases',")
    ddl.append("    'sources','matching_examples','implementation_references'")
    ddl.append("  ]) loop")
    ddl.append("    execute format('alter table public.%I enable row level security', t);")
    ddl.append("    execute format('create policy \"demo_all_%s\" on public.%I for all using (true) with check (true)', t, t);")
    ddl.append("  end loop;")
    ddl.append("end $$;")
    ddl.append("")
    ddl.append("commit;")
    ddl.append("")

    OUT_SCHEMA.write_text("\n".join(ddl), encoding="utf-8")

    # =========================================================================
    # DML
    # =========================================================================
    dml = []
    dml.append("-- =============================================================================")
    dml.append("-- Датасет синтетических ИИ-внедренцев (synthetic-ai-implementers-10-v2)")
    dml.append("-- DML: идемпотентные INSERT (ON CONFLICT DO NOTHING).")
    dml.append(f"-- Сгенерировано из {SRC.name}")
    dml.append("-- Требует предварительного применения contractors_schema.sql")
    dml.append("-- =============================================================================")
    dml.append("")
    dml.append("begin;")
    dml.append("")

    # 1. contractor_datasets
    dml.append("-- contractor_datasets")
    dml.append("insert into contractor_datasets")
    dml.append("  (id, schema_version, dataset_id, replaces_dataset_id, created_at, language,")
    dml.append("   is_synthetic, demo_mode_required, notice, purpose, evidence_policy)")
    dml.append("values")
    dml.append("  (" + ", ".join([
        sql_str(dataset_uuid),
        sql_str(data["schema_version"]),
        sql_str(data["dataset_id"]),
        sql_str(data.get("replaces_dataset_id")),
        sql_str(data["created_at"]),
        sql_str(data["language"]),
        sql_bool(data["is_synthetic"]),
        sql_bool(data["demo_mode_required"]),
        sql_str(data.get("notice")),
        sql_str(data.get("purpose")),
        jsonb_lit(data.get("evidence_policy", {})),
    ]) + ")")
    dml.append("on conflict (dataset_id) do nothing;")
    dml.append("")

    # 2. contractors
    dml.append("-- contractors")
    dml.append("insert into contractors")
    dml.append("  (id, external_id, dataset_id, display_name, contractor_type, legal_form,")
    dml.append("   professional_title, about, primary_department, service_category, experience_years,")
    dml.append("   is_synthetic, updated_at, search_text, location, languages, team, expertise,")
    dml.append("   pricing, availability, delivery, quality, security_and_deployment, handover,")
    dml.append("   communication, support, verification, contacts, business_processes,")
    dml.append("   portfolio_case_ids, source_ids, agent_system_ids)")
    dml.append("values")
    rows = []
    for c in data["contractors"]:
        vals = [
            sql_str(contractor_uuid[c["id"]]),
            sql_str(c["id"]),
            sql_str(dataset_uuid),
            sql_str(c.get("display_name")),
            sql_str(c.get("contractor_type")),
            sql_str(c.get("legal_form")),
            sql_str(c.get("professional_title")),
            sql_str(c.get("about")),
            sql_str(c.get("primary_department")),
            sql_str(c.get("service_category")),
            sql_num(c.get("experience_years")),
            sql_bool(c.get("is_synthetic", True)),
            sql_str(c.get("updated_at")),
            sql_str(c.get("search_text")),
            jsonb_lit(c.get("location", {})),
            jsonb_lit(c.get("languages", [])),
            jsonb_lit(c.get("team", {})),
            jsonb_lit(c.get("expertise", {})),
            jsonb_lit(c.get("pricing", {})),
            jsonb_lit(c.get("availability", {})),
            jsonb_lit(c.get("delivery", {})),
            jsonb_lit(c.get("quality", {})),
            jsonb_lit(c.get("security_and_deployment", {})),
            jsonb_lit(c.get("handover", {})),
            jsonb_lit(c.get("communication", {})),
            jsonb_lit(c.get("support", {})),
            jsonb_lit(c.get("verification", {})),
            jsonb_lit(c.get("contacts", {})),
            jsonb_lit(c.get("business_processes", [])),
            jsonb_lit(c.get("portfolio_case_ids", [])),
            jsonb_lit(c.get("source_ids", [])),
            jsonb_lit(c.get("agent_system_ids", [])),
        ]
        rows.append("  (" + ", ".join(vals) + ")")
    dml.append(",\n".join(rows))
    dml.append("on conflict (external_id) do nothing;")
    dml.append("")

    # 3. agent_systems
    dml.append("-- agent_systems")
    dml.append("insert into agent_systems")
    dml.append("  (id, external_id, contractor_id, name, department, trigger, llm_role,")
    dml.append("   automation_role, unavailable_information_policy, is_synthetic, workflow_steps,")
    dml.append("   tools_and_connections, human_control, acceptance_checks, implementation_reference_ids)")
    dml.append("values")
    rows = []
    for a in data["agent_systems"]:
        vals = [
            sql_str(agent_uuid[a["id"]]),
            sql_str(a["id"]),
            sql_str(contractor_uuid[a["contractor_id"]]),
            sql_str(a.get("name")),
            sql_str(a.get("department")),
            sql_str(a.get("trigger")),
            sql_str(a.get("llm_role")),
            sql_str(a.get("automation_role")),
            sql_str(a.get("unavailable_information_policy")),
            sql_bool(a.get("is_synthetic", True)),
            jsonb_lit(a.get("workflow_steps", [])),
            jsonb_lit(a.get("tools_and_connections", [])),
            jsonb_lit(a.get("human_control", [])),
            jsonb_lit(a.get("acceptance_checks", [])),
            jsonb_lit(a.get("implementation_reference_ids", [])),
        ]
        rows.append("  (" + ", ".join(vals) + ")")
    dml.append(",\n".join(rows))
    dml.append("on conflict (external_id) do nothing;")
    dml.append("")

    # 4. cases
    dml.append("-- cases")
    dml.append("insert into cases")
    dml.append("  (id, external_id, contractor_id, dataset_id, is_synthetic, client_name,")
    dml.append("   client_label, industry, department, title, problem, before_state, after_state,")
    dml.append("   solution, personal_contribution, duration_days, implementation_cost_rub,")
    dml.append("   recurring_cost_rub_per_month, finished_at, evaluation_period, items_per_month,")
    dml.append("   time_actor, estimated_capacity_gain_hours_per_month, cash_savings_verified,")
    dml.append("   result_note, in_operation_in_demo_story, real_verification_status,")
    dml.append("   demo_evidence_stage, agent_system_ids, agent_workflow, delivered_systems,")
    dml.append("   recurring_cost_components, comparison, metrics, economics, limitations,")
    dml.append("   source_ids, implementation_reference_ids)")
    dml.append("values")
    rows = []
    for c in data["cases"]:
        vals = [
            sql_str(case_uuid[c["id"]]),
            sql_str(c["id"]),
            sql_str(contractor_uuid[c["contractor_id"]]),
            sql_str(dataset_uuid),
            sql_bool(c.get("is_synthetic", True)),
            sql_str(c.get("client_name")),
            sql_str(c.get("client_label")),
            sql_str(c.get("industry")),
            sql_str(c.get("department")),
            sql_str(c.get("title")),
            sql_str(c.get("problem")),
            sql_str(c.get("before_state")),
            sql_str(c.get("after_state")),
            sql_str(c.get("solution")),
            sql_str(c.get("personal_contribution")),
            sql_num(c.get("duration_days")),
            sql_num(c.get("implementation_cost_rub")),
            sql_num(c.get("recurring_cost_rub_per_month")),
            sql_str(c.get("finished_at")),
            sql_str(c.get("evaluation_period")),
            sql_num(c.get("items_per_month")),
            sql_str(c.get("time_actor")),
            sql_num(c.get("estimated_capacity_gain_hours_per_month")),
            sql_bool(c.get("cash_savings_verified", False)),
            sql_str(c.get("result_note")),
            sql_bool(c.get("in_operation_in_demo_story", False)),
            sql_str(c.get("real_verification_status")),
            sql_str(c.get("demo_evidence_stage")),
            jsonb_lit(c.get("agent_system_ids", [])),
            jsonb_lit(c.get("agent_workflow", {})),
            jsonb_lit(c.get("delivered_systems", [])),
            jsonb_lit(c.get("recurring_cost_components", {})),
            jsonb_lit(c.get("comparison", {})),
            jsonb_lit(c.get("metrics", [])),
            jsonb_lit(c.get("economics", {})),
            jsonb_lit(c.get("limitations", [])),
            jsonb_lit(c.get("source_ids", [])),
            jsonb_lit(c.get("implementation_reference_ids", [])),
        ]
        rows.append("  (" + ", ".join(vals) + ")")
    dml.append(",\n".join(rows))
    dml.append("on conflict (external_id) do nothing;")
    dml.append("")

    # 5. sources
    dml.append("-- sources")
    dml.append("insert into sources")
    dml.append("  (id, external_id, contractor_id, case_id, is_synthetic, source_type,")
    dml.append("   source_url, created_at, text, real_verification_status)")
    dml.append("values")
    rows = []
    for s in data["sources"]:
        case_fk = case_uuid[s["case_id"]] if s.get("case_id") else None
        vals = [
            sql_str(source_uuid[s["id"]]),
            sql_str(s["id"]),
            sql_str(contractor_uuid[s["contractor_id"]]),
            sql_str(case_fk),
            sql_bool(s.get("is_synthetic", True)),
            sql_str(s.get("source_type")),
            sql_str(s.get("source_url")),
            sql_str(s.get("created_at")),
            sql_str(s.get("text")),
            sql_str(s.get("real_verification_status")),
        ]
        rows.append("  (" + ", ".join(vals) + ")")
    dml.append(",\n".join(rows))
    dml.append("on conflict (external_id) do nothing;")
    dml.append("")

    # 6. matching_examples
    dml.append("-- matching_examples")
    dml.append("insert into matching_examples")
    dml.append("  (id, external_id, request, relevant_demo_ids, checks,")
    dml.append("   expected_ranking_is_not_hardcoded)")
    dml.append("values")
    rows = []
    for m in data["matching_examples"]:
        vals = [
            sql_str(me_uuid[m["id"]]),
            sql_str(m["id"]),
            sql_str(m.get("request")),
            jsonb_lit(m.get("relevant_demo_ids", [])),
            jsonb_lit(m.get("checks", [])),
            sql_bool(m.get("expected_ranking_is_not_hardcoded", False)),
        ]
        rows.append("  (" + ", ".join(vals) + ")")
    dml.append(",\n".join(rows))
    dml.append("on conflict (external_id) do nothing;")
    dml.append("")

    # 7. implementation_references
    dml.append("-- implementation_references")
    dml.append("insert into implementation_references")
    dml.append("  (id, external_id, title, url, role,")
    dml.append("   does_not_verify_synthetic_clients_or_results)")
    dml.append("values")
    rows = []
    for r in data["implementation_references"]:
        vals = [
            sql_str(ref_uuid[r["id"]]),
            sql_str(r["id"]),
            sql_str(r.get("title")),
            sql_str(r.get("url")),
            sql_str(r.get("role")),
            sql_bool(r.get("does_not_verify_synthetic_clients_or_results", True)),
        ]
        rows.append("  (" + ", ".join(vals) + ")")
    dml.append(",\n".join(rows))
    dml.append("on conflict (external_id) do nothing;")
    dml.append("")

    dml.append("commit;")
    dml.append("")

    OUT_SEED.write_text("\n".join(dml), encoding="utf-8")

    print("Wrote", OUT_SCHEMA, OUT_SCHEMA.stat().st_size, "bytes")
    print("Wrote", OUT_SEED, OUT_SEED.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
