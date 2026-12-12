/** Domain models. Shapes follow the FastAPI read-schemas (JSONB fields typed narrowly). */

export interface Kpi {
  code: string;
  name: string;
  target: number;
  unit: string;
  weight?: number;
}

export interface Lead {
  id: string;
  status: LeadStatus;
  title: string;
  industry: string;
  pain: string;
  budget: number | string;
  constraints: LeadConstraints;
  baseline: Baseline;
  target_kpis: Kpi[];
  diagnostic_profile: DiagnosticProfileSnapshot;
  generated_by: string;
  created_at: string;
}

export type LeadStatus = "draft" | "published" | "matching" | "awarded" | "in_pilot" | "closed" | "cancelled";

export interface LeadConstraints {
  data_formats?: string[];
  compliance?: string[];
  anonymization?: string;
  max_latency_ms?: number;
  [key: string]: unknown;
}

export interface Baseline {
  process?: string;
  current_metrics?: Record<string, number>;
  expected_effect?: string;
  [key: string]: unknown;
}

export interface DiagnosticProfileSnapshot {
  industry?: string;
  pain?: string;
  draft_tz?: string;
  expected_effect?: string;
  agent_steps?: string[];
  [key: string]: unknown;
}

export interface DiagnosticSession {
  id: string;
  status: string;
  customer_user_id: string;
  organization_id: string;
  created_at: string;
}

export interface PerformerCapabilities {
  industries?: string[];
  systems?: string[];
  technologies?: string[];
  data_formats?: string[];
  delivery_modes?: ("company" | "mentor_mentee")[];
  verified_cases?: number;
  city?: string;
  remote?: boolean;
  experience_years?: number;
  rating?: number;
  reviews_count?: number;
  hourly_rate?: number;
  min_budget?: number;
  response_hours?: number;
  about?: string;
  [key: string]: unknown;
}

export interface PerformerProfile {
  id: string;
  organization_id: string;
  /** Denormalized for the marketplace cards (joined from organizations). */
  display_name?: string;
  headline: string | null;
  capabilities: PerformerCapabilities;
  verified: boolean;
  created_at?: string;
}

export interface Proposal {
  id: string;
  lead_id: string;
  owner_user_id: string;
  performer_profile_id: string | null;
  mentor_mentee_link_id: string | null;
  team_composition: TeamMember[];
  curator_role: string | null;
  review_terms: ReviewTerms;
  cover_letter: string | null;
  status: ProposalStatus;
  created_at: string;
}

export type ProposalStatus = "submitted" | "shortlisted" | "selected" | "rejected" | "withdrawn";

export interface TeamMember {
  user_id: string | null;
  full_name: string;
  role: string;
}

export interface ReviewTerms {
  reviewer?: string;
  cadence?: string;
  checklist?: string[];
  [key: string]: unknown;
}

export type WeightsProfile = "balanced" | "cheap" | "fast" | "quality";

/** Полоса совместимости из калибратора движка v2. */
export type MatchBand = "high" | "medium" | "low";

/** Вклад одного компонента скоринга: `contribution = weight · raw`. */
export interface MatchingComponent {
  key: string;
  raw: number;
  weight: number;
  contribution: number;
  details: string[];
}

/** Кейс исполнителя, на который ссылается объяснение подборки. */
export interface MatchingEvidenceCase {
  id: string;
  industry: string;
  task: string;
  department: string | null;
  implementation_cost_rub: number | null;
  duration_days: number | null;
  real_verification_status: string | null;
}

export interface MatchingCandidate {
  id: string;
  performer_profile_id: string | null;
  mentor_mentee_link_id: string | null;
  score: number;
  /** Совместимость 0..100 для бейджа в UI. */
  fit: number;
  band: MatchBand | string;
  /** Уверенность 0..1: сколько полей заявки заполнено. */
  confidence: number;
  rationale: string;
  components: MatchingComponent[];
  warnings: string[];
  pros: string[];
  cons: string[];
  counterfactuals: string[];
  tags: string[];
  evidence_case_ids: string[];
  meta: Record<string, unknown>;
  rank: number;
  performer_name: string | null;
  team: TeamMember[];
  cases: MatchingEvidenceCase[];
}

/** Кандидат, отсечённый жёстким фильтром: в ранжирование не попадает. */
export interface RejectedCandidate {
  performer_profile_id: string | null;
  mentor_mentee_link_id: string | null;
  name: string;
  filter_code: string;
  filter_detail: string;
  would_score: number | null;
}

export interface MatchingStage {
  name: string;
  ms: number;
  counts: Record<string, number>;
}

export interface MatchingSelfCheck {
  passed: string[];
  failed: string[];
}

/** Трасса прогона: версии, этапы конвейера и самопроверка объяснений. */
export interface MatchingRun {
  lead_snapshot_hash?: string;
  dataset_version?: string;
  algorithm_version?: string;
  weights_profile?: string;
  stages?: MatchingStage[];
  stats?: Record<string, unknown>;
  self_check?: MatchingSelfCheck;
}

export interface Matching {
  id: string;
  lead_id: string;
  status: string;
  generated_at: string | null;
  lead_snapshot_hash?: string | null;
  dataset_version?: string | null;
  algorithm_version?: string | null;
  weights_profile?: string | null;
  run?: MatchingRun;
  rejected: RejectedCandidate[];
  candidates: MatchingCandidate[];
}

/**
 * Кейс портфолио. Narrative-поля (`title`, `problem`, `solution`, `result`) описывают
 * историю внедрения; `task` — формулировка для движка подбора (название + проблема),
 * поэтому в демо-фикстурах его можно не дублировать.
 */
export interface PortfolioCase {
  id: string;
  performer_profile_id: string;
  /** Reference-кейс из датасета не привязан к пилоту — как и nullable-колонка в БД. */
  pilot_id?: string | null;
  industry: string;
  task?: string;
  /** Название кейса для портфолио. */
  title?: string;
  /** Процесс и боль заказчика до внедрения. */
  problem?: string;
  /** Что именно внедрили. */
  solution?: string;
  /** Измеримый итог внедрения. */
  result?: string;
  /** Срок внедрения, дней. */
  duration_days?: number | null;
  plan_kpis: Kpi[];
  actual_kpis: Kpi[];
  mentor_user_id: string | null;
  mentee_user_id: string | null;
  confirmed_at: string | null;
  created_at: string;
}

export interface Review {
  id: string;
  performer_profile_id: string;
  author_name: string;
  author_company?: string;
  rating: number;
  text: string;
  project?: string;
  created_at: string;
}

export interface Pilot {
  id: string;
  lead_id: string;
  proposal_id: string | null;
  performer_profile_id: string;
  mentor_mentee_link_id: string | null;
  status: PilotStatus;
  budget: number | string;
  roadmap_snapshot: RoadmapSnapshot;
  /** `PilotRead` шлюза отдаёт этапы, эскроу и проводки вложенно — в фикстурах их может не быть. */
  milestones?: Milestone[];
  escrow?: EscrowAccount | null;
  ledger?: unknown[];
  created_at: string;
  /** Денормализовано шлюзом: карточка проекта показывает заявку и назначенного исполнителя. */
  performer_name?: string | null;
  lead_title?: string | null;
  industry?: string | null;
}

export type PilotStatus =
  | "roadmap_pending"
  | "sandbox_ready"
  | "in_pilot"
  | "kpi_review"
  | "completed"
  | "disputed"
  | "cancelled";

export interface RoadmapStage {
  name: string;
  /** Optional: backend JSONB roadmap snapshots may carry only a stage name. */
  description?: string;
  target_kpis?: Kpi[];
  tranche_ratio?: number;
}

export interface RoadmapSnapshot {
  stages?: RoadmapStage[];
  [key: string]: unknown;
}

export interface Milestone {
  id: string;
  pilot_id: string;
  seq: number;
  name: string;
  description: string;
  target_kpis: Kpi[];
  tranche_amount: number | string;
  tranche_ratio: number | string;
  status: MilestoneStatus;
}

export type MilestoneStatus = "pending" | "active" | "kpi_submitted" | "kpi_confirmed" | "released" | "disputed";

export interface EscrowAccount {
  id: string;
  pilot_id: string;
  balance_held: number | string;
  status: string;
}

export interface Dispute {
  id: string;
  pilot_id: string;
  milestone_id: string | null;
  opened_by_user_id: string;
  reason: string;
  status: string;
  resolution: Record<string, unknown>;
  created_at: string;
}

export interface LearningCard {
  id: string;
  title: string;
  body: string;
  industry: string | null;
  stage: string;
  tags: string[];
}

export interface FunnelEvent {
  id: string;
  type: string;
  aggregate_type: string;
  aggregate_id: string;
  actor_user_id: string | null;
  payload: Record<string, unknown>;
  occurred_at: string;
  published: boolean;
}

/** Стадия воронки платформы: `AnalyticsService.get_funnel` считает её по журналу событий. */
export interface FunnelStage {
  stage: string;
  count: number;
  /** Доля перехода из предыдущей стадии (0..1); у первой стадии и разрывов — null. */
  conversion: number | null;
  avg_days: number | null;
  escrow_volume: number;
}

export interface FunnelRead {
  stages: FunnelStage[];
  escrow_volume_total: number;
  avg_time_days: number | null;
}

/** Демо-персона из `/api/v1/demo/personas`: аудит подписывает ею `actor_user_id`. */
export interface PersonaRef {
  slug: string;
  title: string;
  role_slug: string;
  user_id: string;
  full_name: string;
}

export type Row = { id: string };