"use client";

import { Box, Button, Chip, Stack, Typography } from "@mui/material";
import CheckCircleRoundedIcon from "@mui/icons-material/CheckCircleRounded";
import { alpha } from "@mui/material/styles";
import { formatKpiValue, money, statusMeta, MILESTONE_STATUS } from "@/lib/format";
import { contrastOn, tonal, useTokens } from "@/lib/theme";
import { ToneChip } from "@/components/market";
import type { Milestone } from "@/lib/types";

/** Дорожная карта внедрения: этапы с KPI и траншами + приёмка KPI текущего этапа. */
export function ImplementationRoadmap({
  milestones,
  onConfirm,
}: {
  milestones: Milestone[];
  onConfirm: (milestone: Milestone) => void;
}) {
  const tokens = useTokens();

  return (
    <Stack spacing={1.5}>
      <Stack direction="row" sx={{ alignItems: "center", justifyContent: "space-between" }}>
        <Typography variant="subtitle1" sx={{ fontWeight: 700 }}>
          Дорожная карта внедрения
        </Typography>
        <Typography variant="caption" color="text.secondary">
          {milestones.length > 0 ? `${milestones.length} этапов` : "этапы не заданы"}
        </Typography>
      </Stack>

      {milestones.length === 0 && (
        <Typography variant="body2" color="text.secondary">
          Исполнитель ещё не загрузил этапы внедрения.
        </Typography>
      )}

      <Stack spacing={0}>
        {milestones.map((milestone, index) => {
          const meta = statusMeta(MILESTONE_STATUS, milestone.status);
          const done = milestone.status === "released";
          const actionable = milestone.status === "kpi_submitted";
          const railBg = done ? tokens.success : actionable ? tokens.primary : tokens.surfaceContainerHigh;

          return (
            <Box key={milestone.id}>
              <Stack direction="row" spacing={2}>
                <Stack sx={{ alignItems: "center", flexShrink: 0 }}>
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
                    {done ? <CheckCircleRoundedIcon sx={{ fontSize: 18 }} /> : milestone.seq}
                  </Box>
                  {index < milestones.length - 1 && (
                    <Box
                      sx={{
                        width: 2,
                        flex: 1,
                        minHeight: 28,
                        bgcolor: done ? alpha(tokens.success, 0.5) : tokens.outlineVariant,
                      }}
                    />
                  )}
                </Stack>

                <Box sx={{ pb: 2.5, minWidth: 0, flex: 1 }}>
                  <Stack direction="row" spacing={1} sx={{ alignItems: "center", flexWrap: "wrap", gap: 0.75 }}>
                    <Typography variant="subtitle2" sx={{ fontWeight: 700 }}>
                      {milestone.name}
                    </Typography>
                    <ToneChip tone={meta.tone} label={meta.label} />
                  </Stack>
                  <Typography variant="body2" color="text.secondary" sx={{ mt: 0.5 }}>
                    {milestone.description}
                  </Typography>
                  <Stack direction="row" spacing={0.75} sx={{ flexWrap: "wrap", gap: 0.75, mt: 1 }}>
                    {milestone.target_kpis.map((kpi) => (
                      <Chip
                        key={kpi.code}
                        size="small"
                        label={`${kpi.name}: ${formatKpiValue(kpi.target, kpi.unit)}`}
                        sx={{ bgcolor: tonal(tokens.secondary, 0.12), color: tokens.secondary, fontWeight: 600 }}
                      />
                    ))}
                    <Chip
                      size="small"
                      variant="outlined"
                      label={`транш ${money(milestone.tranche_amount)}`}
                      sx={{ borderRadius: "10px" }}
                    />
                  </Stack>
                  {actionable && (
                    <Button size="small" variant="contained" sx={{ mt: 1.5 }} onClick={() => onConfirm(milestone)}>
                      Принять KPI и выплатить транш
                    </Button>
                  )}
                </Box>
              </Stack>
            </Box>
          );
        })}
      </Stack>
    </Stack>
  );
}
