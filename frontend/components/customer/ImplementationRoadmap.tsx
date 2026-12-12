"use client";

import { Box, Button, Stack, Typography } from "@mui/material";
import { alpha } from "@mui/material/styles";
import { formatKpiValue, money, percent, plural, statusMeta, MILESTONE_STATUS } from "@/lib/format";
import { roadmapPlan } from "@/lib/implementations";
import { contrastOn, tonal, useTokens } from "@/lib/theme";
import { scalePx } from "@/lib/layout";
import { ToneChip } from "@/components/market";
import type { Milestone } from "@/lib/types";

/** Крупная точка-станция на линии: контрастная цифра всегда остаётся в кружке. */
const DOT_SIZE = scalePx(30);
const LINE_WIDTH = scalePx(4);

/**
 * Дорожная карта внедрения — вертикальная схема «как линия метро»:
 * точки-станции соединены линией, по строке на этап: срок → деньги → KPI.
 */
export function ImplementationRoadmap({
  milestones,
  onConfirm,
}: {
  milestones: Milestone[];
  /** Приёмка KPI этапа: без обработчика кнопка не показывается. */
  onConfirm?: (milestone: Milestone) => void;
}) {
  const tokens = useTokens();
  const plan = roadmapPlan(milestones);
  const totalWeeks = Math.max(1, Math.round(plan.reduce((sum, item) => sum + item.durationDays, 0) / 7));

  return (
    <Stack spacing={1}>
      <Typography variant="caption" color="text.secondary">
        {plan.length > 0
          ? `Дорожная карта · ${plan.length} ${plural(plan.length, "этап", "этапа", "этапов")} · ≈${totalWeeks} ${plural(totalWeeks, "неделя", "недели", "недель")}`
          : "Дорожная карта: этапы не заданы"}
      </Typography>

      <Stack spacing={0}>
        {plan.map((item, index) => {
          const { milestone } = item;
          const meta = statusMeta(MILESTONE_STATUS, milestone.status);
          const done = milestone.status === "released" || milestone.status === "kpi_confirmed";
          const live = milestone.status === "active" || milestone.status === "kpi_submitted";
          const disputed = milestone.status === "disputed";
          const last = index === plan.length - 1;

          const dotBg = disputed ? tokens.warning : done ? tokens.success : live ? tokens.primary : tonal(tokens.primary, 0.16);
          const dotColor = done || live || disputed ? contrastOn(dotBg) : tokens.primary;
          const lineBg = done ? alpha(tokens.success, 0.65) : alpha(tokens.primary, 0.3);

          const kpis =
            milestone.target_kpis.length > 0
              ? milestone.target_kpis.map((kpi) => `${kpi.name} ${formatKpiValue(kpi.target, kpi.unit)}`).join(" · ")
              : "KPI не заданы";

          return (
            <Stack key={milestone.id} direction="row" spacing={1.5}>
              {/* Линия метро: точка-станция + перегон до следующего этапа */}
              <Stack sx={{ alignItems: "center", flexShrink: 0 }}>
                <Box
                  sx={{
                    width: DOT_SIZE,
                    height: DOT_SIZE,
                    borderRadius: "50%",
                    display: "grid",
                    placeItems: "center",
                    fontSize: scalePx(14),
                    fontWeight: 800,
                    lineHeight: 1,
                    bgcolor: dotBg,
                    color: dotColor,
                    border: done || live || disputed ? "none" : `2px solid ${alpha(tokens.primary, 0.45)}`,
                    boxShadow: done || live ? `0 0 0 4px ${alpha(dotBg, 0.16)}` : "none",
                  }}
                >
                  {milestone.seq}
                </Box>
                {!last && (
                  <Box
                    sx={{
                      width: LINE_WIDTH,
                      flex: 1,
                      minHeight: scalePx(26),
                      borderRadius: LINE_WIDTH / 2,
                      bgcolor: lineBg,
                    }}
                  />
                )}
              </Stack>

              <Box sx={{ minWidth: 0, flex: 1, pb: last ? 0 : 2 }}>
                <Stack direction="row" spacing={0.75} sx={{ alignItems: "center", flexWrap: "wrap", gap: 0.5, minHeight: `${DOT_SIZE}px` }}>
                  <Typography variant="subtitle2" sx={{ fontWeight: 700 }}>
                    {milestone.name}
                  </Typography>
                  <ToneChip tone={meta.tone} label={meta.label} />
                </Stack>
                <Typography variant="caption" color="text.secondary" sx={{ display: "block" }}>
                  нед. {item.startWeek}–{item.endWeek} · {money(milestone.tranche_amount)} ({percent(item.share)} бюджета) ·{" "}
                  {kpis}
                </Typography>
                {milestone.status === "kpi_submitted" && onConfirm && (
                  <Button size="small" variant="contained" sx={{ mt: 1 }} onClick={() => onConfirm(milestone)}>
                    Принять KPI
                  </Button>
                )}
              </Box>
            </Stack>
          );
        })}
      </Stack>
    </Stack>
  );
}
