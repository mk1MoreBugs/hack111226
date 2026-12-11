"use client";

import { useCallback, useEffect, useState } from "react";
import { supabase } from "@/lib/supabase";
import type { Dispute, FunnelEvent, Pilot } from "@/lib/types";

export default function OperatorPage() {
  const [events, setEvents] = useState<FunnelEvent[]>([]);
  const [disputes, setDisputes] = useState<Dispute[]>([]);
  const [pilots, setPilots] = useState<Pilot[]>([]);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setLoading(true);
    const [e, d, p] = await Promise.all([
      supabase.from("funnel_events").select("*").order("occurred_at", { ascending: false }).limit(50).returns<FunnelEvent[]>(),
      supabase.from("disputes").select("*").order("created_at", { ascending: false }).returns<Dispute[]>(),
      supabase.from("pilots").select("*").order("created_at", { ascending: false }).returns<Pilot[]>(),
    ]);
    setEvents(e.data ?? []);
    setDisputes(d.data ?? []);
    setPilots(p.data ?? []);
    setLoading(false);
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const resolve = async (id: string, decision: string) => {
    await supabase
      .from("disputes")
      .update({ status: decision === "refund" ? "resolved_refund" : "resolved_release", resolution: { decision } })
      .eq("id", id);
    await load();
  };

  const stageCounts = events.reduce<Record<string, number>>((acc, e) => {
    acc[e.type] = (acc[e.type] ?? 0) + 1;
    return acc;
  }, {});

  if (loading) return <main><h1>Кабинет оператора</h1><p className="muted">Загрузка…</p></main>;

  return (
    <main>
      <h1>Кабинет оператора</h1>

      <h2>Воронка (события)</h2>
      <div className="grid">
        {Object.entries(stageCounts).map(([type, count]) => (
          <div className="card" key={type}>
            <b>{type}</b>
            <p style={{ fontSize: 24 }}>{count}</p>
          </div>
        ))}
        {events.length === 0 && <p className="muted">Событий нет</p>}
      </div>

      <h2>Активные пилоты</h2>
      <div className="grid">
        {pilots.map((p) => (
          <div className="card" key={p.id}>
            <span className="pill">{p.status}</span>
            <p className="muted">бюджет {Number(p.budget).toLocaleString("ru")} ₽</p>
          </div>
        ))}
      </div>

      <h2>Спорные сделки</h2>
      <div className="grid">
        {disputes.map((d) => (
          <div className="card" key={d.id}>
            <span className="pill">{d.status}</span>
            <p>{d.reason}</p>
            {d.status === "opened" && (
              <>
                <button onClick={() => resolve(d.id, "release")}>Выплатить</button>{" "}
                <button className="secondary" onClick={() => resolve(d.id, "refund")}>Возврат</button>
              </>
            )}
          </div>
        ))}
        {disputes.length === 0 && <p className="muted">Споров нет</p>}
      </div>

      <h2>Лента событий воронки</h2>
      <table>
        <thead>
          <tr><th>Тип</th><th>Агрегат</th><th>Время</th></tr>
        </thead>
        <tbody>
          {events.map((e) => (
            <tr key={e.id}>
              <td>{e.type}</td>
              <td className="muted">{e.aggregate_type} {e.aggregate_id.slice(0, 8)}…</td>
              <td className="muted">{new Date(e.occurred_at).toLocaleString("ru")}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </main>
  );
}
