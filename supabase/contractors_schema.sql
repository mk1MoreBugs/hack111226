-- =============================================================================
-- Датасет синтетических ИИ-внедренцев (synthetic-ai-implementers-10-v2)
-- DDL: создание таблиц. Идемпотентно (create table if not exists).
-- Сгенерировано из contractors_v2.json
-- =============================================================================

begin;

-- ---------------------------------------------------------------------------
-- contractor_datasets — метаданные набора данных
-- ---------------------------------------------------------------------------
create table if not exists contractor_datasets (
  id uuid primary key default gen_random_uuid(),
  schema_version text not null,
  dataset_id text not null unique,
  replaces_dataset_id text,
  created_at date not null,
  language text not null,
  is_synthetic boolean not null default true,
  demo_mode_required boolean not null default true,
  notice text,
  purpose text,
  evidence_policy jsonb not null default '{}'::jsonb
);

-- ---------------------------------------------------------------------------
-- contractors — исполнители (ИИ-внедренцы)
-- ---------------------------------------------------------------------------
create table if not exists contractors (
  id uuid primary key default gen_random_uuid(),
  external_id text not null unique,
  dataset_id uuid not null references contractor_datasets(id) on delete cascade,
  display_name text not null,
  contractor_type text,
  legal_form text,
  professional_title text,
  about text,
  primary_department text,
  service_category text,
  experience_years integer,
  is_synthetic boolean not null default true,
  updated_at date,
  search_text text,
  location jsonb not null default '{}'::jsonb,
  languages jsonb not null default '[]'::jsonb,
  team jsonb not null default '{}'::jsonb,
  expertise jsonb not null default '{}'::jsonb,
  pricing jsonb not null default '{}'::jsonb,
  availability jsonb not null default '{}'::jsonb,
  delivery jsonb not null default '{}'::jsonb,
  quality jsonb not null default '{}'::jsonb,
  security_and_deployment jsonb not null default '{}'::jsonb,
  handover jsonb not null default '{}'::jsonb,
  communication jsonb not null default '{}'::jsonb,
  support jsonb not null default '{}'::jsonb,
  verification jsonb not null default '{}'::jsonb,
  contacts jsonb not null default '{}'::jsonb,
  business_processes jsonb not null default '[]'::jsonb,
  portfolio_case_ids jsonb not null default '[]'::jsonb,
  source_ids jsonb not null default '[]'::jsonb,
  agent_system_ids jsonb not null default '[]'::jsonb
);
create index if not exists idx_contractors_dataset_id on contractors(dataset_id);
create index if not exists idx_contractors_primary_department on contractors(primary_department);
create index if not exists idx_contractors_service_category on contractors(service_category);

-- ---------------------------------------------------------------------------
-- agent_systems — ИИ-агенты/системы, которые внедряет исполнитель
-- ---------------------------------------------------------------------------
create table if not exists agent_systems (
  id uuid primary key default gen_random_uuid(),
  external_id text not null unique,
  contractor_id uuid not null references contractors(id) on delete cascade,
  name text not null,
  department text,
  trigger text,
  llm_role text,
  automation_role text,
  unavailable_information_policy text,
  is_synthetic boolean not null default true,
  workflow_steps jsonb not null default '[]'::jsonb,
  tools_and_connections jsonb not null default '[]'::jsonb,
  human_control jsonb not null default '[]'::jsonb,
  acceptance_checks jsonb not null default '[]'::jsonb,
  implementation_reference_ids jsonb not null default '[]'::jsonb
);
create index if not exists idx_agent_systems_contractor_id on agent_systems(contractor_id);

-- ---------------------------------------------------------------------------
-- cases — кейсы внедрения (портфолио)
-- ---------------------------------------------------------------------------
create table if not exists cases (
  id uuid primary key default gen_random_uuid(),
  external_id text not null unique,
  contractor_id uuid not null references contractors(id) on delete cascade,
  dataset_id uuid not null references contractor_datasets(id) on delete cascade,
  is_synthetic boolean not null default true,
  client_name text,
  client_label text,
  industry text,
  department text,
  title text,
  problem text,
  before_state text,
  after_state text,
  solution text,
  personal_contribution text,
  duration_days integer,
  implementation_cost_rub numeric(14,2),
  recurring_cost_rub_per_month numeric(14,2),
  finished_at date,
  evaluation_period text,
  items_per_month integer,
  time_actor text,
  estimated_capacity_gain_hours_per_month numeric(12,2),
  cash_savings_verified boolean not null default false,
  result_note text,
  in_operation_in_demo_story boolean not null default false,
  real_verification_status text,
  demo_evidence_stage text,
  agent_system_ids jsonb not null default '[]'::jsonb,
  agent_workflow jsonb not null default '{}'::jsonb,
  delivered_systems jsonb not null default '[]'::jsonb,
  recurring_cost_components jsonb not null default '{}'::jsonb,
  comparison jsonb not null default '{}'::jsonb,
  metrics jsonb not null default '[]'::jsonb,
  economics jsonb not null default '{}'::jsonb,
  limitations jsonb not null default '[]'::jsonb,
  source_ids jsonb not null default '[]'::jsonb,
  implementation_reference_ids jsonb not null default '[]'::jsonb
);
create index if not exists idx_cases_contractor_id on cases(contractor_id);
create index if not exists idx_cases_department on cases(department);

-- ---------------------------------------------------------------------------
-- sources — источники/подтверждения
-- ---------------------------------------------------------------------------
create table if not exists sources (
  id uuid primary key default gen_random_uuid(),
  external_id text not null unique,
  contractor_id uuid not null references contractors(id) on delete cascade,
  case_id uuid references cases(id) on delete set null,
  is_synthetic boolean not null default true,
  source_type text,
  source_url text,
  created_at date,
  text text,
  real_verification_status text
);
create index if not exists idx_sources_contractor_id on sources(contractor_id);
create index if not exists idx_sources_case_id on sources(case_id);

-- ---------------------------------------------------------------------------
-- matching_examples — примеры мэтчинга (тестовые запросы)
-- ---------------------------------------------------------------------------
create table if not exists matching_examples (
  id uuid primary key default gen_random_uuid(),
  external_id text not null unique,
  request text not null,
  relevant_demo_ids jsonb not null default '[]'::jsonb,
  checks jsonb not null default '[]'::jsonb,
  expected_ranking_is_not_hardcoded boolean not null default false
);

-- ---------------------------------------------------------------------------
-- implementation_references — эталонные материалы по внедрению
-- ---------------------------------------------------------------------------
create table if not exists implementation_references (
  id uuid primary key default gen_random_uuid(),
  external_id text not null unique,
  title text not null,
  url text,
  role text,
  does_not_verify_synthetic_clients_or_results boolean not null default true
);

-- ---------------------------------------------------------------------------
-- Demo RLS policy: permissive (demo only). Replace with real policies in prod.
-- ---------------------------------------------------------------------------
do $$
declare t text;
begin
  for t in select unnest(array[
    'contractor_datasets','contractors','agent_systems','cases',
    'sources','matching_examples','implementation_references'
  ]) loop
    execute format('alter table public.%I enable row level security', t);
    execute format('create policy "demo_all_%s" on public.%I for all using (true) with check (true)', t, t);
  end loop;
end $$;

commit;
