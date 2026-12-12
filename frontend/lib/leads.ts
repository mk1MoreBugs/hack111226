import { SEED } from "./constants";
import type { DiagnosticResult } from "./diagnostics";
import { getSupabase } from "./supabase";
import type {
  Baseline,
  DiagnosticProfileSnapshot,
  Kpi,
  Lead,
  LeadConstraints,
  LeadStatus,
} from "./types";

/**
 * Persistence layer for the AI-diagnostics result: `diagnostic_sessions` + `diagnostic_messages`
 * + `leads` in Supabase. Every function degrades gracefully — when the project has no tables or
 * credentials the lead is returned as a local (`local-*`) object so the demo keeps working.
 */

export interface DialogueMessage {
  author: "bot" | "user";
  text: string;
}

export interface SavedLead {
  lead: Lead;
  /** False when the database was unreachable and the lead lives only in the browser. */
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
    expected_effect: result.kpiText,
    target_kpis: result.targetKpis,
    budget: result.budget,
    agent_steps: result.agentSteps,
  };
}

function baselineFor(result: DiagnosticResult): Baseline {
  return {
    process: result.pain,
    current: result.baselineText,
    expected_effect: result.kpiText,
  };
}

/** Local fallback lead (id `local-*`) used when Supabase is not available. */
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

/** Supabase returns numeric/JSONB columns loosely typed, so rows are normalised into domain `Lead`. */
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

/**
 * Stores the whole diagnostics outcome: the session, the chat transcript and the lead itself
 * (`draft` for "Сохранить черновик", `published` for "Отправить заявку").
 */
export async function saveDiagnosticLead(
  result: DiagnosticResult,
  dialogue: DialogueMessage[],
  status: LeadStatus,
): Promise<SavedLead> {
  const local = buildLeadFromResult(result, status);
  const supabase = getSupabase();
  if (!supabase) return { lead: local, persisted: false };

  try {
    const sessionRes = await supabase
      .from("diagnostic_sessions")
      .insert({
        customer_user_id: SEED.customerUser,
        organization_id: SEED.customerOrganization,
        status: "completed",
      })
      .select("id")
      .single();
    const sessionRow = sessionRes.data as { id?: string } | null;
    if (sessionRes.error || !sessionRow?.id) {
      throw new Error(sessionRes.error?.message ?? "Не удалось создать сессию диагностики");
    }
    const sessionId = sessionRow.id;

    const transcript = dialogue
      .filter((message) => message.text.trim().length > 0)
      .map((message) => ({
        diagnostic_session_id: sessionId,
        sender: message.author === "bot" ? "agent" : "customer",
        content: message.text,
      }));
    if (transcript.length > 0) {
      const messagesRes = await supabase.from("diagnostic_messages").insert(transcript);
      if (messagesRes.error) throw new Error(messagesRes.error.message);
    }

    const leadRes = await supabase
      .from("leads")
      .insert({
        diagnostic_session_id: sessionId,
        customer_organization_id: SEED.customerOrganization,
        customer_user_id: SEED.customerUser,
        status,
        title: local.title,
        industry: local.industry,
        pain: local.pain,
        budget: local.budget,
        constraints: local.constraints,
        baseline: local.baseline,
        target_kpis: local.target_kpis,
        diagnostic_profile: local.diagnostic_profile,
        generated_by: local.generated_by,
      })
      .select("*")
      .single();
    const leadRow = leadRes.data as Record<string, unknown> | null;
    if (leadRes.error || !leadRow) {
      throw new Error(leadRes.error?.message ?? "Не удалось сохранить заявку");
    }
    return { lead: mapLeadRow(leadRow), persisted: true };
  } catch {
    return { lead: local, persisted: false };
  }
}

/** Публикация: черновик становится видимым исполнителям (`status = published`). */
export async function publishLeadInDb(lead: Lead): Promise<SavedLead> {
  const published: Lead = { ...lead, status: "published" };
  const supabase = getSupabase();
  if (!supabase) return { lead: published, persisted: false };

  try {
    const res = await supabase
      .from("leads")
      .update({ status: "published", updated_at: new Date().toISOString() })
      .eq("id", lead.id)
      .select("*")
      .single();
    const row = res.data as Record<string, unknown> | null;
    if (res.error || !row) throw new Error(res.error?.message ?? "Не удалось опубликовать заявку");
    return { lead: mapLeadRow(row), persisted: true };
  } catch {
    return { lead: published, persisted: false };
  }
}
