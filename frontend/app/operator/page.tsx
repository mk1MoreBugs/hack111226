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
  Snackbar,
  Stack,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  ToggleButton,
  ToggleButtonGroup,
  Typography,
} from "@mui/material";
import { alpha, useTheme } from "@mui/material/styles";
import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip as RechartsTooltip, XAxis, YAxis } from "recharts";
import GavelRoundedIcon from "@mui/icons-material/GavelRounded";
import PaidRoundedIcon from "@mui/icons-material/PaidRounded";
import UndoRoundedIcon from "@mui/icons-material/UndoRounded";
import CheckCircleOutlineRoundedIcon from "@mui/icons-material/CheckCircleOutlineRounded";
import InsightsRoundedIcon from "@mui/icons-material/InsightsRounded";
import { SectionHeader, ToneChip } from "@/components/market";
import { apiGet, apiPost, tryCall } from "@/lib/api";
import { useRemote } from "@/lib/useRemote";
import { demoDisputes, demoFunnelEvents, demoLeads, demoPilots } from "@/lib/demoData";
import { dateTime, money, statusMeta, DISPUTE_STATUS, FUNNEL_STAGE_LABELS } from "@/lib/format";
import { tonal, useTokens } from "@/lib/theme";
import type { Dispute, FunnelEvent, Lead, Pilot } from "@/lib/types";

type DisputeDecision = "release" | "refund";

export default function OperatorPage() {
  const tokens = useTokens();
  const theme = useTheme();
  const [snack, setSnack] = React.useState<string | null>(null);
  const [eventFilter, setEventFilter] = React.useState<string>("all");
  const [disputeTarget, setDisputeTarget] = React.useState<Dispute | null>(null);
  const [decision, setDecision] = React.useState<DisputeDecision>("release");

  const events = useRemote<FunnelEvent>(
    async () => (await apiGet<{ items: FunnelEvent[] }>("/api/v1/operator/funnel-events?limit=50", "operator")).items,
    demoFunnelEvents,
  );
  // Шлюз отдаёт оператору только активные пилоты.
  const pilots = useRemote<Pilot>(() => apiGet<Pilot[]>("/api/v1/operator/pilots", "operator"), demoPilots);
  const leads = useRemote<Lead>(() => apiGet<Lead[]>("/api/v1/operator/leads", "operator"), demoLeads);
  const disputes = useRemote<Dispute>(() => apiGet<Dispute[]>("/api/v1/operator/disputes", "operator"), demoDisputes);

  const openDisputes = disputes.data.filter((d) => d.status === "opened" || d.status === "reviewing");
  const activePilots = pilots.data.filter((p) => !["completed", "cancelled"].includes(p.status));

  const funnelData = React.useMemo(() => {
    return Object.entries(FUNNEL_STAGE_LABELS).map(([type, label]) => ({
      label,
      count: events.data.filter((e) => e.type === type).length,
    }));
  }, [events.data]);

  const filteredEvents = React.useMemo(
    () => (eventFilter === "all" ? events.data : events.data.filter((e) => e.type === eventFilter)),
    [events.data, eventFilter],
  );

  const resolveDispute = (dispute: Dispute) => {
    const nextStatus = decision === "refund" ? "resolved_refund" : "resolved_release";
    disputes.patchLocal(dispute.id, { status: nextStatus, resolution: { decision, resolved_at: new Date().toISOString() } });
    void tryCall(() => apiPost<Dispute>(`/api/v1/operator/disputes/${dispute.id}/resolve`, { decision }, "operator"));
    setDisputeTarget(null);
    setSnack(decision === "refund" ? "Спор закрыт возвратом: средства возвращены заказчику" : "Спор закрыт: транш выплачен исполнителю");
  };

  const axisColor = theme.palette.mode === "dark" ? "#9ca3af" : "#4b5563";

  return (
    <Stack spacing={2.5}>
      {events.usingFallback && disputes.usingFallback && (
        <Alert severity="info" variant="outlined" sx={{ borderRadius: 3 }}>
          Живых данных в базе пока нет или шлюз недоступен — показаны синтетические данные. Решения по спорам применяются локально.
        </Alert>
      )}

      {/* Stat cards */}
      <Box sx={{ display: "grid", gap: 2, gridTemplateColumns: { xs: "1fr 1fr", md: "repeat(4, 1fr)" } }}>
        <StatCard icon={<InsightsRoundedIcon />} label="Событий в воронке" value={String(events.data.length)} tone={tokens.primary} />
        <StatCard icon={<CheckCircleOutlineRoundedIcon />} label="Заявок опубликовано" value={String(leads.data.filter((l) => l.status !== "draft").length)} tone={tokens.info} />
        <StatCard icon={<PaidRoundedIcon />} label="Активных пилотов" value={String(activePilots.length)} tone={tokens.success} />
        <StatCard icon={<GavelRoundedIcon />} label="Открытых споров" value={String(openDisputes.length)} tone={openDisputes.length > 0 ? tokens.error : tokens.success} />
      </Box>

      {/* Funnel */}
      <Card variant="outlined">
        <CardContent sx={{ p: { xs: 2, sm: 3 } }}>
          <SectionHeader title="Воронка платформы" subtitle="Сколько раз каждая стадия срабатывала за период демо-данных" />
          <Box sx={{ height: 300 }}>
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={funnelData} layout="vertical" margin={{ top: 4, right: 24, bottom: 4, left: 8 }}>
                <CartesianGrid horizontal={false} stroke={alpha(axisColor, 0.15)} />
                <XAxis type="number" tick={{ fontSize: 13, fill: axisColor }} allowDecimals={false} />
                <YAxis type="category" dataKey="label" width={170} tick={{ fontSize: 13, fill: axisColor }} />
                <RechartsTooltip
                  cursor={{ fill: alpha(tokens.primary, 0.06) }}
                  contentStyle={{ background: tokens.surface, border: `1px solid ${tokens.outlineVariant}`, borderRadius: 12, color: tokens.textPrimary }}
                />
                <Bar dataKey="count" name="События" radius={[0, 8, 8, 0]} barSize={18}>
                  {funnelData.map((_, index) => (
                    <Cell key={index} fill={alpha(tokens.primary, 0.45 + 0.55 * ((index + 1) / funnelData.length))} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </Box>
        </CardContent>
      </Card>

      {/* Disputes */}
      <Box>
        <SectionHeader title="Споры" subtitle="Решение оператора разблокирует или вернёт средства эскроу" />
        {disputes.data.length === 0 ? (
          <Card variant="outlined">
            <CardContent sx={{ py: 4, textAlign: "center" }}>
              <Typography color="text.secondary">Споров нет — все сделки закрыты штатно.</Typography>
            </CardContent>
          </Card>
        ) : (
          <Stack spacing={2}>
            {disputes.data.map((dispute) => {
              const meta = statusMeta(DISPUTE_STATUS, dispute.status);
              const pilot = pilots.data.find((p) => p.id === dispute.pilot_id);
              const isOpen = dispute.status === "opened" || dispute.status === "reviewing";
              return (
                <Card key={dispute.id} variant="outlined" sx={{ borderColor: isOpen ? alpha(tokens.error, 0.4) : tokens.outlineVariant }}>
                  <CardContent sx={{ p: 2.5 }}>
                    <Stack direction={{ xs: "column", sm: "row" }} spacing={1.5} sx={{ alignItems: { sm: "flex-start" } }}>
                      <Box sx={{ flex: 1, minWidth: 0 }}>
                        <Stack direction="row" spacing={1} sx={{alignItems: "center",  mb: 1, flexWrap: "wrap", gap: 0.75 }}>
                          <ToneChip tone={meta.tone} label={meta.label} />
                          <Typography variant="caption" color="text.secondary">
                            пилот {pilot ? money(pilot.budget) : dispute.pilot_id} · {dateTime(dispute.created_at)}
                          </Typography>
                        </Stack>
                        <Typography variant="body2">{dispute.reason}</Typography>
                      </Box>
                      {isOpen && (
                        <Stack direction="row" spacing={1} sx={{ flexShrink: 0 }}>
                          <Button size="small" variant="contained" onClick={() => { setDecision("release"); setDisputeTarget(dispute); }}>
                            Выплатить
                          </Button>
                          <Button size="small" variant="outlined" color="error" startIcon={<UndoRoundedIcon />} onClick={() => { setDecision("refund"); setDisputeTarget(dispute); }}>
                            Возврат
                          </Button>
                        </Stack>
                      )}
                    </Stack>
                  </CardContent>
                </Card>
              );
            })}
          </Stack>
        )}
      </Box>

      {/* Events */}
      <Card variant="outlined">
        <CardContent sx={{ p: { xs: 2, sm: 3 } }}>
          <SectionHeader
            title="Журнал событий"
            subtitle="Полная аудитория платформы: каждое действие фиксируется в funnel_events"
            action={
              <ToggleButtonGroup size="small" exclusive value={eventFilter} onChange={(_e, v: string | null) => v && setEventFilter(v)}>
                <ToggleButton value="all" sx={{ textTransform: "none", px: 1.5 }}>Все</ToggleButton>
                {Object.entries(FUNNEL_STAGE_LABELS).map(([type, label]) => (
                  <ToggleButton key={type} value={type} sx={{ textTransform: "none", px: 1.5 }}>
                    {label}
                  </ToggleButton>
                ))}
              </ToggleButtonGroup>
            }
          />
          <TableContainer sx={{ overflowX: "auto" }}>
            <Table size="small" sx={{ minWidth: 640 }}>
              <TableHead>
                <TableRow>
                  <TableCell>Время</TableCell>
                  <TableCell>Событие</TableCell>
                  <TableCell>Объект</TableCell>
                  <TableCell>Актор</TableCell>
                  <TableCell align="right">Опубликовано</TableCell>
                </TableRow>
              </TableHead>
              <TableBody>
                {filteredEvents.map((event) => (
                  <TableRow key={event.id} hover>
                    <TableCell sx={{ whiteSpace: "nowrap" }}>{dateTime(event.occurred_at)}</TableCell>
                    <TableCell>
                      <Chip size="small" label={FUNNEL_STAGE_LABELS[event.type] ?? event.type} sx={{ bgcolor: tonal(tokens.primary, 0.1), color: tokens.primary, fontWeight: 600 }} />
                    </TableCell>
                    <TableCell>
                      <Typography variant="body2" color="text.secondary">
                        {event.aggregate_type}/{event.aggregate_id}
                      </Typography>
                    </TableCell>
                    <TableCell>{event.actor_user_id ?? "—"}</TableCell>
                    <TableCell align="right">
                      <Chip size="small" label={event.published ? "да" : "нет"} variant="outlined" sx={{ borderRadius: "8px" }} />
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </TableContainer>
          {filteredEvents.length === 0 && (
            <Typography variant="body2" color="text.secondary" sx={{ py: 3, textAlign: "center" }}>
              Событий этого типа нет.
            </Typography>
          )}
        </CardContent>
      </Card>

      {/* Resolve dialog */}
      <Dialog open={disputeTarget !== null} onClose={() => setDisputeTarget(null)} maxWidth="xs" fullWidth>
        <DialogTitle sx={{ fontWeight: 700 }}>Решение по спору</DialogTitle>
        <DialogContent>
          {disputeTarget && (
            <Stack spacing={1.5} sx={{ pt: 0.5 }}>
              <Typography variant="body2" color="text.secondary">{disputeTarget.reason}</Typography>
              <Divider />
              <Stack direction="row" spacing={1}>
                <Button
                  fullWidth
                  variant={decision === "release" ? "contained" : "outlined"}
                  startIcon={<PaidRoundedIcon />}
                  onClick={() => setDecision("release")}
                >
                  Выплатить
                </Button>
                <Button
                  fullWidth
                  variant={decision === "refund" ? "contained" : "outlined"}
                  color="error"
                  startIcon={<UndoRoundedIcon />}
                  onClick={() => setDecision("refund")}
                >
                  Возврат
                </Button>
              </Stack>
              <Alert severity="info" variant="outlined" sx={{ borderRadius: 3 }}>
                {decision === "release"
                  ? "Средства эскроу уйдут исполнителю, спор будет закрыт как «Выплачено»."
                  : "Средства вернутся заказчику, спор будет закрыт как «Возврат»."}
              </Alert>
            </Stack>
          )}
        </DialogContent>
        <DialogActions sx={{ px: 3, pb: 2 }}>
          <Button onClick={() => setDisputeTarget(null)}>Отмена</Button>
          <Button variant="contained" onClick={() => disputeTarget && resolveDispute(disputeTarget)}>
            Подтвердить решение
          </Button>
        </DialogActions>
      </Dialog>

      <Snackbar open={snack !== null} autoHideDuration={4000} onClose={() => setSnack(null)} message={snack ?? ""} anchorOrigin={{ vertical: "bottom", horizontal: "center" }} />
    </Stack>
  );
}

function StatCard({ icon, label, value, tone }: { icon: React.ReactNode; label: string; value: string; tone: string }) {
  return (
    <Card variant="outlined">
      <CardContent sx={{ p: 2.5, "&:last-child": { pb: 2.5 } }}>
        <Stack direction="row" spacing={1.5} sx={{ alignItems: "center" }}>
          <Box sx={{ width: 40, height: 40, borderRadius: "13px", display: "grid", placeItems: "center", bgcolor: tonal(tone, 0.14), color: tone, flexShrink: 0 }}>
            {icon}
          </Box>
          <Box sx={{ minWidth: 0 }}>
            <Typography variant="caption" color="text.secondary" noWrap sx={{ display: "block" }}>
              {label}
            </Typography>
            <Typography variant="h5" sx={{ fontWeight: 700, lineHeight: 1.2 }}>
              {value}
            </Typography>
          </Box>
        </Stack>
      </CardContent>
    </Card>
  );
}