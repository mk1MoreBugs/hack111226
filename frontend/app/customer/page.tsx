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
import LockRoundedIcon from "@mui/icons-material/LockRounded";
import PublishedWithChangesRoundedIcon from "@mui/icons-material/PublishedWithChangesRounded";
import AssignmentTurnedInRoundedIcon from "@mui/icons-material/AssignmentTurnedInRounded";
import PersonSearchRoundedIcon from "@mui/icons-material/PersonSearchRounded";
import { alpha, useTheme } from "@mui/material/styles";
import { LeadCard, LeadStatusChip, SectionHeader, ToneChip } from "@/components/market";
import { MatchingDialog } from "@/components/MatchingDialog";
import { apiGet, apiPost, tryCall } from "@/lib/api";
import { useRemote } from "@/lib/useRemote";
import { emitOpenDiagnostics, EV_LEAD_SAVED, onEvent, type EvLeadSavedDetail } from "@/lib/events";
import { demoLeads, demoMilestones, demoPilots } from "@/lib/demoData";
import { publishLeadInDb } from "@/lib/leads";
import { readTechnologies } from "@/lib/diagnostics";
import { compactMoney, formatKpiValue, money, percent, statusMeta, MILESTONE_STATUS } from "@/lib/format";
import { contrastOn, tonal, useTokens } from "@/lib/theme";
import type { Lead, Milestone, MilestoneStatus, Pilot } from "@/lib/types";

type LeadFilter = "all" | "draft" | "open" | "pilot";

/** Заявки, по которым есть смысл считать подборку: черновик сначала публикуют, закрытые — уже в пилоте. */
const MATCHABLE_STATUSES: Lead["status"][] = ["published", "matching", "awarded"];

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

  const leads = useRemote<Lead>(() => apiGet<Lead[]>("/api/v1/customer/leads", "decision_maker"), demoLeads);
  const pilots = useRemote<Pilot>(() => apiGet<Pilot[]>("/api/v1/customer/pilots", "decision_maker"), demoPilots);

  // Живой `PilotRead` несёт этапы вложенно; в фикстурах они лежат отдельным списком.
  const milestones = React.useMemo(() => {
    const live = pilots.data.flatMap((pilot) => pilot.milestones ?? []);
    return live.length > 0 ? live : demoMilestones;
  }, [pilots.data]);

  const [matchingLead, setMatchingLead] = React.useState<Lead | null>(null);

  // Назначение исполнителя = пилот по заявке: карта lead_id → пилот даёт чип «Исполнитель» на карточке.
  const assignments = React.useMemo(() => {
    const map = new Map<string, Pilot>();
    pilots.data.forEach((pilot) => {
      if (pilot.lead_id) map.set(String(pilot.lead_id), pilot);
    });
    return map;
  }, [pilots.data]);

  // Оптимистичные приёмки KPI: бэкенд подтверждает транш, но UI не должен ждать ответа.
  const [statusOverrides, setStatusOverrides] = React.useState<Record<string, MilestoneStatus>>({});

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

  const filteredLeads = React.useMemo(() => {
    switch (filter) {
      case "draft":
        return leads.data.filter((lead) => lead.status === "draft");
      case "open":
        return leads.data.filter((lead) => ["published", "matching", "awarded"].includes(lead.status));
      case "pilot":
        return leads.data.filter((lead) => ["in_pilot", "closed"].includes(lead.status));
      default:
        return leads.data;
    }
  }, [leads.data, filter]);

  const publishLead = async (lead: Lead) => {
    const outcome = await publishLeadInDb(lead);
    leads.upsertLocal(outcome.lead);
    setSnack(
      outcome.persisted
        ? `Заявка «${lead.title}» опубликована — исполнители увидят её в ленте`
        : `Заявка «${lead.title}» опубликована локально: база недоступна, исполнители её не увидят`,
    );
  };

  const [detailsId, setDetailsId] = React.useState<string | null>(null);
  const detailsLead = React.useMemo(
    () => leads.data.find((lead) => String(lead.id) === String(detailsId)) ?? null,
    [leads.data, detailsId],
  );

  const currentPilot = pilots.data[0];
  const pilotMilestones = React.useMemo(
    () =>
      milestones
        .filter((m) => String(m.pilot_id) === String(currentPilot?.id ?? ""))
        .map((m) => (statusOverrides[m.id] ? { ...m, status: statusOverrides[m.id] } : m)),
    [milestones, currentPilot, statusOverrides],
  );

  const releasedCount = pilotMilestones.filter((m) => m.status === "released").length;
  const escrowHeld = pilotMilestones.filter((m) => m.status !== "released").reduce((sum, m) => sum + Number(m.tranche_amount ?? 0), 0);
  const escrowReleased = pilotMilestones.filter((m) => m.status === "released").reduce((sum, m) => sum + Number(m.tranche_amount ?? 0), 0);

  const [confirmTarget, setConfirmTarget] = React.useState<Milestone | null>(null);

  const confirmKpi = (milestone: Milestone) => {
    setStatusOverrides((prev) => ({ ...prev, [milestone.id]: "released" }));
    void tryCall(() =>
      apiPost<unknown>(`/api/v1/customer/pilots/${milestone.pilot_id}/milestones/${milestone.id}/confirm-kpi`, {}, "decision_maker"),
    );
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
                9 вопросов — и у вас готовый черновик ТЗ: рекомендованные ИИ-технологии, целевые KPI и бюджет пилота.
                Дальше задачу можно сохранить черновиком или сразу отправить исполнителям.
              </Typography>
            </Box>
            <Button variant="contained" size="large" startIcon={<SmartToyRoundedIcon />} onClick={emitOpenDiagnostics} sx={{ px: 3, py: 1.2, flexShrink: 0 }}>
              Пройти диагностику
            </Button>
          </Stack>
        </CardContent>
      </Card>

      {leads.usingFallback && pilots.usingFallback && (
        <Alert severity="info" variant="outlined" sx={{ borderRadius: 3 }}>
          Живых данных в базе пока нет или шлюз недоступен — показаны синтетические данные, действия применяются локально
        </Alert>
      )}

      {/* Tabs */}
      <Box sx={{ borderBottom: 1, borderColor: "divider" }}>
        <Tabs value={tab} onChange={(_e, v: number) => setTab(v)} variant={isSmall ? "scrollable" : "standard"} scrollButtons="auto">
          <Tab label={`Заявки (${leads.data.length})`} />
          <Tab label="Пилоты и эскроу" />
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
              {filteredLeads.map((lead) => {
                const assignedPilot = assignments.get(String(lead.id)) ?? null;
                return (
                  <LeadCard
                    key={lead.id}
                    lead={lead}
                    assignedTo={assignedPilot?.performer_name ?? null}
                    onSelect={() => setDetailsId(lead.id)}
                    action={
                      lead.status === "draft" ? (
                        <Box onClick={(event) => event.stopPropagation()}>
                          <Button size="small" variant="contained" startIcon={<PublishedWithChangesRoundedIcon />} onClick={() => void publishLead(lead)}>
                            Опубликовать
                          </Button>
                        </Box>
                      ) : MATCHABLE_STATUSES.includes(lead.status) ? (
                        <Box onClick={(event) => event.stopPropagation()}>
                          <Button
                            size="small"
                            variant={assignedPilot ? "text" : "outlined"}
                            startIcon={<PersonSearchRoundedIcon />}
                            onClick={() => setMatchingLead(lead)}
                          >
                            {assignedPilot ? "Подборка" : "Подобрать"}
                          </Button>
                        </Box>
                      ) : undefined
                    }
                  />
                );
              })}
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

      <LeadDetailsDialog
        lead={detailsLead}
        assignedTo={detailsLead ? (assignments.get(String(detailsLead.id))?.performer_name ?? null) : null}
        onClose={() => setDetailsId(null)}
        onSend={(lead) => void publishLead(lead)}
        onMatch={(lead) => {
          setDetailsId(null);
          setMatchingLead(lead);
        }}
      />

      {matchingLead && (
        <MatchingDialog
          lead={matchingLead}
          assigned={assignments.get(String(matchingLead.id)) ?? null}
          onAssigned={(pilot) => {
            pilots.upsertLocal(pilot);
            leads.patchLocal(String(pilot.lead_id), { status: "awarded" });
            setSnack(
              `Исполнитель ${pilot.performer_name ?? ""} назначен: проект создан, бюджет заморожен в эскроу`,
            );
          }}
          onClose={() => setMatchingLead(null)}
        />
      )}

      <Snackbar open={snack !== null} autoHideDuration={4000} onClose={() => setSnack(null)} message={snack ?? ""} anchorOrigin={{ vertical: "bottom", horizontal: "center" }} />
    </Stack>
  );
}

function asText(value: unknown): string {
  return typeof value === "string" ? value : "";
}

/** Заявка ЛПР: черновик из AI-диагностики или уже опубликованная задача. */
function LeadDetailsDialog({
  lead,
  assignedTo,
  onClose,
  onSend,
  onMatch,
}: {
  lead: Lead | null;
  assignedTo: string | null;
  onClose: () => void;
  onSend: (lead: Lead) => void;
  onMatch: (lead: Lead) => void;
}) {
  const tokens = useTokens();
  const technologies = React.useMemo(() => readTechnologies(lead?.diagnostic_profile), [lead]);
  const profile = lead?.diagnostic_profile ?? {};
  const role = asText(profile.role);
  const goal = asText(profile.goal);
  const draftTz = asText(profile.draft_tz);
  const baselineCurrent = asText(lead?.baseline?.current) || asText(lead?.baseline?.process);

  return (
    <Dialog open={lead !== null} onClose={onClose} maxWidth="sm" fullWidth>
      <DialogTitle sx={{ fontWeight: 700, pr: 6 }}>{lead?.title ?? "Заявка"}</DialogTitle>
      <DialogContent>
        {lead && (
          <Stack spacing={2} sx={{ pt: 0.5 }}>
            <Stack direction="row" spacing={0.75} sx={{ flexWrap: "wrap", gap: 0.75 }}>
              <LeadStatusChip status={lead.status} />
              <Chip size="small" variant="outlined" label={lead.industry} sx={{ borderRadius: "10px" }} />
              <Chip size="small" label={`Бюджет ${money(lead.budget)}`} sx={{ bgcolor: tonal(tokens.primary, 0.12), color: tokens.primary, fontWeight: 600 }} />
              {assignedTo && <ToneChip tone="success" label={`Исполнитель: ${assignedTo}`} />}
            </Stack>

            {(role || goal) && (
              <Stack spacing={0.5}>
                <Typography variant="overline" color="text.secondary" sx={{ lineHeight: 1.4 }}>
                  Роль и цель
                </Typography>
                <Typography variant="body2">
                  {role && <b>{role}. </b>}
                  {goal}
                </Typography>
              </Stack>
            )}

            <Stack spacing={0.5}>
              <Typography variant="overline" color="text.secondary" sx={{ lineHeight: 1.4 }}>
                Боль / процесс
              </Typography>
              <Typography variant="body2">{lead.pain}</Typography>
            </Stack>

            {baselineCurrent && (
              <Stack spacing={0.5}>
                <Typography variant="overline" color="text.secondary" sx={{ lineHeight: 1.4 }}>
                  Как устроено сейчас
                </Typography>
                <Typography variant="body2">{baselineCurrent}</Typography>
              </Stack>
            )}

            <Stack spacing={0.5}>
              <Typography variant="overline" color="text.secondary" sx={{ lineHeight: 1.4 }}>
                Целевые KPI
              </Typography>
              <Stack direction="row" spacing={0.75} sx={{ flexWrap: "wrap", gap: 0.75 }}>
                {lead.target_kpis.length === 0 ? (
                  <Typography variant="body2" color="text.secondary">KPI не зафиксированы</Typography>
                ) : (
                  lead.target_kpis.map((kpi) => (
                    <Chip key={kpi.code} size="small" label={`${kpi.name}: ${formatKpiValue(kpi.target, kpi.unit)}`} sx={{ bgcolor: tonal(tokens.secondary, 0.12), color: tokens.secondary, fontWeight: 600 }} />
                  ))
                )}
              </Stack>
            </Stack>

            {technologies.length > 0 && (
              <Stack spacing={0.75}>
                <Typography variant="overline" color="text.secondary" sx={{ lineHeight: 1.4 }}>
                  Рекомендуемые ИИ-технологии
                </Typography>
                {technologies.map((tech) => (
                  <Box key={tech.code} sx={{ p: 1.5, borderRadius: 3, bgcolor: tonal(tokens.secondary, 0.1), border: `1px solid ${alpha(tokens.secondary, 0.22)}` }}>
                    <Typography variant="subtitle2" sx={{ fontWeight: 700 }}>{tech.name}</Typography>
                    {tech.why && (
                      <Typography variant="body2" color="text.secondary" sx={{ mt: 0.25 }}>
                        {tech.why}
                      </Typography>
                    )}
                  </Box>
                ))}
              </Stack>
            )}

            {draftTz && (
              <Stack spacing={0.5}>
                <Typography variant="overline" color="text.secondary" sx={{ lineHeight: 1.4 }}>
                  Черновик ТЗ
                </Typography>
                <Box sx={{ p: 1.5, borderRadius: 3, bgcolor: tokens.surfaceContainer }}>
                  <Typography variant="body2" sx={{ whiteSpace: "pre-wrap" }}>{draftTz}</Typography>
                </Box>
              </Stack>
            )}
          </Stack>
        )}
      </DialogContent>
      <DialogActions sx={{ px: 3, pb: 2 }}>
        <Button onClick={onClose}>Закрыть</Button>
        {lead?.status === "draft" && (
          <Button
            variant="contained"
            startIcon={<PublishedWithChangesRoundedIcon />}
            onClick={() => {
              onSend(lead);
              onClose();
            }}
          >
            Отправить заявку
          </Button>
        )}
        {lead && lead.status !== "draft" && MATCHABLE_STATUSES.includes(lead.status) && (
          <Button variant="contained" startIcon={<PersonSearchRoundedIcon />} onClick={() => onMatch(lead)}>
            Подобрать исполнителей
          </Button>
        )}
      </DialogActions>
    </Dialog>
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
            const railBg = done ? tokens.success : actionable ? tokens.primary : tokens.surfaceContainerHigh;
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
                        bgcolor: railBg,
                        color: done || actionable ? contrastOn(railBg) : "text.secondary",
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
