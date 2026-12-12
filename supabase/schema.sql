-- Supabase schema for the AI-funnel platform (run in the Supabase SQL editor).
-- Idempotent DDL: uses CREATE TABLE IF NOT EXISTS.

create extension if not exists pgcrypto;

-- ---------------------------------------------------------------------------
-- Identity
-- ---------------------------------------------------------------------------
create table if not exists roles (
  id uuid primary key default gen_random_uuid(),
  slug text unique not null,
  title text not null
);

create table if not exists users (
  id uuid primary key default gen_random_uuid(),
  email text unique,
  password_hash text,
  full_name text not null,
  created_at timestamptz not null default now(),
  is_deleted boolean not null default false
);

create table if not exists user_roles (
  user_id uuid not null references users(id) on delete cascade,
  role_id uuid not null references roles(id) on delete cascade,
  primary key (user_id, role_id)
);

create table if not exists organizations (
  id uuid primary key default gen_random_uuid(),
  name text not null,
  inn text unique,
  type text not null default 'customer',
  created_at timestamptz not null default now(),
  is_deleted boolean not null default false
);

create table if not exists organization_members (
  id uuid primary key default gen_random_uuid(),
  organization_id uuid not null references organizations(id) on delete cascade,
  user_id uuid not null references users(id) on delete cascade,
  position text,
  created_at timestamptz not null default now(),
  is_deleted boolean not null default false,
  unique (organization_id, user_id)
);

create table if not exists performer_profiles (
  id uuid primary key default gen_random_uuid(),
  organization_id uuid not null unique references organizations(id) on delete cascade,
  headline text,
  capabilities jsonb not null default '{}',
  verified boolean not null default false,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  is_deleted boolean not null default false
);

create table if not exists mentor_mentee_links (
  id uuid primary key default gen_random_uuid(),
  mentor_user_id uuid not null references users(id) on delete cascade,
  mentee_user_id uuid not null references users(id) on delete cascade,
  organization_id uuid references organizations(id) on delete set null,
  status text not null default 'active',
  started_at timestamptz,
  ended_at timestamptz,
  created_at timestamptz not null default now(),
  is_deleted boolean not null default false
);

create table if not exists demo_personas (
  id uuid primary key default gen_random_uuid(),
  slug text unique not null,
  title text not null,
  user_id uuid not null references users(id) on delete cascade,
  role_slug text not null,
  meta jsonb not null default '{}',
  created_at timestamptz not null default now(),
  is_deleted boolean not null default false
);

-- ---------------------------------------------------------------------------
-- Diagnostics & leads
-- ---------------------------------------------------------------------------
create table if not exists diagnostic_sessions (
  id uuid primary key default gen_random_uuid(),
  customer_user_id uuid not null references users(id) on delete cascade,
  organization_id uuid not null references organizations(id) on delete cascade,
  status text not null default 'in_progress',
  schema_version int not null default 1,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  is_deleted boolean not null default false
);

create table if not exists diagnostic_messages (
  id uuid primary key default gen_random_uuid(),
  diagnostic_session_id uuid not null references diagnostic_sessions(id) on delete cascade,
  sender text not null,
  content text not null,
  created_at timestamptz not null default now()
);

create table if not exists leads (
  id uuid primary key default gen_random_uuid(),
  diagnostic_session_id uuid unique references diagnostic_sessions(id) on delete set null,
  customer_organization_id uuid not null references organizations(id) on delete cascade,
  customer_user_id uuid not null references users(id) on delete cascade,
  status text not null default 'draft',
  title text not null,
  industry text not null,
  pain text not null,
  budget numeric(14,2) not null default 0,
  constraints jsonb not null default '{}',
  baseline jsonb not null default '{}',
  target_kpis jsonb not null default '[]',
  diagnostic_profile jsonb not null default '{}',
  generated_by text not null default 'manual',
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  is_deleted boolean not null default false
);

-- ---------------------------------------------------------------------------
-- Matching / proposals / portfolio
-- ---------------------------------------------------------------------------
create table if not exists matchings (
  id uuid primary key default gen_random_uuid(),
  lead_id uuid not null references leads(id) on delete cascade,
  status text not null default 'active',
  generated_at timestamptz,
  lead_snapshot_hash text,
  dataset_version text,
  algorithm_version text not null default 'rule-hybrid-v2',
  weights_profile text not null default 'balanced',
  run jsonb not null default '{}',
  rejected jsonb not null default '[]',
  created_at timestamptz not null default now(),
  is_deleted boolean not null default false
);
create index if not exists ix_matchings_lead_snapshot_hash on matchings (lead_snapshot_hash);

create table if not exists matching_candidates (
  id uuid primary key default gen_random_uuid(),
  matching_id uuid not null references matchings(id) on delete cascade,
  performer_profile_id uuid references performer_profiles(id) on delete cascade,
  mentor_mentee_link_id uuid references mentor_mentee_links(id) on delete cascade,
  score numeric(5,3) not null default 0,
  fit int not null default 0,
  band text not null default 'low',
  confidence numeric(5,4) not null default 0,
  rationale text not null default '',
  components jsonb not null default '[]',
  warnings jsonb not null default '[]',
  pros jsonb not null default '[]',
  cons jsonb not null default '[]',
  counterfactuals jsonb not null default '[]',
  tags jsonb not null default '[]',
  evidence_case_ids jsonb not null default '[]',
  meta jsonb not null default '{}',
  rank int not null default 0,
  created_at timestamptz not null default now()
);

create table if not exists proposals (
  id uuid primary key default gen_random_uuid(),
  lead_id uuid not null references leads(id) on delete cascade,
  owner_user_id uuid not null references users(id) on delete cascade,
  performer_profile_id uuid references performer_profiles(id) on delete cascade,
  mentor_mentee_link_id uuid references mentor_mentee_links(id) on delete cascade,
  team_composition jsonb not null default '[]',
  curator_role text,
  review_terms jsonb not null default '{}',
  cover_letter text,
  status text not null default 'submitted',
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  is_deleted boolean not null default false
);

create table if not exists profile_calibrations (
  id uuid primary key default gen_random_uuid(),
  performer_profile_id uuid not null references performer_profiles(id) on delete cascade,
  kind text not null,
  result jsonb not null default '{}',
  status text not null default 'pending',
  created_at timestamptz not null default now()
);

-- ---------------------------------------------------------------------------
-- Pilots / escrow
-- ---------------------------------------------------------------------------
create table if not exists pilots (
  id uuid primary key default gen_random_uuid(),
  lead_id uuid not null unique references leads(id) on delete cascade,
  proposal_id uuid references proposals(id) on delete set null,
  performer_profile_id uuid not null references performer_profiles(id) on delete cascade,
  mentor_mentee_link_id uuid references mentor_mentee_links(id) on delete set null,
  status text not null default 'roadmap_pending',
  budget numeric(14,2) not null default 0,
  roadmap_snapshot jsonb not null default '{}',
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  is_deleted boolean not null default false
);

create table if not exists milestones (
  id uuid primary key default gen_random_uuid(),
  pilot_id uuid not null references pilots(id) on delete cascade,
  seq int not null,
  name text not null,
  description text not null default '',
  target_kpis jsonb not null default '[]',
  tranche_amount numeric(14,2) not null default 0,
  tranche_ratio numeric(5,4) not null default 0,
  status text not null default 'pending',
  due_date timestamptz,
  created_at timestamptz not null default now(),
  is_deleted boolean not null default false,
  unique (pilot_id, seq)
);

-- portfolio_cases ссылается на pilots и milestones, поэтому объявляется после них:
-- при последовательном накатывании файла (docker-entrypoint, psql) FK иначе падает.
create table if not exists portfolio_cases (
  id uuid primary key default gen_random_uuid(),
  performer_profile_id uuid not null references performer_profiles(id) on delete cascade,
  -- nullable: reference/portfolio cases may exist without a pilot
  pilot_id uuid references pilots(id) on delete cascade,
  milestone_id uuid references milestones(id) on delete set null,
  industry text not null,
  task text not null,
  plan_kpis jsonb not null default '[]',
  actual_kpis jsonb not null default '[]',
  mentor_user_id uuid references users(id) on delete set null,
  mentee_user_id uuid references users(id) on delete set null,
  confirmed_at timestamptz,
  department text,
  delivered_systems jsonb not null default '[]',
  metrics jsonb not null default '[]',
  before_state text,
  after_state text,
  implementation_cost_rub numeric(14,2),
  duration_days int,
  finished_at timestamptz,
  real_verification_status text,
  created_at timestamptz not null default now(),
  is_deleted boolean not null default false
);

create table if not exists escrow_accounts (
  id uuid primary key default gen_random_uuid(),
  pilot_id uuid not null unique references pilots(id) on delete cascade,
  customer_organization_id uuid not null references organizations(id) on delete cascade,
  currency text not null default 'RUB',
  balance_held numeric(14,2) not null default 0,
  status text not null default 'pending_hold',
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  is_deleted boolean not null default false
);

create table if not exists escrow_ledger (
  id uuid primary key default gen_random_uuid(),
  escrow_account_id uuid not null references escrow_accounts(id) on delete cascade,
  operation text not null check (operation in ('HOLD','RELEASE','REFUND')),
  amount numeric(14,2) not null,
  idempotency_key text unique not null,
  milestone_id uuid references milestones(id) on delete set null,
  reference jsonb not null default '{}',
  created_at timestamptz not null default now()
);

create table if not exists disputes (
  id uuid primary key default gen_random_uuid(),
  pilot_id uuid not null references pilots(id) on delete cascade,
  milestone_id uuid references milestones(id) on delete set null,
  opened_by_user_id uuid not null references users(id) on delete cascade,
  reason text not null default '',
  status text not null default 'opened',
  resolution jsonb not null default '{}',
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  is_deleted boolean not null default false
);

-- ---------------------------------------------------------------------------
-- Sandbox
-- ---------------------------------------------------------------------------
create table if not exists sandbox_datasets (
  id uuid primary key default gen_random_uuid(),
  title text not null,
  industry text not null,
  kind text not null default 'test',
  schema jsonb not null default '{}',
  metrics_spec jsonb not null default '{}',
  is_anonymized boolean not null default true,
  source text not null default 'seed',
  created_at timestamptz not null default now(),
  is_deleted boolean not null default false
);

create table if not exists sandbox_runs (
  id uuid primary key default gen_random_uuid(),
  pilot_id uuid not null references pilots(id) on delete cascade,
  milestone_id uuid references milestones(id) on delete set null,
  dataset_id uuid not null references sandbox_datasets(id) on delete cascade,
  performer_profile_id uuid not null references performer_profiles(id) on delete cascade,
  endpoint_url text,
  status text not null default 'pending',
  started_at timestamptz,
  finished_at timestamptz,
  created_at timestamptz not null default now(),
  is_deleted boolean not null default false
);

create table if not exists sandbox_run_results (
  id uuid primary key default gen_random_uuid(),
  run_id uuid not null references sandbox_runs(id) on delete cascade,
  metrics jsonb not null default '[]',
  accuracy numeric(5,4) not null default 0,
  latency_ms int not null default 0,
  report jsonb not null default '{}',
  created_at timestamptz not null default now()
);

create table if not exists sandbox_validations (
  id uuid primary key default gen_random_uuid(),
  run_id uuid not null references sandbox_runs(id) on delete cascade,
  status text not null default 'pending',
  errors jsonb not null default '[]',
  schema_snapshot jsonb not null default '{}',
  created_at timestamptz not null default now()
);

-- ---------------------------------------------------------------------------
-- Learning
-- ---------------------------------------------------------------------------
create table if not exists learning_cards (
  id uuid primary key default gen_random_uuid(),
  title text not null,
  body text not null,
  industry text,
  stage text not null,
  tags jsonb not null default '[]',
  created_at timestamptz not null default now(),
  is_deleted boolean not null default false
);

create table if not exists learning_progress (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references users(id) on delete cascade,
  pilot_id uuid references pilots(id) on delete cascade,
  card_id uuid not null references learning_cards(id) on delete cascade,
  status text not null default 'recommended',
  recommended_at timestamptz,
  completed_at timestamptz,
  created_at timestamptz not null default now()
);

-- ---------------------------------------------------------------------------
-- Funnel events (journal + outbox)
-- ---------------------------------------------------------------------------
create table if not exists funnel_events (
  id uuid primary key default gen_random_uuid(),
  type text not null,
  aggregate_type text not null,
  aggregate_id uuid not null,
  actor_user_id uuid references users(id) on delete set null,
  payload jsonb not null default '{}',
  idempotency_key text unique not null,
  occurred_at timestamptz not null default now(),
  published boolean not null default false,
  processed_at timestamptz
);

-- ---------------------------------------------------------------------------
-- Demo RLS policy: permissive (demo only). Replace with real policies in prod.
-- ---------------------------------------------------------------------------
do $$
declare t text;
begin
  for t in select tablename from pg_tables where schemaname = 'public' loop
    execute format('alter table public.%I enable row level security', t);
    execute format('create policy "demo_all_%s" on public.%I for all using (true) with check (true)', t, t);
  end loop;
end $$;
