import { apiPatch, apiPost } from "./api";
import type { DiagnosticResult } from "./diagnostics";
import type {
  Baseline,
  DiagnosticProfileSnapshot,
  Kpi,
  Lead,
  LeadConstraints,
  LeadStatus,
} from "./types";

/**
 * Персистентность результата AI-диагностики через FastAPI-шлюз: шлюз сам создаёт сессию,
 * диалог и заявку одной транзакцией. Если шлюз недоступен, заявка возвращается локальной
 * (`local-*`), чтобы демо продолжалось без базы.
 */

export interface DialogueMessage {
  author: "bot" | "user";
  text: string;
}

export interface SavedLead {
  lead: Lead;
  /** False when the gateway was unreachable and the lead lives only in the browser. */
  persisted: boolean;
}

/** Leads with a `local-` prefix were never written to Postgres. */
export function isPersistedLead(lead: Lead): boolean {
  return !lead.id.startsWith("local-");
}

function parseDataFormats(dataText: string): string[] {
  const t = dataText.toLowerCase();
  const formats: string[] = [];
  if (/csv/.test(t)) formats.push("csv");
  if (/xls|excel|таблиц/.test(t)) formats.push("xlsx");
  if (/jsonl/.test(t)) formats.push("jsonl");
  if (/json\b/.test(t)) formats.push("json");
  if (/api|1с|erp|crm/.test(t)) formats.push("api");
  if (/pdf|скан/.test(t)) formats.push("pdf");
  return formats;
}

function buildTitle(result: DiagnosticResult): string {
  const pain = result.pain.replace(/\s+/g, " ").trim();
  if (!pain) return `ИИ-пилот · ${result.industry}`;
  return pain.length > 80 ? `${pain.slice(0, 77)}…` : pain;
}

function constraintsFor(result: DiagnosticResult): LeadConstraints {
  return {
    data_formats: parseDataFormats(result.dataText),
    data_sources: result.dataText,
    compliance: result.compliance,
    anonymization: result.anonymizationRequired ? "required" : "optional",
    summary: result.constraintsText,
  };
}

function profileFor(result: DiagnosticResult): DiagnosticProfileSnapshot {
  return {
    role: result.role,
    goal: result.goal,
    industry: result.industry,
    pain: result.pain,
    baseline: result.baselineText,
    data: result.dataText,
    constraints: result.constraintsText,
    compliance: result.compliance,
    technologies: result.technologies,
    draft_tz: result.draftTz,
    expected_effect: result.expectedEffect,
    target_kpis: result.targetKpis,
    budget: result.budget,
    agent_steps: result.agentSteps,
  };
}

function baselineFor(result: DiagnosticResult): Baseline {
  return {
    process: result.pain,
    current: result.baselineText,
    expected_effect: result.expectedEffect,
  };
}

/** Local fallback lead (id `local-*`) used when the gateway is not available. */
export function buildLeadFromResult(result: DiagnosticResult, status: LeadStatus): Lead {
  return {
    id: `local-${Date.now()}`,
    status,
    title: buildTitle(result),
    industry: result.industry,
    pain: result.pain,
    budget: result.budget,
    constraints: constraintsFor(result),
    baseline: baselineFor(result),
    target_kpis: result.targetKpis,
    diagnostic_profile: profileFor(result),
    generated_by: "ai_stub",
    created_at: new Date().toISOString(),
  };
}

/** JSON шлюза (LeadRead) приходит с «сырыми» JSONB/number, поэтому приводим его к доменному `Lead`. */
export function mapLeadRow(row: Record<string, unknown>): Lead {
  return {
    id: String(row.id ?? ""),
    status: (typeof row.status === "string" ? row.status : "draft") as LeadStatus,
    title: String(row.title ?? ""),
    industry: String(row.industry ?? ""),
    pain: String(row.pain ?? ""),
    budget: Number(row.budget ?? 0) || 0,
    constraints: (row.constraints as LeadConstraints | null) ?? {},
    baseline: (row.baseline as Baseline | null) ?? {},
    target_kpis: Array.isArray(row.target_kpis) ? (row.target_kpis as Kpi[]) : [],
    diagnostic_profile: (row.diagnostic_profile as DiagnosticProfileSnapshot | null) ?? {},
    generated_by: String(row.generated_by ?? "ai_stub"),
    created_at: String(row.created_at ?? new Date().toISOString()),
  };
}

/** Тело LeadCreate шлюза: `extra="forbid"`, поэтому ключи перечислены ровно как в схеме. */
interface LeadCreateBody {
  status: LeadStatus;
  title: string;
  industry: string;
  pain: string;
  budget: number;
  constraints: LeadConstraints;
  baseline: Baseline;
  target_kpis: Kpi[];
  diagnostic_profile: DiagnosticProfileSnapshot;
  dialogue: DialogueMessage[];
}

function leadCreateBody(local: Lead, dialogue: DialogueMessage[]): LeadCreateBody {
  return {
    status: local.status,
    title: local.title,
    industry: local.industry,
    pain: local.pain,
    budget: Number(local.budget) || 0,
    constraints: local.constraints,
    baseline: local.baseline,
    target_kpis: local.target_kpis,
    diagnostic_profile: local.diagnostic_profile,
    dialogue: dialogue
      .filter((message) => message.text.trim().length > 0)
      .map((message) => ({ author: message.author, text: message.text })),
  };
}

/**
 * Stores the whole diagnostics outcome through the gateway: the session, the chat transcript
 * and the lead itself (`draft` for "Сохранить черновик", `published` for "Отправить заявку").
 */
export async function saveDiagnosticLead(
  result: DiagnosticResult,
  dialogue: DialogueMessage[],
  status: LeadStatus,
): Promise<SavedLead> {
  const local = buildLeadFromResult(result, status);
  try {
    const row = await apiPost<Record<string, unknown>>("/api/v1/customer/leads", leadCreateBody(local, dialogue), "decision_maker");
    return { lead: mapLeadRow(row), persisted: true };
  } catch {
    return { lead: local, persisted: false };
  }
}

/** Правка «Черновика ТЗ» в заявке: PATCH доступен только для `draft`. */
export async function saveDraftTzInDb(lead: Lead, draftTz: string): Promise<SavedLead> {
  const updated: Lead = {
    ...lead,
    diagnostic_profile: { ...lead.diagnostic_profile, draft_tz: draftTz },
  };
  // Локальная заявка не существует в Postgres — сохраняем только в UI.
  if (!isPersistedLead(lead)) return { lead: updated, persisted: false };

  try {
    const row = await apiPatch<Record<string, unknown>>(
      `/api/v1/customer/leads/${lead.id}`,
      { draft_tz: draftTz },
      "decision_maker",
    );
    return { lead: mapLeadRow(row), persisted: true };
  } catch {
    return { lead: updated, persisted: false };
  }
}

/** Публикация: черновик становится видимым исполнителям (`status = published`). */
export async function publishLeadInDb(lead: Lead): Promise<SavedLead> {
  const published: Lead = { ...lead, status: "published" };
  // Локальная заявка не существует в Postgres — публикуем только в UI.
  if (!isPersistedLead(lead)) return { lead: published, persisted: false };

  try {
    const row = await apiPost<Record<string, unknown>>(`/api/v1/customer/leads/${lead.id}/publish`, null, "decision_maker");
    return { lead: mapLeadRow(row), persisted: true };
  } catch {
    return { lead: published, persisted: false };
  }
}
