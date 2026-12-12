"use client";

import {
  Box,
  Button,
  Chip,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  Stack,
  Typography,
} from "@mui/material";
import { formatKpiValue, money, statusMeta, PILOT_STATUS } from "@/lib/format";
import { tonal, useTokens } from "@/lib/theme";
import { ToneChip } from "@/components/market";
import { ImplementationRoadmap } from "./ImplementationRoadmap";
import type { Lead, Milestone, Pilot } from "@/lib/types";

/** Подробное описание внедрения: заявка, боль, целевые KPI, бюджет и дорожная карта. */
export function ImplementationDetailsDialog({
  pilot,
  lead,
  milestones,
  onConfirmKpi,
  onClose,
}: {
  pilot: Pilot | null;
  lead: Lead | null;
  milestones: Milestone[];
  onConfirmKpi: (milestone: Milestone) => void;
  onClose: () => void;
}) {
  const tokens = useTokens();
  const meta = pilot ? statusMeta(PILOT_STATUS, pilot.status) : null;
  const title = pilot?.lead_title ?? lead?.title ?? "Внедрение";
  const pain = lead?.pain ?? "";
  const targetKpis = lead?.target_kpis ?? [];

  return (
    <Dialog open={pilot !== null} onClose={onClose} maxWidth="md" fullWidth>
      <DialogTitle sx={{ fontWeight: 700, pr: 6 }}>{title}</DialogTitle>
      <DialogContent>
        {pilot && (
          <Stack spacing={2.25} sx={{ pt: 0.5 }}>
            <Stack direction="row" spacing={0.75} sx={{ flexWrap: "wrap", gap: 0.75 }}>
              {meta && <ToneChip tone={meta.tone} label={meta.label} />}
              {pilot.industry && (
                <Chip size="small" variant="outlined" label={pilot.industry} sx={{ borderRadius: "10px" }} />
              )}
              <Chip
                size="small"
                label={`Бюджет внедрения ${money(pilot.budget)}`}
                sx={{ bgcolor: tonal(tokens.primary, 0.12), color: tokens.primary, fontWeight: 600 }}
              />
            </Stack>

            <Box
              sx={{
                display: "grid",
                gap: 1.5,
                gridTemplateColumns: { xs: "1fr", sm: "1fr 1fr" },
              }}
            >
              <InfoTile label="Исполнитель" value={pilot.performer_name ?? "не назначен"} />
              <InfoTile
                label="Этапов в дорожной карте"
                value={milestones.length > 0 ? `${milestones.length}` : "—"}
              />
            </Box>

            {pain && (
              <Stack spacing={0.5}>
                <Typography variant="overline" color="text.secondary" sx={{ lineHeight: 1.4 }}>
                  Боль / процесс
                </Typography>
                <Typography variant="body2">{pain}</Typography>
              </Stack>
            )}

            <Stack spacing={0.75}>
              <Typography variant="overline" color="text.secondary" sx={{ lineHeight: 1.4 }}>
                Целевые KPI
              </Typography>
              <Stack direction="row" spacing={0.75} sx={{ flexWrap: "wrap", gap: 0.75 }}>
                {targetKpis.length === 0 ? (
                  <Typography variant="body2" color="text.secondary">
                    KPI не зафиксированы
                  </Typography>
                ) : (
                  targetKpis.map((kpi) => (
                    <Chip
                      key={kpi.code}
                      size="small"
                      label={`${kpi.name}: ${formatKpiValue(kpi.target, kpi.unit)}`}
                      sx={{ bgcolor: tonal(tokens.secondary, 0.12), color: tokens.secondary, fontWeight: 600 }}
                    />
                  ))
                )}
              </Stack>
            </Stack>

            <Box sx={{ pt: 0.5 }}>
              <ImplementationRoadmap milestones={milestones} onConfirm={onConfirmKpi} />
            </Box>
          </Stack>
        )}
      </DialogContent>
      <DialogActions sx={{ px: 3, pb: 2 }}>
        <Button onClick={onClose}>Закрыть</Button>
      </DialogActions>
    </Dialog>
  );
}

function InfoTile({ label, value }: { label: string; value: string }) {
  const tokens = useTokens();
  return (
    <Box sx={{ p: 1.5, borderRadius: 3, bgcolor: tokens.surfaceContainer }}>
      <Typography variant="caption" color="text.secondary" sx={{ display: "block" }}>
        {label}
      </Typography>
      <Typography variant="body2" sx={{ fontWeight: 700 }}>
        {value}
      </Typography>
    </Box>
  );
}
