import type { Lead, LeadStatus, Milestone, Pilot, PilotStatus } from "./types";

/**
 * Поток статусов заявки заказчика:
 * Черновик → Опубликован → Исполнитель выбран → В работе → Завершено.
 *
 * Модуль намеренно чистый (без React): его используют страница кабинета,
 * карточки внедрений и проверочный скрипт фильтров.
 */

export type CustomerLeadStage = "draft" | "published" | "awarded" | "in_work" | "completed";
/** Отменённая заявка остаётся вне потока: чип показывает её сырой статус. */
export type CustomerLeadStageOrCancelled = CustomerLeadStage | "cancelled";
export type CustomerLeadFilter = "all" | "draft" | "unassigned" | "awarded" | "in_work" | "completed";

/** Фильтры вкладки «Заявки»: каждая карточка попадает ровно в один фильтр. */
export const LEAD_FILTERS: readonly { key: CustomerLeadFilter; label: string }[] = [
  { key: "all", label: "Все" },
  { key: "draft", label: "Черновики" },
  { key: "unassigned", label: "Без исполнителя" },
  { key: "awarded", label: "Исполнитель выбран" },
  { key: "in_work", label: "В работе" },
  { key: "completed", label: "Завершено" },
];

/**
 * Пилот в этих статусах означает «внедрение уже идёт»: дорожная карта согласована
 * и ЛПР нажал «В работу».
 */
const IN_WORK_PILOT_STATUSES: readonly PilotStatus[] = ["in_pilot", "kpi_review", "disputed"];

/** Пилот назначен, но внедрение ещё не запущено: карточка стоит на стадии «Исполнитель выбран». */
const ASSIGNED_PILOT_STATUSES: readonly PilotStatus[] = ["roadmap_pending", "sandbox_ready"];

export function isInWorkPilotStatus(status: PilotStatus): boolean {
  return IN_WORK_PILOT_STATUSES.includes(status);
}

export function isAssignedPilotStatus(status: PilotStatus): boolean {
  return ASSIGNED_PILOT_STATUSES.includes(status);
}

const STAGE_TO_LEAD_STATUS: Record<CustomerLeadStage, LeadStatus> = {
  draft: "draft",
  published: "published",
  awarded: "awarded",
  in_work: "in_pilot",
  completed: "closed",
};

/** Стадия потока → статус заявки для чипа `LeadCard`. */
export function stageToLeadStatus(stage: CustomerLeadStage): LeadStatus {
  return STAGE_TO_LEAD_STATUS[stage];
}

/** Пилот, которого можно считать назначенным исполнителем: отменённый не в счёт. */
function assignedPilotOf(pilot?: Pick<Pilot, "status"> | null): Pick<Pilot, "status"> | null {
  if (!pilot) return null;
  return pilot.status === "cancelled" ? null : pilot;
}

/**
 * Стадия заявки в потоке
 * Черновик → Опубликован → Исполнитель выбран → В работе → Завершено.
 *
 * Назначенный пилот сам по себе двигает заявку только в «Исполнитель выбран»:
 * «В работе» начинается с явного действия ЛПР (`POST /customer/leads/{id}/start`),
 * поэтому стадия читается и из статуса пилота, и из статуса заявки.
 */
export function stageOf(
  lead: Pick<Lead, "status">,
  pilot?: Pick<Pilot, "status"> | null,
): CustomerLeadStageOrCancelled {
  if (lead.status === "cancelled") return "cancelled";
  if (lead.status === "closed") return "completed";
  if (pilot?.status === "completed") return "completed";

  const assigned = assignedPilotOf(pilot);
  const inWork = lead.status === "in_pilot" || (assigned ? isInWorkPilotStatus(assigned.status) : false);

  switch (lead.status) {
    case "draft":
      return "draft";
    case "published":
    case "matching":
      // Заявка в подборе: исполнителя ещё нет, значит «Опубликован».
      return assigned ? (inWork ? "in_work" : "awarded") : "published";
    case "in_pilot":
      return "in_work";
    default:
      // `awarded` без живого исполнителя — исполнитель отвалился, заявка вернулась в подбор.
      if (!assigned) return "published";
      // Исполнитель выбран, но внедрение запускается кнопкой «В работу».
      return inWork ? "in_work" : "awarded";
  }
}

/**
 * Фильтры вкладки «Заявки».
 * - `draft` — черновики из диагностики;
 * - `unassigned` — опубликованные/назначенные заявки, по которым нет живого исполнителя;
 * - `awarded` — исполнитель выбран, внедрение ещё не запущено;
 * - `in_work` / `completed` — стадии внедрения;
 * - `all` — всё, включая отменённые (у них остаётся сырой чип).
 */
export function filterCustomerLeads(
  leads: readonly Lead[],
  pilotsByLead: ReadonlyMap<string, Pick<Pilot, "status">>,
  filter: CustomerLeadFilter,
): Lead[] {
  if (filter === "all") return [...leads];

  return leads.filter((lead) => {
    const assigned = assignedPilotOf(pilotsByLead.get(String(lead.id)));
    const stage = stageOf(lead, pilotsByLead.get(String(lead.id)) ?? null);
    if (stage === "cancelled") return false;

    switch (filter) {
      case "draft":
        return stage === "draft";
      case "unassigned":
        return !assigned && (stage === "published" || stage === "awarded");
      case "awarded":
        return Boolean(assigned) && stage === "awarded";
      case "in_work":
        return stage === "in_work";
      case "completed":
        return stage === "completed";
      default:
        return true;
    }
  });
}

export function leadFilterCounts(
  leads: readonly Lead[],
  pilotsByLead: ReadonlyMap<string, Pick<Pilot, "status">>,
): Record<CustomerLeadFilter, number> {
  const counts: Record<CustomerLeadFilter, number> = {
    all: 0,
    draft: 0,
    unassigned: 0,
    awarded: 0,
    in_work: 0,
    completed: 0,
  };
  (Object.keys(counts) as CustomerLeadFilter[]).forEach((key) => {
    counts[key] = filterCustomerLeads(leads, pilotsByLead, key).length;
  });
  return counts;
}

export interface MilestoneTotals {
  count: number;
  releasedCount: number;
  totalAmount: number;
  releasedAmount: number;
  pendingAmount: number;
  /** Доля выплаченных траншей 0..1 для LinearProgress. */
  progress: number;
}

export function milestoneTotals(milestones: readonly Milestone[]): MilestoneTotals {
  let totalAmount = 0;
  let releasedAmount = 0;
  let releasedCount = 0;

  milestones.forEach((milestone) => {
    const amount = Number(milestone.tranche_amount ?? 0);
    if (!Number.isFinite(amount)) return;
    totalAmount += amount;
    if (milestone.status === "released") {
      releasedCount += 1;
      releasedAmount += amount;
    }
  });

  return {
    count: milestones.length,
    releasedCount,
    totalAmount,
    releasedAmount,
    pendingAmount: totalAmount - releasedAmount,
    progress: totalAmount > 0 ? releasedAmount / totalAmount : 0,
  };
}
