"use client";

import { useCallback, useEffect, useState } from "react";
import { supabase } from "@/lib/supabase";
import { SEED } from "@/lib/constants";
import type { Lead, PortfolioCase, Proposal } from "@/lib/types";

export default function PerformerPage() {
  const [leads, setLeads] = useState<Lead[]>([]);
  const [proposals, setProposals] = useState<Proposal[]>([]);
  const [portfolio, setPortfolio] = useState<PortfolioCase[]>([]);
  const [leadId, setLeadId] = useState("");
  const [coverLetter, setCoverLetter] = useState("");
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setLoading(true);
    const [l, p, c] = await Promise.all([
      supabase.from("leads").select("*").eq("status", "published").order("created_at", { ascending: false }).returns<Lead[]>(),
      supabase.from("proposals").select("*").order("created_at", { ascending: false }).returns<Proposal[]>(),
      supabase.from("portfolio_cases").select("*").order("confirmed_at", { ascending: false }).returns<PortfolioCase[]>(),
    ]);
    setLeads(l.data ?? []);
    setProposals(p.data ?? []);
    setPortfolio(c.data ?? []);
    setLoading(false);
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const submit = async () => {
    if (!leadId) return;
    await supabase.from("proposals").insert({
      lead_id: leadId,
      owner_user_id: SEED.performerUser,
      performer_profile_id: SEED.performerProfile,
      mentor_mentee_link_id: null,
      team_composition: [{ user_id: SEED.performerUser, full_name: "Мария Ковалёва", role: "performer" }],
      review_terms: { reviewer: "mentor", cadence: "weekly" },
      cover_letter: coverLetter,
      status: "submitted",
    });
    setCoverLetter("");
    setLeadId("");
    await load();
  };

  if (loading) return <main><h1>Кабинет исполнителя</h1><p className="muted">Загрузка…</p></main>;

  return (
    <main>
      <h1>Кабинет исполнителя / Наставник + Стажёр</h1>

      <h2>Лента структурированных лидов</h2>
      <div className="grid">
        {leads.map((lead) => (
          <div className="card" key={lead.id}>
            <b>{lead.title}</b>
            <p className="muted">{lead.industry} · бюджет {Number(lead.budget).toLocaleString("ru")} ₽</p>
            <p>{lead.pain}</p>
            <button className="secondary" onClick={() => setLeadId(lead.id)}>
              Откликнуться
            </button>
          </div>
        ))}
        {leads.length === 0 && <p className="muted">Опубликованных лидов нет</p>}
      </div>

      {leadId && (
        <div className="card" style={{ marginTop: 16 }}>
          <h2>Отклик на микропилот</h2>
          <textarea
            rows={3}
            style={{ width: "100%", marginBottom: 8 }}
            placeholder="Сопроводительное письмо / условия ревью"
            value={coverLetter}
            onChange={(e) => setCoverLetter(e.target.value)}
          />
          <button onClick={submit}>Подать отклик</button>{" "}
          <button className="secondary" onClick={() => setLeadId("")}>Отмена</button>
        </div>
      )}

      <h2>Мои отклики</h2>
      <div className="grid">
        {proposals.map((p) => (
          <div className="card" key={p.id}>
            <span className="pill">{p.status}</span>
            <p className="muted">лид {p.lead_id.slice(0, 8)}…</p>
            <p>{p.cover_letter}</p>
          </div>
        ))}
        {proposals.length === 0 && <p className="muted">Откликов нет</p>}
      </div>

      <h2>Портфолио подтверждённых кейсов</h2>
      <div className="grid">
        {portfolio.map((c) => (
          <div className="card" key={c.id}>
            <b>{c.task}</b> <span className="pill">{c.industry}</span>
            <p className="muted">план KPI: {c.plan_kpis.map((k) => k.code).join(", ")}</p>
          </div>
        ))}
        {portfolio.length === 0 && <p className="muted">Подтверждённых кейсов нет</p>}
      </div>
    </main>
  );
}
