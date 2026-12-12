"use client";

import * as React from "react";

import { dateTime, relativeTime, shortDate } from "@/lib/format";

/**
 * Гидрационно-безопасный вывод дат.
 *
 * Демо-фикстуры строятся от текущего момента (`Date.now()`), а форматирование
 * зависит от таймзоны машины: сервер рендерит UTC, браузер — локальное время,
 * и React падает с «Hydration failed because the server rendered text didn't
 * match the client». Поэтому SSR отдаёт заглушку, а реальную дату показываем
 * только после гидрации — там уже работает один и тот же источник времени.
 */
const emptySubscribe = () => () => {};

export function useHydrated(): boolean {
  return React.useSyncExternalStore(
    emptySubscribe,
    () => true,
    () => false,
  );
}

export type ClientTimeMode = "dateTime" | "relative" | "shortDate";

const FORMATTERS: Record<ClientTimeMode, (value: string | null | undefined) => string> = {
  dateTime,
  relative: relativeTime,
  shortDate,
};

export function ClientTime({
  value,
  mode = "dateTime",
  placeholder = "—",
}: {
  value: string | null | undefined;
  mode?: ClientTimeMode;
  placeholder?: string;
}) {
  const hydrated = useHydrated();
  if (!hydrated) return <>{placeholder}</>;
  return <>{FORMATTERS[mode](value)}</>;
}
