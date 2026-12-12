import { ApiError, apiPost } from "./api";
import type { Matching, Pilot, WeightsProfile } from "./types";

/** Профили весов движка v2: меняют баланс компонентов, а не список кандидатов. */
export const WEIGHTS_PROFILES: { key: WeightsProfile; label: string; hint: string }[] = [
  { key: "balanced", label: "Сбалансированный", hint: "Смысл задачи, отрасль и подтверждённые кейсы весят примерно одинаково." },
  { key: "cheap", label: "Дешевле", hint: "Выше вес коммерческих условий и скорости ответа." },
  { key: "fast", label: "Быстрее", hint: "Выше вес доступности исполнителя в срок пилота." },
  { key: "quality", label: "Качество", hint: "Выше вес подтверждённых кейсов и доверия к исполнителю." },
];

const COMPONENT_LABELS: Record<string, string> = {
  semantic: "Смысловое совпадение",
  domain: "Отрасль и домен",
  evidence: "Подтверждённые кейсы",
  systems: "Совпадение систем",
  commercial: "Бюджет и условия",
  trust: "Доверие и репутация",
  availability: "Доступность",
  responsiveness: "Скорость ответа",
};

const FILTER_REASONS: Record<string, string> = {
  budget_below_minimum: "Бюджет ниже минимума",
  unavailable: "Недоступен в срок",
  compliance_conflict: "Конфликт комплаенса",
};

/** Ключ компонента скоринга → человекочитаемое название; неизвестный ключ не теряем. */
export function componentLabel(key: string): string {
  return COMPONENT_LABELS[key] ?? key;
}

/** Код жёсткого фильтра → причина отказа; неизвестный код показываем как есть. */
export function filterReason(code: string): string {
  return FILTER_REASONS[code] ?? code;
}

export function weightsProfileLabel(profile: string | null | undefined): string {
  return WEIGHTS_PROFILES.find((item) => item.key === profile)?.label ?? "Сбалансированный";
}

/** Заявки из фикстур имеют id вида `lead-01` — двигатель работает только с UUID из базы. */
export const UUID_PATTERN = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

export function generateMatching(leadId: string, weightsProfile: WeightsProfile, force: boolean): Promise<Matching> {
  return apiPost<Matching>(
    `/api/v1/customer/leads/${leadId}/matchings`,
    { weights_profile: weightsProfile, force },
    "decision_maker",
  );
}

/**
 * Назначение исполнителя из подборки: пилот создаётся сразу, отклик исполнителя не нужен.
 * Идемпотентности нет — повтор вернёт 409, диалог покажет «уже назначен».
 */
export function assignPerformer(
  leadId: string,
  performerProfileId: string,
  mentorMenteeLinkId?: string | null,
): Promise<Pilot> {
  return apiPost<Pilot>(
    `/api/v1/customer/leads/${leadId}/assign`,
    { performer_profile_id: performerProfileId, mentor_mentee_link_id: mentorMenteeLinkId ?? null },
    "decision_maker",
  );
}

/** Текст ошибки назначения: 409 — по заявке уже есть исполнитель, 403 — чужая заявка. */
export function assignErrorText(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.status === 409) return "По этой заявке исполнитель уже назначен — обновите страницу.";
    if (error.status === 403) return "Назначить исполнителя может только владелец заявки.";
    if (error.status === 404) return "Заявка или исполнитель не найдены в базе.";
    if (error.status === 422) return "Шлюз не принял назначение: исполнитель не сохранён в базе.";
    return `Шлюз ответил ошибкой ${error.status}: ${error.message}`;
  }
  return "Шлюз недоступен — назначение не сохранено. Запустите backend и повторите.";
}

/**
 * Текст ошибки для диалога подборки. Синтетическую подборку вместо реальной не подставляем:
 * ЛПР должен видеть, что движок не ответил, и почему.
 */
export function matchingErrorText(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.status === 403) return "Подборка недоступна: заявка принадлежит другому заказчику.";
    if (error.status === 404) return "Заявка не найдена в базе — возможно, она ещё не сохранена.";
    if (error.status === 422) return "Шлюз не принял запрос: проверьте, что заявка сохранена в базе и веса заданы верно.";
    return `Движок подбора ответил ошибкой ${error.status}: ${error.message}`;
  }
  return "Шлюз недоступен, подборка не рассчитана. Запустите backend и повторите — демо-данные вместо подборки не показываются.";
}
