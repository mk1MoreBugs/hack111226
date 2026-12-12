"use client";

import * as React from "react";
import { apiGet } from "@/lib/api";
import { demoFunnelEvents } from "@/lib/demoData";
import type { FunnelEvent, PersonaRef } from "@/lib/types";

/** `FunnelEventPage` шлюза: журнал отдаёт страницу вместе с полным числом событий. */
interface EventsPage {
  items: FunnelEvent[];
  total: number;
}

export interface OperatorFeed {
  events: FunnelEvent[];
  /** Всего событий в базе, а не только загруженная страница — для подписи «N из M». */
  total: number;
  loading: boolean;
  usingFallback: boolean;
  error: string | null;
  reload: () => void;
}

/** Бэкенд ограничивает `limit` двумя сотнями: аудит открывается на всей свежей истории. */
const EVENTS_LIMIT = 200;

/**
 * Журнал событий платформы с откатом на demo-фикстуры. Отдельный хук, а не `useRemote`:
 * аудиту нужен `total` из `FunnelEventPage`, который список потерял бы.
 */
export function useOperatorFeed(): OperatorFeed {
  const [events, setEvents] = React.useState<FunnelEvent[]>(demoFunnelEvents);
  const [total, setTotal] = React.useState(demoFunnelEvents.length);
  const [loading, setLoading] = React.useState(true);
  const [usingFallback, setUsingFallback] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);
  const [nonce, setNonce] = React.useState(0);

  React.useEffect(() => {
    let cancelled = false;

    const run = async () => {
      setLoading(true);
      setError(null);
      try {
        const page = await apiGet<EventsPage>(`/api/v1/operator/funnel-events?limit=${EVENTS_LIMIT}`, "operator");
        if (cancelled) return;
        if (page.items.length > 0) {
          setEvents(page.items);
          setTotal(page.total);
          setUsingFallback(false);
        } else {
          setEvents(demoFunnelEvents);
          setTotal(demoFunnelEvents.length);
          setUsingFallback(true);
        }
      } catch (e) {
        if (cancelled) return;
        setEvents(demoFunnelEvents);
        setTotal(demoFunnelEvents.length);
        setUsingFallback(true);
        setError(e instanceof Error ? e.message : "Не удалось загрузить журнал событий");
      } finally {
        if (!cancelled) setLoading(false);
      }
    };

    void run();
    return () => {
      cancelled = true;
    };
  }, [nonce]);

  const reload = React.useCallback(() => setNonce((n) => n + 1), []);

  return { events, total, loading, usingFallback, error, reload };
}

export type ActorNameResolver = (userId: string | null | undefined) => string;

/** Идентификаторы акторов из demoData: иначе фикстуры в аудите выглядели бы сырыми id. */
const DEMO_ACTOR_LABELS: Record<string, string> = {
  "user-customer": "Заказчик (демо)",
  "user-performer": "Исполнитель (демо)",
  system: "Система",
};

/**
 * Резолвер `actor_user_id -> ФИО` по справочнику демо-персон. Ошибка загрузки не ломает
 * аудит: в этом случае актор остаётся сырым id, а не пустой строкой.
 */
export function useActorNames(): ActorNameResolver {
  const [names, setNames] = React.useState<Record<string, string>>({});

  React.useEffect(() => {
    let cancelled = false;

    const run = async () => {
      try {
        const personas = await apiGet<PersonaRef[]>("/api/v1/demo/personas", "operator");
        if (cancelled) return;
        setNames(Object.fromEntries(personas.map((p) => [p.user_id, p.full_name])));
      } catch {
        // Справочник персон необязателен для чтения журнала — молча остаёмся на сырых id.
      }
    };

    void run();
    return () => {
      cancelled = true;
    };
  }, []);

  return React.useCallback<ActorNameResolver>(
    (userId) => {
      if (!userId) return "—";
      return names[userId] ?? DEMO_ACTOR_LABELS[userId] ?? userId;
    },
    [names],
  );
}
