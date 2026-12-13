import { ApiError, apiPost } from "./api";
import type { AiTechnology, DiagnosticAnswers, DiagnosticSummary } from "./diagnostics";
import type { Kpi } from "./types";

/**
 * LLM-суммаризация диагностики через FastAPI-шлюз: четыре запроса к модели
 * (ТЗ, рекомендованные технологии, целевые KPI и ожидаемый эффект) делает
 * бэкенд, фронт получает готовый ответ. Любая ошибка — `null`: вызывающая
 * сторона остаётся на детерминированной схеме.
 */

const SUMMARY_PATH = "/api/v1/customer/diagnostics/summary";
/**
 * Четыре последовательных запроса к reasoning-модели идут 20–60 секунд, поэтому
 * таймаут с большим запасом: он страхует от зависшего шлюза, а не от медленного
 * ответа. Слишком короткий таймаут — самая частая причина «LLM не сработала».
 */
const SUMMARY_TIMEOUT_MS = 90_000;

/**
 * Лимиты полей схемы FastAPI (`max_length`). Длинный ответ обрезаем на клиенте:
 * иначе шлюз вернёт 422, запрос упадёт в catch и пользователь молча получит
 * детерминированную схему — выглядит как «LLM не сработала».
 */
const FIELD_LIMITS = {
  role: 500,
  industry: 500,
  goal: 4_000,
  pain: 8_000,
  baseline: 4_000,
  data: 4_000,
  constraints: 4_000,
  kpis: 4_000,
  extra: 8_000,
} as const;

function clip(value: string | undefined, limit: number): string {
  return (value ?? "").trim().slice(0, limit);
}

/** Ответ шлюза: `null` в поле означает, что LLM за него не ответила. */
interface SummaryResponse {
  source: "llm" | "fallback";
  draft_tz: string | null;
  technologies: unknown;
  target_kpis: unknown;
  expected_effect: string | null;
}

/** Тело запроса — ровно поля схемы FastAPI (`extra="forbid"`), бюджет в суммаризацию не входит. */
function summaryBody(answers: DiagnosticAnswers) {
  return {
    role: clip(answers.role, FIELD_LIMITS.role) || "ЛПР",
    industry: clip(answers.industry, FIELD_LIMITS.industry),
    goal: clip(answers.goal, FIELD_LIMITS.goal),
    pain: clip(answers.pain, FIELD_LIMITS.pain),
    baseline: clip(answers.baseline, FIELD_LIMITS.baseline),
    data: clip(answers.data, FIELD_LIMITS.data),
    constraints: clip(answers.constraints, FIELD_LIMITS.constraints),
    kpis: clip(answers.kpis, FIELD_LIMITS.kpis),
    extra: clip(answers.extra, FIELD_LIMITS.extra),
  };
}

export async function fetchDiagnosticSummary(
  answers: DiagnosticAnswers,
): Promise<DiagnosticSummary | null> {
  try {
    const response = await withTimeout(
      apiPost<SummaryResponse>(SUMMARY_PATH, summaryBody(answers), "decision_maker"),
    );
    return toSummary(response);
  } catch (error) {
    // 422 — ответ не прошёл валидацию схемы (например, слишком длинный текст):
    // это ошибка нашего клипа, а не отказ LLM, поэтому логируем отдельно.
    console.warn(
      error instanceof ApiError && error.status === 422
        ? "[diagnostics] шлюз отклонил ответы диагностики (422), остаёмся на старой схеме:"
        : "[diagnostics] LLM-суммаризация недоступна, остаёмся на детерминированной схеме:",
      error,
    );
    return null;
  }
}

async function withTimeout<T>(promise: Promise<T>): Promise<T | null> {
  let timer: ReturnType<typeof setTimeout> | undefined;
  const timeout = new Promise<null>((resolve) => {
    timer = setTimeout(() => resolve(null), SUMMARY_TIMEOUT_MS);
  });
  try {
    return await Promise.race([promise, timeout]);
  } finally {
    if (timer) clearTimeout(timer);
  }
}

function toSummary(response: SummaryResponse | null): DiagnosticSummary | null {
  if (!response) return null;
  const draftTz = typeof response.draft_tz === "string" ? response.draft_tz.trim() : "";
  const technologies = parseTechnologies(response.technologies);
  const targetKpis = parseKpis(response.target_kpis);
  const expectedEffect =
    typeof response.expected_effect === "string" ? response.expected_effect.trim() : "";
  if (!draftTz && !technologies && !targetKpis && !expectedEffect) return null;
  return {
    draftTz: draftTz || null,
    technologies,
    targetKpis,
    expectedEffect: expectedEffect || null,
  };
}

function parseTechnologies(raw: unknown): AiTechnology[] | null {
  if (!Array.isArray(raw)) return null;
  const items: AiTechnology[] = [];
  for (const item of raw) {
    if (!item || typeof item !== "object") continue;
    const record = item as Record<string, unknown>;
    const name = typeof record.name === "string" ? record.name.trim() : "";
    if (!name) continue;
    items.push({
      code: typeof record.code === "string" && record.code ? record.code : name,
      name,
      why: typeof record.why === "string" ? record.why : "",
    });
  }
  return items.length > 0 ? items : null;
}

/** KPI из LLM: без имени или числового target метрику не показываем — она не измерима. */
function parseKpis(raw: unknown): Kpi[] | null {
  if (!Array.isArray(raw)) return null;
  const items: Kpi[] = [];
  for (const item of raw) {
    if (!item || typeof item !== "object") continue;
    const record = item as Record<string, unknown>;
    const name = typeof record.name === "string" ? record.name.trim() : "";
    const target = typeof record.target === "number" ? record.target : Number(record.target);
    if (!name || !Number.isFinite(target)) continue;
    const weight = typeof record.weight === "number" ? record.weight : undefined;
    items.push({
      code: typeof record.code === "string" && record.code ? record.code : `llm_kpi_${items.length + 1}`,
      name,
      target,
      unit: typeof record.unit === "string" && record.unit ? record.unit : "%",
      ...(weight !== undefined ? { weight } : {}),
    });
  }
  return items.length > 0 ? items : null;
}
