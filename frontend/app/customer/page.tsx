"use client";

import * as React from "react";
import {
  Alert,
  Box,
  Button,
  Card,
  CardContent,
  Chip,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  Divider,
  LinearProgress,
  Snackbar,
  Stack,
  Tab,
  Tabs,
  ToggleButton,
  ToggleButtonGroup,
  Typography,
  useMediaQuery,
} from "@mui/material";
import SmartToyRoundedIcon from "@mui/icons-material/SmartToyRounded";
import CheckCircleRoundedIcon from "@mui/icons-material/CheckCircleRounded";
import ErrorRoundedIcon from "@mui/icons-material/ErrorRounded";
import LockRoundedIcon from "@mui/icons-material/LockRounded";
import PublishedWithChangesRoundedIcon from "@mui/icons-material/PublishedWithChangesRounded";
import ScienceRoundedIcon from "@mui/icons-material/ScienceRounded";
import AssignmentTurnedInRoundedIcon from "@mui/icons-material/AssignmentTurnedInRounded";
import { alpha, useTheme } from "@mui/material/styles";
import { LeadCard, SectionHeader, ToneChip } from "@/components/market";
import { useTable } from "@/lib/useTable";
import { emitOpenDiagnostics, EV_LEAD_CREATED, onEvent } from "@/lib/events";
import { demoDatasets, demoLeads, demoMilestones, demoPilots, demoRunResults } from "@/lib/demoData";
import { getSupabase, tryRemote } from "@/lib/supabase";
import { compactMoney, formatKpiValue, money, percent, statusMeta, MILESTONE_STATUS } from "@/lib/format";
import { tonal, useTokens } from "@/lib/theme";
import type { Lead, Milestone, Pilot, SandboxDataset, SandboxRunResult } from "@/lib/types";

type LeadFilter = "all" | "draft" | "open" | "pilot";

const LEAD_FILTERS: { key: LeadFilter; label: string }[] = [
  { key: "all", label: "Все" },
  { key: "draft", label: "Черновики" },
  { key: "open", label: "Открытые" },
  { key: "pilot", label: "В работе" },
];

export default function CustomerPage() {
  const tokens = useTokens();
  const theme = useTheme();
  const [tab, setTab] = React.useState(0);
  const [filter, setFilter] = React.useState<LeadFilter>("all");
  const [snack, setSnack] = React.useState<string | null>(null);

  const leads = useTable<Lead>("leads", demoLeads, { order: { column: "created_at", ascending: false } });
  const pilots = useTable<Pilot>("pilots", demoPilots);
  const milestones = useTable<Milestone>("milestones", demoMilestones, { order: { column: "seq", ascending: true } });
  const datasets = useTable<SandboxDataset>("sandbox_datasets", demoDatasets);
  const runs = useTable<SandboxRunResult>("sandbox_run_results", demoRunResults, { order: { column: "created_at", ascending: false } });

  // New drafts produced by the global AI-diagnostics dialog land here immediately.
  React.useEffect(
    () =>
      onEvent(EV_LEAD_CREATED, (event) => {
        const detail = (event as CustomEvent<{ lead: Lead }>).detail;
        if (detail?.lead) {
          leads.insert(detail.lead);
          setSnack(`Черновик «${detail.lead.title}» добавлен в заявку`);
        }
      }),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [],
  );

  const filteredLeads = React.useMemo(() => {
    switch (filter) {
      case "draft":
        return leads.data.filter((lead) => lead.status === "draft");
      case "open":
        return leads.data.filter((lead) => ["published", "matching", "awarded"].includes(lead.status));
      case "pilot":
        return leads.data.filter((lead) => ["in_sandbox", "in_pilot", "closed"].includes(lead.status));
      default:
        return leads.data;
    }
  }, [leads.data, filter]);

  const publishLead = (lead: Lead) => {
    leads.patch(lead.id, { status: "published" });
    void tryRemote(() => getSupabase()?.from("leads").update({ status: "published" }).eq("id", lead.id) ?? Promise.resolve());
    setSnack(`Заявка «${lead.title}» опубликована — исполнители увидят её в ленте`);
  };

  const currentPilot = pilots.data[0];
  const pilotMilestones = React.useMemo(
    () => milestones.data.filter((m) => String(m.pilot_id) === String(currentPilot?.id ?? "")),
    [milestones.data, currentPilot],
  );

  const releasedCount = pilotMilestones.filter((m) => m.status === "released").length;
  const escrowHeld = pilotMilestones.filter((m) => m.status !== "released").reduce((sum, m) => sum + Number(m.tranche_amount ?? 0), 0);
  const escrowReleased = pilotMilestones.filter((m) => m.status === "released").reduce((sum, m) => sum + Number(m.tranche_amount ?? 0), 0);

  const [confirmTarget, setConfirmTarget] = React.useState<Milestone | null>(null);

  const confirmKpi = (milestone: Milestone) => {
    milestones.patch(milestone.id, { status: "released" });
    void tryRemote(() => getSupabase()?.from("milestones").update({ status: "released" }).eq("id", milestone.id) ?? Promise.resolve());
    setConfirmTarget(null);
    setSnack(`KPI приняты: транш ${money(milestone.tranche_amount)} разблокирован исполнителю`);
  };

  const isSmall = useMediaQuery(theme.breakpoints.down("sm"));

  return (
    <Stack spacing={2.5}>
      {/* Diagnostics banner */}
      <Card
        variant="outlined"
        sx={{
          background: `linear-gradient(120deg, ${tonal(tokens.primary, 0.12)}, ${tonal(tokens.secondary, 0.1)})`,
          border: `1px solid ${alpha(tokens.primary, 0.2)}`,
        }}
      >
        <CardContent sx={{ p: { xs: 2.5, sm: 3 } }}>
          <Stack direction={{ xs: "column", sm: "row" }} spacing={2} sx={{ alignItems: { sm: "center" } }}>
            <Box sx={{ flex: 1, minWidth: 0 }}>
              <Typography variant="h6" sx={{ fontWeight: 700, mb: 0.5 }}>
                Начните с AI-диагностики
              </Typography>
              <Typography variant="body2" color="text.secondary">
                5 вопросов — и у вас готовый черновик ТЗ, целевые KPI и бюджет пилота. Дальше задача уходит исполнителям.
              </Typography>
            </Box>
            <Button variant="contained" size="large" startIcon={<SmartToyRoundedIcon />} onClick={emitOpenDiagnostics} sx={{ px: 3, py: 1.2, flexShrink: 0 }}>
              Пройти диагностику
            </Button>
          </Stack>
        </CardContent>
      </Card>

      {(leads.usingFallback || pilots.usingFallback || milestones.usingFallback) && (
        <Alert severity="info" variant="outlined" sx={{ borderRadius: 3 }}>
          Демо-режим: таблицы Supabase ещё не заведены, показаны синтетические данные. Действия работают локально.
        </Alert>
      )}

      {/* Tabs */}
      <Box sx={{ borderBottom: 1, borderColor: "divider" }}>
        <Tabs value={tab} onChange={(_e, v: number) => setTab(v)} variant={isSmall ? "scrollable" : "standard"} scrollButtons="auto">
          <Tab label={`Заявки (${leads.data.length})`} />
          <Tab label="Пилоты и эскроу" />
          <Tab label="Песочница" />
        </Tabs>
      </Box>

      {/* Leads tab */}
      {tab === 0 && (
        <Stack spacing={2}>
          <ToggleButtonGroup
            exclusive
            size="small"
            value={filter}
            onChange={(_e, value: LeadFilter | null) => value && setFilter(value)}
            sx={{ alignSelf: "flex-start" }}
          >
            {LEAD_FILTERS.map((f) => (
              <ToggleButton key={f.key} value={f.key} sx={{ textTransform: "none", borderRadius: "10px !important", border: "1px solid", borderColor: "divider", px: 2 }}>
                {f.label}
              </ToggleButton>
            ))}
          </ToggleButtonGroup>

          {filteredLeads.length === 0 ? (
            <Card variant="outlined">
              <CardContent sx={{ py: 4, textAlign: "center" }}>
                <Typography color="text.secondary">Здесь пока пусто. Создайте заявку через AI-диагностику.</Typography>
              </CardContent>
            </Card>
          ) : (
            <Box sx={{ display: "grid", gap: 2, gridTemplateColumns: { xs: "1fr", md: "1fr 1fr", xl: "repeat(3, 1fr)" } }}>
              {filteredLeads.map((lead) => (
                <LeadCard
                  key={lead.id}
                  lead={lead}
                  action={
                    lead.status === "draft" ? (
                      <Button size="small" variant="contained" startIcon={<PublishedWithChangesRoundedIcon />} onClick={() => publishLead(lead)}>
                        Опубликовать
                      </Button>
                    ) : undefined
                  }
                />
              ))}
            </Box>
          )}
        </Stack>
      )}

      {/* Pilots + escrow tab */}
      {tab === 1 && (
        <Stack spacing={2.5}>
          {!currentPilot ? (
            <Card variant="outlined">
              <CardContent sx={{ py: 4, textAlign: "center" }}>
                <Typography color="text.secondary">Активных пилотов нет. Опубликуйте задачу и выберите исполнителя из подборки.</Typography>
              </CardContent>
            </Card>
          ) : (
            <>
              <SectionHeader title="Эскроу-сделка" subtitle="Бюджет заморожен на счёте эскроу и выпускается траншами после приёмки KPI" />
              <Box sx={{ display: "grid", gap: 2, gridTemplateColumns: { xs: "1fr", sm: "repeat(3, 1fr)" } }}>
                <EscrowStat icon={<LockRoundedIcon />} label="Удержано в эскроу" value={compactMoney(escrowHeld)} tone={tokens.warning} />
                <EscrowStat icon={<CheckCircleRoundedIcon />} label="Выплачено исполнителю" value={compactMoney(escrowReleased)} tone={tokens.success} />
                <EscrowStat icon={<AssignmentTurnedInRoundedIcon />} label="Траншей закрыто" value={`${releasedCount} из ${pilotMilestones.length}`} tone={tokens.primary} />
              </Box>

              <StepperTimeline
                milestones={pilotMilestones}
                activeStep={Math.min(releasedCount, pilotMilestones.length)}
                onConfirm={(m) => setConfirmTarget(m)}
              />
            </>
          )}
        </Stack>
      )}

      {/* Sandbox tab */}
      {tab === 2 && (
        <Stack spacing={2.5}>
          <SectionHeader title="Датасеты песочницы" subtitle="Обезличенные и синтетические данные для честного прогона до рабочего контура" />
          <Box sx={{ display: "grid", gap: 2, gridTemplateColumns: { xs: "1fr", md: "repeat(3, 1fr)" } }}>
            {datasets.data.map((ds) => (
              <Card key={ds.id} variant="outlined">
                <CardContent sx={{ p: 2.5 }}>
                  <Stack direction="row" spacing={1} sx={{ mb: 1, flexWrap: "wrap", gap: 0.75 }}>
                    <Chip size="small" label={ds.industry} sx={{ bgcolor: tonal(tokens.info, 0.12), color: tokens.info, fontWeight: 600 }} />
                    {ds.is_anonymized && <Chip size="small" label="обезличен" variant="outlined" sx={{ borderRadius: "10px" }} />}
                  </Stack>
                  <Typography variant="subtitle2" sx={{ fontWeight: 700, mb: 0.5 }}>
                    {ds.title}
                  </Typography>
                  <Typography variant="caption" color="text.secondary">
                    Поля: {Array.isArray(ds.schema.fields) ? ds.schema.fields.join(", ") : "—"}
                  </Typography>
                </CardContent>
              </Card>
            ))}
          </Box>

          <SectionHeader title="Результаты прогонов" subtitle="Сравнение плана и факта по каждому KPI — основание для приёмки" />
          {runs.data.slice(0, 1).map((run) => (
            <Card key={run.id} variant="outlined">
              <CardContent sx={{ p: { xs: 2, sm: 2.5 } }}>
                <Stack direction="row" spacing={1} sx={{alignItems: "center",  mb: 2, flexWrap: "wrap", gap: 1 }}>
                  <Chip size="small" icon={<ScienceRoundedIcon />} label="Прогон" sx={{ fontWeight: 600 }} />
                  <Chip size="small" label={`точность ${percent(Number(run.accuracy), 1)}`} sx={{ bgcolor: tonal(tokens.success, 0.12), color: tokens.success, fontWeight: 600 }} />
                  {run.latency_ms !== null && <Chip size="small" label={`${run.latency_ms} мс`} variant="outlined" sx={{ borderRadius: "10px" }} />}
                </Stack>
                <Stack divider={<Divider flexItem sx={{ my: 1 }} />} spacing={0.5}>
                  {run.metrics.map((metric) => (
                    <MetricPlanFact key={metric.code} metric={metric} />
                  ))}
                </Stack>
              </CardContent>
            </Card>
          ))}
        </Stack>
      )}

      {/* KPI confirm dialog */}
      <Dialog open={confirmTarget !== null} onClose={() => setConfirmTarget(null)} maxWidth="xs" fullWidth>
        <DialogTitle sx={{ fontWeight: 700 }}>Приёмка KPI этапа</DialogTitle>
        <DialogContent>
          {confirmTarget && (
            <Stack spacing={1.5} sx={{ pt: 0.5 }}>
              <Typography variant="body2" color="text.secondary">
                Этап «{confirmTarget.name}». Подтвердите, что фактические результаты соответствуют целевым KPI — после этого транш выйдет из эскроу.
              </Typography>
              <Stack spacing={1}>
                {confirmTarget.target_kpis.map((kpi) => (
                  <Stack key={kpi.code} direction="row" spacing={1} sx={{ alignItems: "center" }}>
                    <CheckCircleRoundedIcon fontSize="small" sx={{ color: tokens.success }} />
                    <Typography variant="body2">
                      {kpi.name}: <b>{formatKpiValue(kpi.target, kpi.unit)}</b>
                    </Typography>
                  </Stack>
                ))}
              </Stack>
              <Alert severity="warning" variant="outlined" sx={{ borderRadius: 3 }}>
                Транш {money(confirmTarget.tranche_amount)} ({percent(Number(confirmTarget.tranche_ratio ?? 0))}) будет разблокирован исполнителю.
              </Alert>
            </Stack>
          )}
        </DialogContent>
        <DialogActions sx={{ px: 3, pb: 2 }}>
          <Button onClick={() => setConfirmTarget(null)}>Отмена</Button>
          <Button variant="contained" onClick={() => confirmTarget && confirmKpi(confirmTarget)}>
            Подтвердить и выплатить
          </Button>
        </DialogActions>
      </Dialog>

      <Snackbar open={snack !== null} autoHideDuration={4000} onClose={() => setSnack(null)} message={snack ?? ""} anchorOrigin={{ vertical: "bottom", horizontal: "center" }} />
    </Stack>
  );
}

function EscrowStat({ icon, label, value, tone }: { icon: React.ReactNode; label: string; value: string; tone: string }) {
  return (
    <Card variant="outlined">
      <CardContent sx={{ p: 2.5, "&:last-child": { pb: 2.5 } }}>
        <Stack direction="row" spacing={1.5} sx={{ alignItems: "center" }}>
          <Box sx={{ width: 40, height: 40, borderRadius: "13px", display: "grid", placeItems: "center", bgcolor: tonal(tone, 0.14), color: tone, flexShrink: 0 }}>
            {icon}
          </Box>
          <Box>
            <Typography variant="caption" color="text.secondary" sx={{ display: "block" }}>
              {label}
            </Typography>
            <Typography variant="h6" sx={{ fontWeight: 700, lineHeight: 1.2 }}>
              {value}
            </Typography>
          </Box>
        </Stack>
      </CardContent>
    </Card>
  );
}

interface StepperTimelineProps {
  milestones: Milestone[];
  activeStep: number;
  onConfirm: (milestone: Milestone) => void;
}

function StepperTimeline({ milestones, activeStep, onConfirm }: StepperTimelineProps) {
  const tokens = useTokens();
  return (
    <Card variant="outlined">
      <CardContent sx={{ p: { xs: 2, sm: 3 } }}>
        <Typography variant="subtitle1" sx={{ fontWeight: 700, mb: 2 }}>
          Дорожная карта пилота
        </Typography>
        <Stack spacing={0}>
          {milestones.map((m, index) => {
            const meta = statusMeta(MILESTONE_STATUS, m.status);
            const done = m.status === "released";
            const actionable = m.status === "kpi_submitted";
            return (
              <Box key={m.id}>
                <Stack direction="row" spacing={2}>
                  {/* Rail */}
                  <Stack sx={{alignItems: "center",  flexShrink: 0 }}>
                    <Box
                      sx={{
                        width: 32,
                        height: 32,
                        borderRadius: "50%",
                        display: "grid",
                        placeItems: "center",
                        fontWeight: 700,
                        fontSize: 14,
                        bgcolor: done ? tokens.success : actionable ? tokens.primary : tokens.surfaceContainerHigh,
                        color: done || actionable ? "#fff" : "text.secondary",
                      }}
                    >
                      {done ? <CheckCircleRoundedIcon sx={{ fontSize: 18 }} /> : m.seq}
                    </Box>
                    {index < milestones.length - 1 && <Box sx={{ width: 2, flex: 1, minHeight: 28, bgcolor: done ? alpha(tokens.success, 0.5) : tokens.outlineVariant }} />}
                  </Stack>

                  {/* Content */}
                  <Box sx={{ pb: 2.5, minWidth: 0, flex: 1 }}>
                    <Stack direction="row" spacing={1} sx={{alignItems: "center",  flexWrap: "wrap", gap: 0.75 }}>
                      <Typography variant="subtitle2" sx={{ fontWeight: 700 }}>
                        {m.name}
                      </Typography>
                      <ToneChip tone={meta.tone} label={meta.label} />
                    </Stack>
                    <Typography variant="body2" color="text.secondary" sx={{ mt: 0.5 }}>
                      {m.description}
                    </Typography>
                    <Stack direction="row" spacing={0.75} sx={{ flexWrap: "wrap", gap: 0.75, mt: 1 }}>
                      {m.target_kpis.map((kpi) => (
                        <Chip key={kpi.code} size="small" label={`${kpi.name}: ${formatKpiValue(kpi.target, kpi.unit)}`} sx={{ bgcolor: tonal(tokens.secondary, 0.12), color: tokens.secondary, fontWeight: 600 }} />
                      ))}
                      <Chip size="small" variant="outlined" label={`транш ${money(m.tranche_amount)}`} sx={{ borderRadius: "10px" }} />
                    </Stack>
                    {actionable && (
                      <Button size="small" variant="contained" sx={{ mt: 1.5 }} onClick={() => onConfirm(m)}>
                        Принять KPI и выплатить транш
                      </Button>
                    )}
                  </Box>
                </Stack>
              </Box>
            );
          })}
        </Stack>
      </CardContent>
    </Card>
  );
}

function MetricPlanFact({ metric }: { metric: { code: string; name: string; plan: number; fact: number; unit: string; passed: boolean } }) {
  const tokens = useTokens();
  const maxValue = Math.max(metric.plan, metric.fact, 1);
  const lowerIsBetter = metric.unit === "мс" || metric.unit === "мин";
  return (
    <Stack spacing={0.5} sx={{ py: 0.5 }}>
      <Stack direction="row" spacing={1} sx={{ alignItems: "center" }}>
        {metric.passed ? (
          <CheckCircleRoundedIcon sx={{ fontSize: 18, color: tokens.success }} />
        ) : (
          <ErrorRoundedIcon sx={{ fontSize: 18, color: tokens.error }} />
        )}
        <Typography variant="body2" sx={{ fontWeight: 600, flex: 1 }}>
          {metric.name}
        </Typography>
        <Typography variant="caption" color="text.secondary">
          план {formatKpiValue(metric.plan, metric.unit)} · факт {formatKpiValue(metric.fact, metric.unit)}
        </Typography>
      </Stack>
      <Stack direction="row" spacing={1} sx={{ alignItems: "center" }}>
        <LinearProgress
          variant="determinate"
          value={(metric.plan / maxValue) * 100}
          sx={{ flex: 1, height: 6, borderRadius: 3, bgcolor: alpha(tokens.textSecondary, 0.12), "& .MuiLinearProgress-bar": { bgcolor: tokens.textSecondary } }}
        />
        <LinearProgress
          variant="determinate"
          value={(metric.fact / maxValue) * 100}
          color={metric.passed ? "success" : "error"}
          sx={{ flex: 1, height: 6, borderRadius: 3 }}
        />
      </Stack>
      <Typography variant="caption" color="text.secondary">
        серым — план, цветным — факт{lowerIsBetter ? " (меньше — лучше)" : ""} · {metric.passed ? "цель достигнута" : "отклонение от цели"}
      </Typography>
    </Stack>
  );
}