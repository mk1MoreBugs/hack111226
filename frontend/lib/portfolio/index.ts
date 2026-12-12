import type { PortfolioCase } from "@/lib/types";
import { operationsPortfolioCases } from "./operations";
import { salesPortfolioCases } from "./sales";

/**
 * Reference-кейсы демо-датасета: подтверждены заказчиком, но не привязаны к пилоту на платформе.
 * Разложены по направлениям автоматизации, чтобы карточки читались как реальное портфолио.
 */
export const demoPortfolioCases: PortfolioCase[] = [
  ...salesPortfolioCases,
  ...operationsPortfolioCases,
];

const confirmedTime = (item: PortfolioCase): number => Date.parse(item.confirmed_at ?? item.created_at);

/** Портфолио исполнителя: свежие подтверждения сверху. */
export function portfolioFor(
  performerId: string,
  cases: PortfolioCase[] = demoPortfolioCases,
): PortfolioCase[] {
  return cases
    .filter((item) => item.performer_profile_id === performerId)
    .sort((a, b) => confirmedTime(b) - confirmedTime(a));
}

/**
 * Число для зелёной плашки «N подтверждённых кейсов». Считается по тому же списку,
 * который рендерится в портфолио, поэтому плашка и портфолио не могут разойтись.
 */
export function confirmedCasesCount(
  performerId: string,
  cases: PortfolioCase[] = demoPortfolioCases,
): number {
  return portfolioFor(performerId, cases).length;
}

/** Название кейса: у reference-кейсов из API приходит только `task` (название + проблема). */
export function caseTitle(item: PortfolioCase): string {
  return item.title ?? item.task ?? item.industry;
}
