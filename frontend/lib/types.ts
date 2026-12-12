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

export interface Matching {
  id: string;
  lead_id: string;
  status: string;
  generated_at: string | null;
  created_at: string;
}

export interface MatchingCandidate {
  id: string;
  matching_id: string;
  performer_profile_id: string | null;
  mentor_mentee_link_id: string | null;
  score: number | string;
  rationale: string;
  meta: CandidateMeta;
  rank: number;
  created_at: string;
}

export interface CandidateMeta {
  matched_industries?: string[];
  budget_ok?: boolean;
  verified_cases?: number;
  mentor_mentee_available?: boolean;
  rule_scores?: Record<string, number>;
  [key: string]: unknown;
}

export interface PortfolioCase {
  id: string;
  performer_profile_id: string;
  pilot_id: string;
  industry: string;
  task: string;
  plan_kpis: Kpi[];
  actual_kpis: Kpi[];
  mentor_user_id: string | null;
  mentee_user_id: string | null;
  confirmed_at: string | null;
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
}

export type PilotStatus =
  | "roadmap_pending"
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

export type Row = { id: string };