"use client";

import { Box, Button, Card, CardContent, Chip, LinearProgress, Stack, Typography } from "@mui/material";
import BusinessRoundedIcon from "@mui/icons-material/BusinessRounded";
import { money, statusMeta, PILOT_STATUS } from "@/lib/format";
import { milestoneTotals } from "@/lib/implementations";
import { tonal, useTokens } from "@/lib/theme";
import { ToneChip } from "@/components/market";
import type { Milestone, Pilot } from "@/lib/types";

/** Карточка внедрения: заявка, исполнитель, бюджет внедрения и прогресс дорожной карты. */
export function ImplementationCard({
  pilot,
  milestones,
  onOpen,
}: {
  pilot: Pilot;
  milestones: Milestone[];
  onOpen: () => void;
}) {
  const tokens = useTokens();
  const meta = statusMeta(PILOT_STATUS, pilot.status);
  const totals = milestoneTotals(milestones);
  const progress = Math.round(totals.progress * 100);

  return (
    <Card
      variant="outlined"
      onClick={onOpen}
      sx={{
        height: "100%",
        display: "flex",
        flexDirection: "column",
        cursor: "pointer",
        transition: "border-color .15s ease, transform .15s ease",
        "&:hover": { transform: "translateY(-2px)", borderColor: tokens.primary },
      }}
    >
      <CardContent sx={{ flex: 1, p: 2.5, "&:last-child": { pb: 2.5 } }}>
        <Stack direction="row" spacing={1} sx={{ alignItems: "center", mb: 1.25, flexWrap: "wrap", gap: 0.75 }}>
          <ToneChip tone={meta.tone} label={meta.label} />
          {pilot.industry && (
            <Chip size="small" variant="outlined" label={pilot.industry} sx={{ borderRadius: "10px" }} />
          )}
        </Stack>

        <Typography variant="subtitle1" sx={{ fontWeight: 700, lineHeight: 1.3, mb: 0.75 }}>
          {pilot.lead_title ?? "Заявка на внедрение"}
        </Typography>

        <Stack direction="row" spacing={0.75} sx={{ alignItems: "center", mb: 1.75 }}>
          <BusinessRoundedIcon fontSize="small" sx={{ color: tokens.success }} />
          <Typography variant="caption" sx={{ fontWeight: 600, color: tokens.success }}>
            Исполнитель: {pilot.performer_name ?? "не указан"}
          </Typography>
        </Stack>

        <Stack direction="row" sx={{ alignItems: "center", justifyContent: "space-between", mb: 0.5 }}>
          <Typography variant="caption" color="text.secondary">
            Дорожная карта
          </Typography>
          <Typography variant="caption" color="text.secondary">
            {totals.releasedCount} из {totals.count} этапов · {progress}%
          </Typography>
        </Stack>
        <LinearProgress
          variant="determinate"
          value={progress}
          sx={{
            height: 6,
            borderRadius: 3,
            bgcolor: tonal(tokens.primary, 0.12),
            "& .MuiLinearProgress-bar": { borderRadius: 3, bgcolor: tokens.primary },
          }}
        />

        <Box sx={{ flex: 1 }} />

        <Stack direction="row" sx={{ alignItems: "flex-end", justifyContent: "space-between", mt: 2, gap: 1 }}>
          <Box sx={{ minWidth: 0 }}>
            <Typography variant="caption" color="text.secondary" sx={{ display: "block", lineHeight: 1.2 }}>
              Бюджет внедрения
            </Typography>
            <Typography variant="subtitle1" sx={{ fontWeight: 700, color: tokens.primary }}>
              {money(pilot.budget)}
            </Typography>
          </Box>
          <Button
            size="small"
            variant="outlined"
            onClick={(event) => {
              event.stopPropagation();
              onOpen();
            }}
          >
            Подробнее
          </Button>
        </Stack>
      </CardContent>
    </Card>
  );
}
