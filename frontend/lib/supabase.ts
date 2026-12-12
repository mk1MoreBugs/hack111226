import { createClient, type SupabaseClient } from "@supabase/supabase-js";

/**
 * Supabase client is optional: the frontend must render (and be demo-able) even when
 * the project has no tables/credentials yet. `getSupabase()` returns null in that case
 * and the data layer falls back to bundled demo fixtures.
 */
let client: SupabaseClient | null = null;
let resolved = false;

export function getSupabase(): SupabaseClient | null {
  if (resolved) return client;
  resolved = true;
  const url = process.env.NEXT_PUBLIC_SUPABASE_URL;
  const key = process.env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY;
  if (!url || !key) {
    client = null;
    return client;
  }
  try {
    client = createClient(url, key, { auth: { persistSession: false } });
  } catch {
    client = null;
  }
  return client;
}

export const isDemoMode = () => getSupabase() === null;

/**
 * Fire-and-forget remote mutation. The Supabase builder is a PromiseLike (not a Promise),
 * and tables may be unprovisioned, so failures are swallowed to keep the demo UI alive.
 */
export async function tryRemote(mutate: () => PromiseLike<unknown>): Promise<void> {
  if (!getSupabase()) return;
  try {
    await mutate();
  } catch {
    // Table missing or offline — optimistic local state already updated the UI.
  }
}