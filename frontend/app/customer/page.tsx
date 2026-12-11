"use client";

import { useCallback, useEffect, useState } from "react";
import { supabase } from "@/lib/supabase";
import type { Lead, Milestone, Pilot, SandboxDataset } from "@/lib/types";

export default function CustomerPage() {
  const [leads, setLeads] = useState<Lead[]>([]);
  const [pilots, setPilots] = useState<Pilot[]>([]);
  const [milestones, setMilestones] = useState<Milestone[]>([]);
  const [datasets, setDatasets] = useState<SandboxDataset[]>([]);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setLoading(true);
    const [l, p, m, d] = await Promise.all([
      supabase.from("leads").select("*").order("created_at", { ascending: false }).returns<Lead[]>(),
      supabase.from("pilots").select("*").order("created_at", { ascending: false }).returns<Pilot[]>(),
      supabase.from("milestones").select("*").order("seq").returns<Milestone[]>(),
      supabase.from("sandbox_datasets").select("*").returns<SandboxDataset[]>(),
    ]);
    setLeads(l.data ?? []);
    setPilots(p.data ?? []);
    setMilestones(m.data ?? []);
    setDatasets(d.data ?? []);
    setLoading(false);
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const publish = async (id: string) => {
    await supabase.from("leads").update({ status: "published" }).eq("id", id);
    await load();
  };

  const confirmKpi = async (id: string) => {
    await supabase.from("milestones").update({ status: "kpi_confirmed" }).eq("id", id);
    await load();
  };

  if (loading) return <main><h1>Кабинет ЛПР</h1><p className="muted">Загрузка…</p></main>;

  return (
    <main>
      <h1>Кабинет ЛПР</h1>

      <h2>Заявки / ТЗ</h2>
      <div className="grid">
        {leads.map((lead) => (
          <div className="card" key={lead.id}>
            <b>{lead.title}</b> <span className="pill">{lead.status}</span>
            <p className="muted">{lead.industry} · бюджет {Number(lead.budget).toLocaleString("ru")} ₽</p>
            <p>{lead.pain}</p>
            {lead.status === "draft" && (
              <button onClick={() => publish(lead.id)}>Опубликовать</button>
            )}
          </div>
        ))}
        {leads.length === 0 && <p className="muted">Заявок пока нет</p>}
      </div>

      <h2>Пилоты и этапы</h2>
      <div className="grid">
        {pilots.map((pilot) => {
          const ms = milestones.filter((m) => m.pilot_id === pilot.id);
          return (
            <div className="card" key={pilot.id}>
              <b>Пилот</b> <span className="pill">{pilot.status}</span>
              <p className="muted">бюджет {Number(pilot.budget).toLocaleString("ru")} ₽</p>
              {ms.map((m) => (
                <div key={m.id} style={{ marginTop: 8 }}>
                  <span className="pill">{m.status}</span> {m.name}
                  <br />
                  <span className="muted">транш {Number(m.tranche_amount).toLocaleString("ru")} ₽</span>{" "}
                  {m.status !== "kpi_confirmed" && m.status !== "released" && (
                    <button className="secondary" onClick={() => confirmKpi(m.id)}>
                      Подтвердить KPI
                    </button>
                  )}
                </div>
              ))}
            </div>
          );
        })}
        {pilots.length === 0 && <p className="muted">Пилотов пока нет</p>}
      </div>

      <h2>Датасеты песочницы</h2>
      <div className="grid">
        {datasets.map((d) => (
          <div className="card" key={d.id}>
            <b>{d.title}</b> <span className="pill">{d.kind}</span>
            <p className="muted">{d.industry} · обезличен: {d.is_anonymized ? "да" : "нет"}</p>
          </div>
        ))}
      </div>
    </main>
  );
}
