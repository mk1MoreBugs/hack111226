"use client";

import * as React from "react";
import { Box, Button, Card, CardContent, Stack, ToggleButton, ToggleButtonGroup, Typography } from "@mui/material";
import { alpha } from "@mui/material/styles";
import GavelRoundedIcon from "@mui/icons-material/GavelRounded";
import PaidRoundedIcon from "@mui/icons-material/PaidRounded";
import PersonRoundedIcon from "@mui/icons-material/PersonRounded";
import UndoRoundedIcon from "@mui/icons-material/UndoRounded";
import { SectionHeader, ToneChip } from "@/components/market";
import { apiPost, tryCall } from "@/lib/api";
import { ClientTime } from "@/components/ClientTime";
import { money, statusMeta, DISPUTE_STATUS, type ChipTone } from "@/lib/format";
import { tonal, useTokens } from "@/lib/theme";
import type { RemoteState } from "@/lib/useRemote";
import type { Dispute, Pilot } from "@/lib/types";
import type { ActorNameResolver } from "@/components/operator/operatorData";
import { ResolveDisputeDialog, type DisputeDecision } from "@/components/operator/ResolveDisputeDialog";

type DisputeFilter = "all" | "open" | "closed";

/** Спор в работе: и «открыт», и «на рассмотрении» требуют решения оператора. */
const OPEN_STATUSES: string[] = ["opened", "reviewing"];

export function isOpenDispute(dispute: Dispute): boolean {
  return OPEN_STATUSES.includes(dispute.status);
}

const DECISION_LABELS: Record<string, string> = {
  release: "Выплата исполнителю",
  refund: "Возврат заказчику",
  partial: "Частичное урегулирование",
};

const DECISION_TONES: Record<string, ChipTone> = {
  release: "success",
  refund: "info",
  partial: "warning",
};

/** `resolution` — свободный JSONB: читаем поле терпимо, без приведения к `any`. */
function resolutionField(resolution: Record<string, unknown>, key: string): string | null {
  const value = resolution[key];
  return typeof value === "string" && value.trim().length > 0 ? value : null;
}

interface ResolveTarget {
  dispute: Dispute;
  decision: DisputeDecision;
}

interface DisputesPanelProps {
  disputes: RemoteState<Dispute>;
  /** Внедрения по `pilot_id`: карточка спора показывает исполнителя, заявку и бюджет. */
  pilotById: Map<string, Pilot>;
  actorName: ActorNameResolver;
  notify: (message: string) => void;
}

export function DisputesPanel({ disputes, pilotById, actorName, notify }: DisputesPanelProps) {
  const tokens = useTokens();
  const [filter, setFilter] = React.useState<DisputeFilter>("all");
  const [target, setTarget] = React.useState<ResolveTarget | null>(null);

  const openCount = disputes.data.filter(isOpenDispute).length;
  const closedCount = disputes.data.length - openCount;

  const visible = React.useMemo(() => {
    if (filter === "open") return disputes.data.filter(isOpenDispute);
    if (filter === "closed") return disputes.data.filter((dispute) => !isOpenDispute(dispute));
    return disputes.data;
  }, [disputes.data, filter]);

  const resolve = (dispute: Dispute, decision: DisputeDecision, comment: string) => {
    const status = decision === "release" ? "resolved_release" : "resolved_refund";
    disputes.patchLocal(dispute.id, {
      status,
      resolution: { decision, comment: comment || null, resolved_at: new Date().toISOString() },
    });
    void tryCall(() =>
      apiPost<Dispute>(
        `/api/v1/operator/disputes/${dispute.id}/resolve`,
        // Пустой комментарий не отправляем: бэкенд хранит null, а не пустую строку.
        { decision, comment: comment || undefined },
        "operator",
      ),
    );
    setTarget(null);
    notify(
      decision === "release"
        ? "Спор закрыт: транш выплачен исполнителю"
        : "Спор закрыт возвратом: средства вернулись заказчику",
    );
  };

  return (
    <Box>
      <SectionHeader
        title="Споры"
        subtitle="Решение оператора разблокирует бюджет внедрения или вернёт его заказчику"
        action={
          <ToggleButtonGroup
            size="small"
            exclusive
            value={filter}
            onChange={(_event, value: DisputeFilter | null) => value && setFilter(value)}
          >
            <ToggleButton value="all" sx={{ textTransform: "none", px: 1.5 }}>
              Все · {disputes.data.length}
            </ToggleButton>
            <ToggleButton value="open" sx={{ textTransform: "none", px: 1.5 }}>
              Открытые · {openCount}
            </ToggleButton>
            <ToggleButton value="closed" sx={{ textTransform: "none", px: 1.5 }}>
              Закрытые · {closedCount}
            </ToggleButton>
          </ToggleButtonGroup>
        }
      />

      {visible.length === 0 ? (
        <Card variant="outlined">
          <CardContent sx={{ py: 4, textAlign: "center" }}>
            <GavelRoundedIcon sx={{ color: tokens.success, fontSize: 32, mb: 1 }} />
            <Typography color="text.secondary">
              {disputes.data.length === 0
                ? "Споров нет — все сделки закрыты штатно."
                : filter === "open"
                  ? "Открытых споров нет: все обращения уже разобраны."
                  : "Закрытых споров пока нет — решения появятся здесь после разбора."}
            </Typography>
          </CardContent>
        </Card>
      ) : (
        <Stack spacing={2}>
          {visible.map((dispute) => {
            const meta = statusMeta(DISPUTE_STATUS, dispute.status);
            const pilot = pilotById.get(dispute.pilot_id) ?? null;
            const open = isOpenDispute(dispute);
            const decision = resolutionField(dispute.resolution, "decision");
            const comment = resolutionField(dispute.resolution, "comment");
            const resolvedAt = resolutionField(dispute.resolution, "resolved_at");
            return (
              <Card key={dispute.id} variant="outlined" sx={{ borderColor: open ? alpha(tokens.error, 0.4) : tokens.outlineVariant }}>
                <CardContent sx={{ p: 2.5 }}>
                  <Stack direction={{ xs: "column", md: "row" }} spacing={1.5} sx={{ alignItems: { md: "flex-start" } }}>
                    <Box sx={{ flex: 1, minWidth: 0 }}>
                      <Stack direction="row" spacing={1} sx={{ alignItems: "center", mb: 1, flexWrap: "wrap", gap: 0.75 }}>
                        <ToneChip tone={meta.tone} label={meta.label} />
                        <Typography variant="caption" color="text.secondary">
                          исполнитель {pilot?.performer_name ?? "не найден"}
                          {pilot?.lead_title ? ` · ${pilot.lead_title}` : ""}
                        </Typography>
                      </Stack>

                      <Typography variant="subtitle1" sx={{ fontWeight: 700, lineHeight: 1.3, mb: 0.5 }}>
                        {pilot?.lead_title ?? `Внедрение ${dispute.pilot_id}`}
                      </Typography>
                      <Typography variant="body2" color="text.secondary" sx={{ mb: 1.25 }}>
                        {dispute.reason}
                      </Typography>

                      <Stack direction="row" spacing={2} sx={{ flexWrap: "wrap", rowGap: 0.5 }}>
                        <Stack direction="row" spacing={0.5} sx={{ alignItems: "center" }}>
                          <PersonRoundedIcon sx={{ fontSize: 16, color: tokens.textSecondary }} />
                          <Typography variant="caption" color="text.secondary">
                            инициатор: {actorName(dispute.opened_by_user_id)}
                          </Typography>
                        </Stack>
                        <Typography variant="caption" color="text.secondary">
                          открыт <ClientTime value={dispute.created_at} mode="relative" />
                        </Typography>
                        <Typography variant="caption" color="text.secondary">
                          бюджет внедрения: <b>{money(pilot?.budget)}</b>
                        </Typography>
                      </Stack>

                      {!open && (
                        <Box
                          sx={{
                            mt: 1.5,
                            p: 1.5,
                            borderRadius: 3,
                            bgcolor: tonal(tokens.success, 0.07),
                            border: `1px solid ${alpha(tokens.success, 0.22)}`,
                          }}
                        >
                          <Stack direction="row" spacing={1} sx={{ alignItems: "center", flexWrap: "wrap", gap: 0.75 }}>
                            <ToneChip
                              tone={DECISION_TONES[decision ?? ""] ?? "neutral"}
                              label={DECISION_LABELS[decision ?? ""] ?? "Решение зафиксировано"}
                            />
                            {resolvedAt && (
                              <Typography variant="caption" color="text.secondary">
                                <ClientTime value={resolvedAt} />
                              </Typography>
                            )}
                          </Stack>
                          {comment && (
                            <Typography variant="body2" sx={{ mt: 0.75 }}>
                              «{comment}»
                            </Typography>
                          )}
                        </Box>
                      )}
                    </Box>

                    {open && (
                      <Stack direction="row" spacing={1} sx={{ flexShrink: 0 }}>
                        <Button
                          size="small"
                          variant="contained"
                          startIcon={<PaidRoundedIcon />}
                          onClick={() => setTarget({ dispute, decision: "release" })}
                        >
                          Выплатить
                        </Button>
                        <Button
                          size="small"
                          variant="outlined"
                          color="error"
                          startIcon={<UndoRoundedIcon />}
                          onClick={() => setTarget({ dispute, decision: "refund" })}
                        >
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

      <ResolveDisputeDialog
        key={target ? `${target.dispute.id}:${target.decision}` : "idle"}
        target={target?.dispute ?? null}
        initialDecision={target?.decision ?? "release"}
        pilot={target ? pilotById.get(target.dispute.pilot_id) ?? null : null}
        onClose={() => setTarget(null)}
        onResolve={resolve}
      />
    </Box>
  );
}
