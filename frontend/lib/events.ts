import type { Lead, Pilot } from "./types";

/** Cross-component bus so cabinet pages can open the global AI-diagnostics dialog. */
export const EV_OPEN_DIAGNOSTICS = "ai-funnel:open-diagnostics";
export const EV_LEAD_SAVED = "ai-funnel:lead-saved";
export const EV_OPEN_MATCHING = "ai-funnel:open-matching";
export const EV_PILOT_ASSIGNED = "ai-funnel:pilot-assigned";

export function emitOpenDiagnostics(): void {
  if (typeof window !== "undefined") window.dispatchEvent(new Event(EV_OPEN_DIAGNOSTICS));
}

export interface EvLeadSavedDetail {
  lead: Lead;
  /** False when the database was unreachable and the lead lives only in the browser. */
  persisted: boolean;
}

/** Emitted after the diagnostics dialog stored a draft or sent a published lead. */
export function emitLeadSaved(lead: Lead, persisted: boolean): void {
  if (typeof window !== "undefined") {
    window.dispatchEvent(new CustomEvent<EvLeadSavedDetail>(EV_LEAD_SAVED, { detail: { lead, persisted } }));
  }
}

/** Диагностика отправила заявку — сразу открываем подбор исполнителей. */
export function emitOpenMatching(lead: Lead): void {
  if (typeof window !== "undefined") {
    window.dispatchEvent(new CustomEvent<{ lead: Lead }>(EV_OPEN_MATCHING, { detail: { lead } }));
  }
}

export interface EvPilotAssignedDetail {
  pilot: Pilot;
  /** Заявка уже переведена в `awarded` — страницы обновляют карточку без перезагрузки. */
  lead: Lead;
}

/** Исполнитель назначен из глобального подбора: кабинеты обновляют пилоты и статус заявки. */
export function emitPilotAssigned(pilot: Pilot, lead: Lead): void {
  if (typeof window !== "undefined") {
    window.dispatchEvent(new CustomEvent<EvPilotAssignedDetail>(EV_PILOT_ASSIGNED, { detail: { pilot, lead } }));
  }
}

/** Subscribe helper for client components; returns the unsubscribe function. */
export function onEvent<T extends string>(name: T, handler: (event: Event) => void): () => void {
  if (typeof window === "undefined") return () => {};
  window.addEventListener(name, handler);
  return () => window.removeEventListener(name, handler);
}
