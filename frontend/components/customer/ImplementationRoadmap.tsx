"use client";

import { Box, Button, Stack, Typography } from "@mui/material";
import CheckCircleRoundedIcon from "@mui/icons-material/CheckCircleRounded";
import { formatKpiValue, money, percent, plural, statusMeta, MILESTONE_STATUS } from "@/lib/format";
import { roadmapPlan } from "@/lib/implementations";
import { contrastOn, useTokens } from "@/lib/theme";
import { ToneChip } from "@/components/market";
import type { Milestone } from "@/lib/types";

/**
 * Дорожная карта внедрения — вертикальная схема, по строке на этап:
 * срок → деньги → что считается достижением результата.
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

      {plan.map((item) => {
        const { milestone } = item;
        const meta = statusMeta(MILESTONE_STATUS, milestone.status);
        const done = milestone.status === "released";
        const lineBg = done ? tokens.success : milestone.status === "active" ? tokens.primary : tokens.surfaceContainerHigh;
        const kpis =
          milestone.target_kpis.length > 0
            ? milestone.target_kpis.map((kpi) => `${kpi.name} ${formatKpiValue(kpi.target, kpi.unit)}`).join(" · ")
            : "KPI не заданы";

        return (
          <Stack key={milestone.id} direction="row" spacing={1.25} sx={{ alignItems: "flex-start" }}>
            <Box
              sx={{
                width: 24,
                height: 24,
                flexShrink: 0,
                borderRadius: "50%",
                display: "grid",
                placeItems: "center",
                fontSize: 12,
                fontWeight: 700,
                bgcolor: lineBg,
                color: done ? contrastOn(lineBg) : "text.secondary",
                mt: 0.25,
              }}
            >
              {done ? <CheckCircleRoundedIcon sx={{ fontSize: 15 }} /> : milestone.seq}
            </Box>

            <Box sx={{ minWidth: 0, flex: 1 }}>
              <Stack direction="row" spacing={0.75} sx={{ alignItems: "center", flexWrap: "wrap", gap: 0.5 }}>
                <Typography variant="subtitle2" sx={{ fontWeight: 700 }}>
                  {milestone.name}
                </Typography>
                <ToneChip tone={meta.tone} label={meta.label} />
              </Stack>
              <Typography variant="caption" color="text.secondary" sx={{ display: "block" }}>
                нед. {item.startWeek}–{item.endWeek} · {money(milestone.tranche_amount)} ({percent(item.share)} бюджета) ·{" "}
                {kpis}
              </Typography>
            </Box>

            {milestone.status === "kpi_submitted" && onConfirm && (
              <Button size="small" variant="contained" sx={{ flexShrink: 0 }} onClick={() => onConfirm(milestone)}>
                Принять KPI
              </Button>
            )}
          </Stack>
        );
      })}
    </Stack>
  );
}
