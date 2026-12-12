"use client";

import * as React from "react";
import {
  Alert,
  Button,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  Divider,
  Stack,
  TextField,
  Typography,
} from "@mui/material";
import PaidRoundedIcon from "@mui/icons-material/PaidRounded";
import UndoRoundedIcon from "@mui/icons-material/UndoRounded";
import { money } from "@/lib/format";
import type { Dispute, Pilot } from "@/lib/types";

export type DisputeDecision = "release" | "refund";

interface ResolveDisputeDialogProps {
  target: Dispute | null;
  /** Решение, предвыбранное кнопкой, которой оператор открыл диалог. */
  initialDecision: DisputeDecision;
  pilot: Pilot | null;
  onClose: () => void;
  onResolve: (dispute: Dispute, decision: DisputeDecision, comment: string) => void;
}

export function ResolveDisputeDialog({ target, initialDecision, pilot, onClose, onResolve }: ResolveDisputeDialogProps) {
  // Ключ монтирования задаёт родитель: новый спор — новый компонент с чистым решением.
  const [decision, setDecision] = React.useState<DisputeDecision>(initialDecision);
  const [comment, setComment] = React.useState("");

  return (
    <Dialog open={target !== null} onClose={onClose} maxWidth="xs" fullWidth>
      <DialogTitle sx={{ fontWeight: 700 }}>Решение по спору</DialogTitle>
      <DialogContent>
        {target && (
          <Stack spacing={1.5} sx={{ pt: 0.5 }}>
            <Typography variant="body2" color="text.secondary">
              {target.reason}
            </Typography>
            {pilot && (
              <Typography variant="caption" color="text.secondary">
                {pilot.performer_name ?? "Исполнитель"} · бюджет внедрения {money(pilot.budget)}
              </Typography>
            )}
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
            <TextField
              label="Комментарий к решению"
              placeholder="Например: KPI подтверждены частично, расхождение по единицам закрыто"
              value={comment}
              onChange={(event) => setComment(event.target.value)}
              multiline
              minRows={2}
              fullWidth
              // Комментарий уходит в resolution спора — поле не декоративное.
              helperText="Сохраняется в решении по спору"
            />
            <Alert severity={decision === "refund" ? "warning" : "info"} variant="outlined" sx={{ borderRadius: 3 }}>
              {decision === "release"
                ? "Бюджет внедрения уйдёт исполнителю, спор закроется как «Выплачено»."
                : "Бюджет вернётся заказчику, спор закроется как «Возврат»."}
            </Alert>
            <Typography variant="caption" color="text.secondary">
              Решение необратимо: транш проводится по эскроу-счёту внедрения.
            </Typography>
          </Stack>
        )}
      </DialogContent>
      <DialogActions sx={{ px: 3, pb: 2 }}>
        <Button onClick={onClose}>Отмена</Button>
        <Button variant="contained" disabled={target === null} onClick={() => target && onResolve(target, decision, comment.trim())}>
          Подтвердить решение
        </Button>
      </DialogActions>
    </Dialog>
  );
}
