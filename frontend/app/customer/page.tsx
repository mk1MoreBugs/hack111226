"use client";

import * as React from "react";
import {
  Alert,
  Box,
  Card,
  CardContent,
  Snackbar,
  Stack,
  Tab,
  Tabs,
  ToggleButton,
  ToggleButtonGroup,
  Typography,
  useMediaQuery,
} from "@mui/material";
import { useTheme } from "@mui/material/styles";
import { MatchingDialog } from "@/components/MatchingDialog";
import { DiagnosticsBanner } from "@/components/customer/DiagnosticsBanner";
import { ImplementationsPanel } from "@/components/customer/ImplementationsPanel";
import { ImplementationDetailsDialog } from "@/components/customer/ImplementationDetailsDialog";
import { KpiConfirmDialog } from "@/components/customer/KpiConfirmDialog";
import { LeadDetailsDialog } from "@/components/customer/LeadDetailsDialog";
import { LeadsGrid } from "@/components/customer/LeadsGrid";
import { apiGet, apiPost, tryCall } from "@/lib/api";
import { useRemote } from "@/lib/useRemote";
import {
  EV_LEAD_SAVED,
  EV_PILOT_ASSIGNED,
  onEvent,
  type EvLeadSavedDetail,
  type EvPilotAssignedDetail,
} from "@/lib/events";
import { demoLeads, demoMilestones, demoPilots } from "@/lib/demoData";
import { publishLeadInDb, saveDraftTzInDb } from "@/lib/leads";
import { money } from "@/lib/format";
import {
  LEAD_FILTERS,
  filterCustomerLeads,
  leadFilterCounts,
  milestoneTotals,
  type CustomerLeadFilter,
} from "@/lib/implementations";
import type { Lead, Milestone, MilestoneStatus, Pilot } from "@/lib/types";

const EMPTY_STATES: Record<CustomerLeadFilter, string> = {
  all: "Здесь пока пусто. Создайте заявку через AI-диагностику.",
  draft: "Черновиков нет — все заявки из диагностики уже опубликованы.",
  unassigned: "Нет заявок без исполнителя — по всем опубликованным заявкам подобраны команды.",
  awarded: "Нет заявок с выбранным исполнителем: подберите команду и запустите внедрение.",
  in_work: "Нет внедрений в работе: назначьте исполнителя, чтобы запустить внедрение.",
  completed: "Завершённых внедрений пока нет.",
};

export default function CustomerPage() {
  const theme = useTheme();
  const [tab, setTab] = React.useState(0);
  const [filter, setFilter] = React.useState<CustomerLeadFilter>("all");
  const [snack, setSnack] = React.useState<string | null>(null);

  const leads = useRemote<Lead>(() => apiGet<Lead[]>("/api/v1/customer/leads", "decision_maker"), demoLeads);
  const pilots = useRemote<Pilot>(() => apiGet<Pilot[]>("/api/v1/customer/pilots", "decision_maker"), demoPilots);

  // Назначение исполнителя = пилот по заявке: карта lead_id → пилот даёт чип «Исполнитель» и стадию потока.
  const pilotsByLead = React.useMemo(() => {
    const map = new Map<string, Pilot>();
    pilots.data.forEach((pilot) => {
      if (pilot.lead_id) map.set(String(pilot.lead_id), pilot);
    });
    return map;
  }, [pilots.data]);

  // Живой `PilotRead` несёт этапы вложенно; в фикстурах они лежат отдельным списком.
  const milestonesByPilot = React.useMemo(() => {
    const map = new Map<string, Milestone[]>();
    let nested = 0;
    pilots.data.forEach((pilot) => {
      const list = pilot.milestones ?? [];
      if (list.length === 0) return;
      nested += list.length;
      map.set(String(pilot.id), list);
    });
    if (nested === 0) {
      demoMilestones.forEach((milestone) => {
        const key = String(milestone.pilot_id);
        map.set(key, [...(map.get(key) ?? []), milestone]);
      });
    }
    return map;
  }, [pilots.data]);

  // Оптимистичные приёмки KPI: бэкенд подтверждает транш, но UI не должен ждать ответа.
  const [statusOverrides, setStatusOverrides] = React.useState<Record<string, MilestoneStatus>>({});

  const milestonesFor = React.useCallback(
    (pilotId: string | null | undefined): Milestone[] => {
      if (!pilotId) return [];
      return (milestonesByPilot.get(String(pilotId)) ?? []).map((milestone) =>
        statusOverrides[milestone.id] ? { ...milestone, status: statusOverrides[milestone.id] } : milestone,
      );
    },
    [milestonesByPilot, statusOverrides],
  );

  // Внедрения = пилоты, привязанные к заявке заказчика.
  const implementations = React.useMemo(() => pilots.data.filter((pilot) => Boolean(pilot.lead_id)), [pilots.data]);

  const [matchingLead, setMatchingLead] = React.useState<Lead | null>(null);
  const [detailsId, setDetailsId] = React.useState<string | null>(null);
  const [detailsPilot, setDetailsPilot] = React.useState<Pilot | null>(null);
  const [confirmTarget, setConfirmTarget] = React.useState<Milestone | null>(null);

  // Drafts and published leads produced by the global AI-diagnostics dialog land here immediately.
  React.useEffect(
    () =>
      onEvent(EV_LEAD_SAVED, (event) => {
        const detail = (event as CustomEvent<EvLeadSavedDetail>).detail;
        if (!detail?.lead) return;
        leads.upsertLocal(detail.lead);
        setSnack(
          detail.lead.status === "published"
            ? `Заявка «${detail.lead.title}» опубликована — исполнители увидят её в ленте`
            : `Черновик «${detail.lead.title}» сохранён в заявках`,
        );
      }),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [],
  );

  // Назначение из глобального подбора: пилот появляется во внедрениях, заявка уходит в «awarded».
  React.useEffect(
    () =>
      onEvent(EV_PILOT_ASSIGNED, (event) => {
        const detail = (event as CustomEvent<EvPilotAssignedDetail>).detail;
        if (!detail?.pilot || !detail.lead) return;
        pilots.upsertLocal(detail.pilot);
        leads.patchLocal(String(detail.lead.id), { status: "awarded" });
        setSnack(
          `Исполнитель «${detail.pilot.performer_name ?? "из подборки"}» назначен на заявку «${detail.lead.title}»`,
        );
      }),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [],
  );

  const filterCounts = React.useMemo(() => leadFilterCounts(leads.data, pilotsByLead), [leads.data, pilotsByLead]);
  const visibleLeads = React.useMemo(
    () => filterCustomerLeads(leads.data, pilotsByLead, filter),
    [leads.data, pilotsByLead, filter],
  );

  const totals = React.useMemo(
    () => milestoneTotals(implementations.flatMap((pilot) => milestonesFor(pilot.id))),
    [implementations, milestonesFor],
  );
  const budgetTotal = React.useMemo(
    () => implementations.reduce((sum, pilot) => sum + (Number(pilot.budget) || 0), 0),
    [implementations],
  );

  const detailsLead = React.useMemo(
    () => leads.data.find((lead) => String(lead.id) === String(detailsId)) ?? null,
    [leads.data, detailsId],
  );

  /** Этапы исполнителя, назначенного на открытую заявку: рисуем в модалке заявки. */
  const detailsMilestones = React.useMemo(() => {
    if (!detailsLead) return [];
    const pilot = pilotsByLead.get(String(detailsLead.id));
    return pilot ? milestonesFor(pilot.id) : [];
  }, [detailsLead, pilotsByLead, milestonesFor]);

  const publishLead = async (lead: Lead) => {
    const outcome = await publishLeadInDb(lead);
    leads.upsertLocal(outcome.lead);
    setSnack(
      outcome.persisted
        ? `Заявка «${lead.title}» опубликована — исполнители увидят её в ленте`
        : `Заявка «${lead.title}» опубликована локально: база недоступна, исполнители её не увидят`,
    );
  };

  /** Правка «Черновика ТЗ»: PATCH сохраняет текст в заявке, локально — сразу в списке. */
  const saveDraftTz = async (lead: Lead, draftTz: string): Promise<Lead> => {
    const outcome = await saveDraftTzInDb(lead, draftTz);
    leads.upsertLocal(outcome.lead);
    setSnack(
      outcome.persisted
        ? `Черновик ТЗ «${lead.title}» сохранён`
        : "Черновик ТЗ сохранён локально: база недоступна",
    );
    return outcome.lead;
  };

  /** «В работу»: ЛПР запускает внедрение — заявка и пилот переходят в `in_pilot`. */
  const startImplementation = (lead: Lead, pilot: Pilot) => {
    leads.patchLocal(String(lead.id), { status: "in_pilot" });
    pilots.patchLocal(String(pilot.id), { status: "in_pilot" });
    void tryCall(() =>
      apiPost<Pilot>(`/api/v1/customer/leads/${lead.id}/start`, {}, "decision_maker").then((updated) => {
        if (updated) pilots.upsertLocal(updated);
        return updated;
      }),
    );
    setSnack(`Внедрение «${lead.title}» в работе — этапы дорожной карты открыты исполнителю`);
  };

  /** «Завершено»: ЛПР закрывает внедрение — этапы и остаток бюджета закрываются на бэкенде. */
  const completeImplementation = (lead: Lead, pilot: Pilot) => {
    pilots.patchLocal(String(pilot.id), { status: "completed" });
    leads.patchLocal(String(lead.id), { status: "closed" });
    setStatusOverrides((prev) => {
      const next = { ...prev };
      milestonesFor(pilot.id).forEach((milestone) => {
        if (milestone.status !== "released" && milestone.status !== "kpi_confirmed") next[milestone.id] = "released";
      });
      return next;
    });
    void tryCall(() =>
      apiPost<Pilot>(`/api/v1/customer/pilots/${pilot.id}/complete`, {}, "decision_maker").then((updated) => {
        if (updated) pilots.upsertLocal(updated);
        return updated;
      }),
    );
    setSnack(`Внедрение «${lead.title}» завершено: остаток бюджета выплачен исполнителю`);
  };

  const confirmKpi = (milestone: Milestone) => {
    setStatusOverrides((prev) => ({ ...prev, [milestone.id]: "released" }));
    void tryCall(() =>
      apiPost<unknown>(
        `/api/v1/customer/pilots/${milestone.pilot_id}/milestones/${milestone.id}/confirm-kpi`,
        {},
        "decision_maker",
      ),
    );
    setConfirmTarget(null);
    setSnack(`KPI приняты: транш ${money(milestone.tranche_amount)} выплачен исполнителю`);
  };

  const isSmall = useMediaQuery(theme.breakpoints.down("sm"));
  return (
    <Stack spacing={2.5}>
      <DiagnosticsBanner />

      {leads.usingFallback && pilots.usingFallback && (
        <Alert severity="info" variant="outlined" sx={{ borderRadius: 3 }}>
          Живых данных в базе пока нет или шлюз недоступен — показаны синтетические данные, действия применяются
          локально
        </Alert>
      )}

      <Box sx={{ borderBottom: 1, borderColor: "divider" }}>
        <Tabs
          value={tab}
          onChange={(_e, value: number) => setTab(value)}
          variant={isSmall ? "scrollable" : "standard"}
          scrollButtons="auto"
        >
          <Tab label={`Заявки (${leads.data.length})`} />
          <Tab label="Внедрения" />
        </Tabs>
      </Box>

      {/* Заявки: фильтры потока статусов + карточки */}
      {tab === 0 && (
        <Stack spacing={2}>
          <ToggleButtonGroup
            exclusive
            size="small"
            value={filter}
            onChange={(_e, value: CustomerLeadFilter | null) => value && setFilter(value)}
            sx={{ alignSelf: "flex-start", flexWrap: "wrap", gap: 1 }}
          >
            {LEAD_FILTERS.map((item) => (
              <ToggleButton
                key={item.key}
                value={item.key}
                sx={{
                  textTransform: "none",
                  borderRadius: "10px !important",
                  border: "1px solid",
                  borderColor: "divider",
                  px: 2,
                }}
              >
                {item.label} ({filterCounts[item.key]})
              </ToggleButton>
            ))}
          </ToggleButtonGroup>

          {visibleLeads.length === 0 ? (
            <Card variant="outlined">
              <CardContent sx={{ py: 4, textAlign: "center" }}>
                <Typography color="text.secondary">{EMPTY_STATES[filter]}</Typography>
              </CardContent>
            </Card>
          ) : (
            <LeadsGrid
              leads={visibleLeads}
              pilotsByLead={pilotsByLead}
              onSelect={(lead) => setDetailsId(lead.id)}
              onPublish={(lead) => void publishLead(lead)}
              onMatch={(lead) => setMatchingLead(lead)}
              onStart={startImplementation}
              onComplete={completeImplementation}
            />
          )}
        </Stack>
      )}

      {/* Внедрения: бюджет, карточки, дорожная карта в подробном описании */}
      {tab === 1 && (
        <ImplementationsPanel
          implementations={implementations}
          milestonesFor={milestonesFor}
          totals={totals}
          budgetTotal={budgetTotal}
          onOpen={(pilot) => setDetailsPilot(pilot)}
        />
      )}

      <LeadDetailsDialog
        key={detailsLead?.id ?? "closed"}
        lead={detailsLead}
        assignedTo={detailsLead ? (pilotsByLead.get(String(detailsLead.id))?.performer_name ?? null) : null}
        milestones={detailsMilestones}
        onClose={() => setDetailsId(null)}
        onSend={(lead) => void publishLead(lead)}
        onSaveDraftTz={saveDraftTz}
        onMatch={(lead) => {
          setDetailsId(null);
          setMatchingLead(lead);
        }}
      />

      <ImplementationDetailsDialog
        pilot={detailsPilot}
        lead={
          detailsPilot
            ? (leads.data.find((lead) => String(lead.id) === String(detailsPilot.lead_id)) ?? null)
            : null
        }
        milestones={milestonesFor(detailsPilot?.id)}
        onConfirmKpi={(milestone) => setConfirmTarget(milestone)}
        onClose={() => setDetailsPilot(null)}
      />

      <KpiConfirmDialog milestone={confirmTarget} onClose={() => setConfirmTarget(null)} onConfirm={confirmKpi} />

      {matchingLead && (
        <MatchingDialog
          lead={matchingLead}
          assigned={pilotsByLead.get(String(matchingLead.id)) ?? null}
          onAssigned={(pilot) => {
            pilots.upsertLocal(pilot);
            leads.patchLocal(String(pilot.lead_id), { status: "awarded" });
            setSnack(`Исполнитель ${pilot.performer_name ?? ""} назначен: создано внедрение и дорожная карта`);
          }}
          onClose={() => setMatchingLead(null)}
        />
      )}

      <Snackbar
        open={snack !== null}
        autoHideDuration={4000}
        onClose={() => setSnack(null)}
        message={snack ?? ""}
        anchorOrigin={{ vertical: "bottom", horizontal: "center" }}
      />
    </Stack>
  );
}
