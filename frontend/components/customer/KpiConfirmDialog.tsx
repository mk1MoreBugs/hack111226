"use client";

import {
  Alert,
  Button,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  Stack,
  Typography,
} from "@mui/material";
import CheckCircleRoundedIcon from "@mui/icons-material/CheckCircleRounded";
import { formatKpiValue, money, percent } from "@/lib/format";
import { useTokens } from "@/lib/theme";
import type { Milestone } from "@/lib/types";

/** Приёмка KPI этапа: подтверждение выплачивает транш исполнителю. */
export function KpiConfirmDialog({
  milestone,
  onClose,
  onConfirm,
}: {
  milestone: Milestone | null;
  onClose: () => void;
  onConfirm: (milestone: Milestone) => void;
}) {
  const tokens = useTokens();

  return (
    <Dialog open={milestone !== null} onClose={onClose} maxWidth="xs" fullWidth>
      <DialogTitle sx={{ fontWeight: 700 }}>Приёмка KPI этапа</DialogTitle>
      <DialogContent>
        {milestone && (
          <Stack spacing={1.5} sx={{ pt: 0.5 }}>
            <Typography variant="body2" color="text.secondary">
              Этап «{milestone.name}». Подтвердите, что фактические результаты соответствуют целевым KPI — после
              этого транш будет выплачен исполнителю.
            </Typography>
            <Stack spacing={1}>
              {milestone.target_kpis.map((kpi) => (
                <Stack key={kpi.code} direction="row" spacing={1} sx={{ alignItems: "center" }}>
                  <CheckCircleRoundedIcon fontSize="small" sx={{ color: tokens.success }} />
                  <Typography variant="body2">
                    {kpi.name}: <b>{formatKpiValue(kpi.target, kpi.unit)}</b>
                  </Typography>
                </Stack>
              ))}
            </Stack>
            <Alert severity="warning" variant="outlined" sx={{ borderRadius: 3 }}>
              Транш {money(milestone.tranche_amount)} ({percent(Number(milestone.tranche_ratio ?? 0))}) будет выплачен
              исполнителю после подтверждения.
            </Alert>
          </Stack>
        )}
      </DialogContent>
      <DialogActions sx={{ px: 3, pb: 2 }}>
        <Button onClick={onClose}>Отмена</Button>
        <Button variant="contained" onClick={() => milestone && onConfirm(milestone)}>
          Подтвердить и выплатить
        </Button>
      </DialogActions>
    </Dialog>
  );
}
