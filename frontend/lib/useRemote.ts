"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import type { Row } from "./types";

export interface RemoteState<T> {
  data: T[];
  loading: boolean;
  /** true, когда API недоступен/пуст и показаны demo-фикстуры */
  usingFallback: boolean;
  error: string | null;
  reload: () => void;
  patchLocal: (id: string, changes: Partial<T>) => void;
  upsertLocal: (row: T) => void;
  insertLocal: (row: T) => void;
}

/**
 * Читает список через загрузчик (`apiGet(...)`) и прозрачно откатывается на demo-фикстуры,
 * если шлюз недоступен или вернул пустой список. Мутации — только локальные (оптимистичные),
 * реальные запросы делаются отдельно через `tryCall`, чтобы демо не зависело от бэкенда.
 */
export function useRemote<T extends Row>(loader: () => Promise<T[]>, fallback: T[], deps: unknown[] = []): RemoteState<T> {
  const [data, setData] = useState<T[]>(fallback);
  const [loading, setLoading] = useState(true);
  const [usingFallback, setUsingFallback] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [nonce, setNonce] = useState(0);

  // Загрузчик и фикстуры держим в ref: их новая идентичность на каждом рендере
  // не должна перезапускать эффект загрузки.
  const loaderRef = useRef(loader);
  const fallbackRef = useRef(fallback);
  useEffect(() => {
    loaderRef.current = loader;
    fallbackRef.current = fallback;
  });

  useEffect(() => {
    let cancelled = false;

    const run = async () => {
      setLoading(true);
      setError(null);
      try {
        const rows = await loaderRef.current();
        if (cancelled) return;
        if (rows.length > 0) {
          setData(rows);
          setUsingFallback(false);
        } else {
          setData(fallbackRef.current);
          setUsingFallback(true);
        }
      } catch (e) {
        if (cancelled) return;
        setData(fallbackRef.current);
        setUsingFallback(true);
        setError(e instanceof Error ? e.message : "Не удалось загрузить данные");
      } finally {
        if (!cancelled) setLoading(false);
      }
    };

    void run();
    return () => {
      cancelled = true;
    };
    // Список зависимостей задаёт вызывающая сторона: хук не знает, от чего зависит загрузчик.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, nonce]);

  const reload = useCallback(() => setNonce((n) => n + 1), []);

  const patchLocal = useCallback((id: string, changes: Partial<T>) => {
    setData((prev) => prev.map((row) => (row.id === id ? { ...row, ...changes } : row)));
  }, []);

  const upsertLocal = useCallback((row: T) => {
    setData((prev) => (prev.some((item) => item.id === row.id) ? prev.map((item) => (item.id === row.id ? row : item)) : [row, ...prev]));
  }, []);

  const insertLocal = useCallback((row: T) => {
    setData((prev) => [row, ...prev]);
  }, []);

  return { data, loading, usingFallback, error, reload, patchLocal, upsertLocal, insertLocal };
}
