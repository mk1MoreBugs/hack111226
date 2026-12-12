import type { LeadStatus, MilestoneStatus, PilotStatus, ProposalStatus } from "./types";

export const money = (value: number | string | null | undefined): string => {
  const n = Number(value ?? 0);
  if (!Number.isFinite(n)) return "—";
  return `${n.toLocaleString("ru-RU", { maximumFractionDigits: 0 })} ₽`;
};

export const compactMoney = (value: number | string | null | undefined): string => {
  const n = Number(value ?? 0);
  if (!Number.isFinite(n)) return "—";
  if (Math.abs(n) >= 1_000_000) return `${(n / 1_000_000).toFixed(1).replace(".", ",")} млн ₽`;
  if (Math.abs(n) >= 1_000) return `${Math.round(n / 1000)} тыс ₽`;
  return `${n} ₽`;
};

/**
 * Даты форматируем в московской таймзоне: иначе SSR (UTC) и браузер (локальное
 * время) дают разный текст, и React падает с ошибкой гидрации.
 */
const DEMO_TIME_ZONE = "Europe/Moscow";

export const shortDate = (value: string | null | undefined): string => {
  if (!value) return "—";
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return "—";
  return d.toLocaleDateString("ru-RU", { day: "2-digit", month: "short", timeZone: DEMO_TIME_ZONE });
};

export const dateTime = (value: string | null | undefined): string => {
  if (!value) return "—";
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return "—";
  return d.toLocaleString("ru-RU", {
    day: "2-digit",
    month: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    timeZone: DEMO_TIME_ZONE,
  });
};

export const relativeTime = (value: string | null | undefined): string => {
  if (!value) return "—";
  const diff = Date.now() - new Date(value).getTime();
  const mins = Math.round(diff / 60_000);
  if (mins < 1) return "только что";
  if (mins < 60) return `${mins} мин назад`;
  const hours = Math.round(mins / 60);
  if (hours < 24) return `${hours} ч назад`;
  const days = Math.round(hours / 24);
  if (days < 31) return `${days} дн назад`;
  return shortDate(value);
};

/** Русская форма числительного: 1 день / 3 дня / 5 дней. */
export const plural = (count: number, one: string, few: string, many: string): string => {
  const abs = Math.abs(count) % 100;
  const last = abs % 10;
  if (abs > 10 && abs < 20) return many;
  if (last > 1 && last < 5) return few;
  if (last === 1) return one;
  return many;
};

export const percent = (value: number | string | null | undefined, digits = 0): string =>
  `${(Number(value ?? 0) * 100).toFixed(digits).replace(".", ",")}%`;

export const formatKpiValue = (value: number, unit: string): string => {
  if (unit === "%" ) return `${value}%`;
  if (unit === "f1" || unit === "recall" || unit === "precision") return value.toFixed(2);
  if (unit === "мс" || unit === "ms") return `${value} мс`;
  if (unit === "мин") return `${value} мин`;
  return `${value} ${unit}`.trim();
};

export type ChipTone = "neutral" | "primary" | "success" | "warning" | "error" | "info";

interface StatusMeta {
  label: string;
  tone: ChipTone;
}

export const LEAD_STATUS: Record<LeadStatus, StatusMeta> = {
  draft: { label: "Черновик", tone: "neutral" },
  published: { label: "Опубликован", tone: "info" },
  // Подбор — внутренняя стадия опубликованной заявки, в потоке статусов она не показывается.
  matching: { label: "Опубликован", tone: "info" },
  // Заявка `awarded` в потоке — «Исполнитель выбран»: пилот уже назначен, внедрение ещё не запущено.
  awarded: { label: "Исполнитель выбран", tone: "primary" },
  in_pilot: { label: "В работе", tone: "warning" },
  closed: { label: "Завершено", tone: "success" },
  cancelled: { label: "Отменено", tone: "error" },
};

export const PILOT_STATUS: Record<PilotStatus, StatusMeta> = {
  roadmap_pending: { label: "Дорожная карта", tone: "neutral" },
  sandbox_ready: { label: "Готово к внедрению", tone: "info" },
  in_pilot: { label: "В работе", tone: "warning" },
  kpi_review: { label: "Приёмка KPI", tone: "primary" },
  completed: { label: "Завершено", tone: "success" },
  disputed: { label: "Спор", tone: "error" },
  cancelled: { label: "Отменено", tone: "error" },
};

export const MILESTONE_STATUS: Record<MilestoneStatus, StatusMeta> = {
  pending: { label: "Ожидает", tone: "neutral" },
  active: { label: "В работе", tone: "warning" },
  kpi_submitted: { label: "KPI на проверке", tone: "primary" },
  kpi_confirmed: { label: "KPI подтверждены", tone: "success" },
  released: { label: "Транш выплачен", tone: "success" },
  disputed: { label: "Спор", tone: "error" },
};

export const PROPOSAL_STATUS: Record<ProposalStatus, StatusMeta> = {
  submitted: { label: "Отправлен", tone: "info" },
  shortlisted: { label: "В шорт-листе", tone: "primary" },
  selected: { label: "Выбран", tone: "success" },
  rejected: { label: "Отклонён", tone: "error" },
  withdrawn: { label: "Отозван", tone: "neutral" },
};

export const DISPUTE_STATUS: Record<string, StatusMeta> = {
  opened: { label: "Открыт", tone: "error" },
  reviewing: { label: "На рассмотрении", tone: "warning" },
  resolved: { label: "Закрыт", tone: "success" },
  resolved_release: { label: "Выплачено", tone: "success" },
  resolved_refund: { label: "Возврат", tone: "success" },
  resolved_partial: { label: "Частично", tone: "success" },
};

export const FUNNEL_STAGE_LABELS: Record<string, string> = {
  diagnostic_completed: "Диагностика",
  lead_published: "Заявка опубликована",
  matching_generated: "Подбор сформирован",
  proposal_submitted: "Отклик",
  performer_selected: "Исполнитель выбран",
  pilot_created: "Внедрение создано",
  sandbox_run_finished: "Песочница",
  escrow_held: "Бюджет зарезервирован",
  escrow_released: "Транш выплачен",
  kpi_confirmed: "KPI подтверждены",
  case_confirmed: "Кейс подтверждён",
  dispute_opened: "Спор",
  dispute_resolved: "Спор решён",
};

export function statusMeta(map: Record<string, StatusMeta>, key: string): StatusMeta {
  return map[key] ?? { label: key.replaceAll("_", " "), tone: "neutral" };
}

export function initials(name: string): string {
  return name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase() ?? "")
    .join("");
}