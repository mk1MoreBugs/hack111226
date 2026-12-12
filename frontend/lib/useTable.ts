"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { getSupabase } from "./supabase";
import type { Row } from "./types";

export interface TableState<T> {
  data: T[];
  loading: boolean;
  /** True when the query failed / table is missing and bundled fixtures are shown instead. */
  usingFallback: boolean;
  error: string | null;
  reload: () => void;
  /** Optimistic local patch — keeps the UI responsive in demo mode. */
  patch: (id: string, changes: Partial<T>) => void;
  insert: (row: T) => void;
  /** Local-only replace-or-prepend: keeps a row that was already written to the DB from duplicating. */
  upsert: (row: T) => void;
}

/**
 * Reads a table from Supabase; if the project is not provisioned (missing table/credentials)
 * it transparently falls back to the supplied demo fixtures so the cabinet stays demo-able.
 */
export function useTable<T extends Row>(
  table: string,
  fallback: T[],
  options?: { order?: { column: string; ascending?: boolean }; eq?: Record<string, unknown>; limit?: number },
): TableState<T> {
  const [data, setData] = useState<T[]>(fallback);
  const [loading, setLoading] = useState(true);
  const [usingFallback, setUsingFallback] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [nonce, setNonce] = useState(0);
  const mounted = useRef(true);

  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
    };
  }, []);

  useEffect(() => {
    let cancelled = false;
    const run = async () => {
      setLoading(true);
      setError(null);
      const supabase = getSupabase();
      if (!supabase) {
        if (!cancelled) {
          setData(fallback);
          setUsingFallback(true);
          setLoading(false);
        }
        return;
      }
      try {
        let query = supabase.from(table).select("*");
        if (options?.eq) {
          for (const [k, v] of Object.entries(options.eq)) query = query.eq(k, v as never);
        }
        if (options?.order) query = query.order(options.order.column, { ascending: options.order.ascending ?? true });
        if (options?.limit) query = query.limit(options.limit);
        const { data: rows, error: queryError } = await query;
        if (cancelled) return;
        if (queryError) throw new Error(queryError.message);
        const list = (rows as T[] | null) ?? [];
        setData(list.length > 0 || (options?.eq ? true : false) ? list : fallback);
        setUsingFallback(list.length === 0);
      } catch (e) {
        if (cancelled) return;
        setData(fallback);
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
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [table, nonce, options?.order?.column, options?.limit, JSON.stringify(options?.eq ?? {})]);

  const reload = useCallback(() => setNonce((n) => n + 1), []);

  const patch = useCallback((id: string, changes: Partial<T>) => {
    setData((prev) => prev.map((row) => (row.id === id ? { ...row, ...changes } : row)));
    void getSupabase()?.from(table).update(changes as Record<string, unknown>).eq("id", id).then(() => undefined, () => undefined);
  }, [table]);

  const insert = useCallback((row: T) => {
    setData((prev) => [row, ...prev]);
    const payload: Record<string, unknown> = { ...row };
    delete payload.id;
    void getSupabase()?.from(table).insert(payload).then(() => undefined, () => undefined);
  }, [table]);

  const upsert = useCallback((row: T) => {
    setData((prev) => (prev.some((item) => item.id === row.id) ? prev.map((item) => (item.id === row.id ? row : item)) : [row, ...prev]));
  }, []);

  return { data, loading, usingFallback, error, reload, patch, insert, upsert };
}