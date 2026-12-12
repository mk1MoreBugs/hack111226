"use client";

import * as React from "react";
import { Alert, Box, Card, CardContent, LinearProgress, Stack, Table, TableBody, TableCell, TableContainer, TableHead, TableRow, Typography } from "@mui/material";
import { alpha, useTheme } from "@mui/material/styles";
import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip as RechartsTooltip, XAxis, YAxis } from "recharts";
import { SectionHeader, ToneChip } from "@/components/market";
import { apiGet } from "@/lib/api";
import { FUNNEL_STAGE_LABELS, money, percent } from "@/lib/format";
import { useTokens } from "@/lib/theme";
import { scalePx } from "@/lib/layout";
import type { FunnelEvent, FunnelRead, FunnelStage } from "@/lib/types";

/**
 * Этапы, по которым восстанавливаем воронку из журнала, если агрегат шлюза недоступен.
 * Это ключевые точки демо-сценария, а не весь справочник: производные события
 * (подбор, резерв бюджета) в фикстурах могут отсутствовать.
 */
const FALLBACK_STAGE_TYPES = ["diagnostic_completed", "lead_published", "performer_selected", "pilot_created", "kpi_confirmed"];

/** `-0.0` от бэкенда иначе печатается как «-0,0 дн». */
function formatDays(value: number | null): string {
  if (value === null || !Number.isFinite(value)) return "—";
  const rounded = Math.round(value * 10) / 10;
  return `${(Object.is(rounded, -0) ? 0 : rounded).toFixed(1).replace(".", ",")} дн`;
}

function buildFallbackFunnel(events: FunnelEvent[]): FunnelRead {
  const counts = FALLBACK_STAGE_TYPES.map((type) => events.filter((e) => e.type === type).length);
  const escrowVolume = events.reduce((sum, event) => {
    if (event.type !== "pilot_created") return sum;
    const budget = Number(event.payload.budget);
    return Number.isFinite(budget) ? sum + budget : sum;
  }, 0);

  const stages: FunnelStage[] = FALLBACK_STAGE_TYPES.map((type, index) => ({
    stage: FUNNEL_STAGE_LABELS[type] ?? type,
    count: counts[index],
    conversion: index === 0 || counts[index - 1] === 0 ? null : counts[index] / counts[index - 1],
    avg_days: null,
    escrow_volume: type === "pilot_created" ? escrowVolume : 0,
  }));

  return { stages, escrow_volume_total: escrowVolume, avg_time_days: null };
}

interface FunnelPanelProps {
  /** Журнал событий уже загружен страницей — из него собирается fallback-воронка. */
  events: FunnelEvent[];
}

export function FunnelPanel({ events }: FunnelPanelProps) {
  const tokens = useTokens();
  const theme = useTheme();
  const [funnel, setFunnel] = React.useState<FunnelRead | null>(null);
  const [usingFallback, setUsingFallback] = React.useState(false);

  React.useEffect(() => {
    let cancelled = false;

    const run = async () => {
      try {
        const data = await apiGet<FunnelRead>("/api/v1/operator/analytics/funnel", "operator");
        if (cancelled) return;
        // Пустая или нулевая воронка на демо-данных бесполезна — показываем счётчики из журнала.
        const empty = data.stages.length === 0 || data.stages.every((stage) => stage.count === 0);
        if (empty) {
          setFunnel(buildFallbackFunnel(events));
          setUsingFallback(true);
        } else {
          setFunnel(data);
          setUsingFallback(false);
        }
      } catch {
        if (cancelled) return;
        setFunnel(buildFallbackFunnel(events));
        setUsingFallback(true);
      }
    };

    void run();
    return () => {
      cancelled = true;
    };
  }, [events]);

  const axisColor = theme.palette.mode === "dark" ? "#9ca3af" : "#4b5563";
  const stages = funnel?.stages ?? [];
  const maxCount = Math.max(1, ...stages.map((stage) => stage.count));
  // Строка диаграммы тянется за кеглем подписи стадии, иначе тики начинают наезжать друг на друга.
  const chartHeight = Math.max(scalePx(180), stages.length * scalePx(46) + scalePx(24));

  return (
    <Card variant="outlined">
      <CardContent sx={{ p: { xs: 2, sm: 3 } }}>
        <SectionHeader
          title="Воронка платформы"
          subtitle="Сколько сделок дошло до каждой стадии и как меняется конверсия между ними"
          action={
            funnel && (
              <Stack direction="row" spacing={1} sx={{ flexWrap: "wrap", gap: 0.75, justifyContent: "flex-end" }}>
                <ToneChip tone="success" label={`Объём сделок: ${money(funnel.escrow_volume_total)}`} />
                <ToneChip tone="info" label={`Средний срок: ${formatDays(funnel.avg_time_days)}`} />
              </Stack>
            )
          }
        />

        {!funnel ? (
          <LinearProgress />
        ) : (
          <Stack spacing={2}>
            {usingFallback && (
              <Alert severity="info" variant="outlined" sx={{ borderRadius: 3 }}>
                Агрегат воронки недоступен — этапы посчитаны по журналу событий. Оборот сделок оценён по бюджетам созданных
                внедрений, средний срок перехода в этом режиме не считается.
              </Alert>
            )}

            <Box sx={{ height: chartHeight }}>
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={stages} layout="vertical" margin={{ top: 4, right: 28, bottom: 4, left: 8 }}>
                  <CartesianGrid horizontal={false} stroke={alpha(axisColor, 0.15)} />
                  <XAxis type="number" tick={{ fontSize: scalePx(13), fill: axisColor }} allowDecimals={false} />
                  <YAxis type="category" dataKey="stage" width={scalePx(200)} tick={{ fontSize: scalePx(12.5), fill: axisColor }} />
                  <RechartsTooltip
                    cursor={{ fill: alpha(tokens.primary, 0.06) }}
                    contentStyle={{
                      background: tokens.surface,
                      border: `1px solid ${tokens.outlineVariant}`,
                      borderRadius: 12,
                      color: tokens.textPrimary,
                    }}
                  />
                  <Bar dataKey="count" name="События" radius={[0, 8, 8, 0]} barSize={18}>
                    {stages.map((stage, index) => (
                      <Cell
                        key={`${stage.stage}-${index}`}
                        fill={alpha(tokens.primary, 0.35 + 0.55 * (stage.count / maxCount))}
                      />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </Box>

            {/* Дублируем подписи таблицей: воронку читают и с клавиатуры, и без наведения мыши. */}
            <TableContainer sx={{ overflowX: "auto" }}>
              <Table size="small" sx={{ minWidth: 560 }}>
                <TableHead>
                  <TableRow>
                    <TableCell>Стадия</TableCell>
                    <TableCell align="right">Событий</TableCell>
                    <TableCell align="right">Конверсия</TableCell>
                    <TableCell align="right">Средний срок</TableCell>
                    <TableCell align="right">Объём сделок</TableCell>
                  </TableRow>
                </TableHead>
                <TableBody>
                  {stages.map((stage, index) => (
                    <TableRow key={`${stage.stage}-${index}`} hover>
                      <TableCell>
                        <Stack direction="row" spacing={1} sx={{ alignItems: "center" }}>
                          <Box
                            sx={{
                              width: scalePx(8),
                              height: scalePx(8),
                              borderRadius: "50%",
                              flexShrink: 0,
                              bgcolor: alpha(tokens.primary, 0.4 + 0.5 * (stage.count / maxCount)),
                            }}
                          />
                          <Typography variant="body2" sx={{ fontWeight: 600 }}>
                            {stage.stage}
                          </Typography>
                        </Stack>
                      </TableCell>
                      <TableCell align="right">{stage.count}</TableCell>
                      <TableCell align="right">
                        <Typography
                          variant="body2"
                          sx={{ fontWeight: 600, color: stage.conversion !== null && stage.conversion >= 0.5 ? tokens.success : "text.secondary" }}
                        >
                          {stage.conversion === null ? "—" : percent(stage.conversion, 1)}
                        </Typography>
                      </TableCell>
                      <TableCell align="right">{formatDays(stage.avg_days)}</TableCell>
                      <TableCell align="right">{stage.escrow_volume > 0 ? money(stage.escrow_volume) : "—"}</TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </TableContainer>
            <Typography variant="caption" color="text.secondary">
              Конверсия — доля сделок, дошедших до стадии от предыдущей. Прочерк означает, что переход не измеряется
              (первая стадия или независимый поток бюджета внедрения).
            </Typography>
          </Stack>
        )}
      </CardContent>
    </Card>
  );
}
