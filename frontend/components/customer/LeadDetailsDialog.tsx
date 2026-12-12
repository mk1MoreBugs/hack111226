"use client";

import * as React from "react";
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
import PublishedWithChangesRoundedIcon from "@mui/icons-material/PublishedWithChangesRounded";
import PersonSearchRoundedIcon from "@mui/icons-material/PersonSearchRounded";
import { alpha } from "@mui/material/styles";
import { LeadStatusChip, ToneChip } from "@/components/market";
import { ImplementationRoadmap } from "./ImplementationRoadmap";
import { readTechnologies } from "@/lib/diagnostics";
import { formatKpiValue, money } from "@/lib/format";
import { tonal, useTokens } from "@/lib/theme";
import type { Lead, Milestone } from "@/lib/types";

/** Статусы, по которым ещё имеет смысл открывать подбор исполнителя. */
const MATCHABLE_STATUSES: Lead["status"][] = ["published", "matching", "awarded"];

function asText(value: unknown): string {
  return typeof value === "string" ? value : "";
}

/** Заявка ЛПР: черновик из AI-диагностики или уже опубликованная задача. */
export function LeadDetailsDialog({
  lead,
  assignedTo,
  milestones = [],
  onClose,
  onSend,
  onMatch,
}: {
  lead: Lead | null;
  assignedTo: string | null;
  /** Этапы дорожной карты назначенного исполнителя: схема живёт в модалке, а не под карточкой. */
  milestones?: Milestone[];
  onClose: () => void;
  onSend: (lead: Lead) => void;
  onMatch: (lead: Lead) => void;
}) {
  const tokens = useTokens();
  const technologies = React.useMemo(() => readTechnologies(lead?.diagnostic_profile), [lead]);
  const profile = lead?.diagnostic_profile ?? {};
  const role = asText(profile.role);
  const goal = asText(profile.goal);
  const draftTz = asText(profile.draft_tz);
  const baselineCurrent = asText(lead?.baseline?.current) || asText(lead?.baseline?.process);

  return (
    <Dialog open={lead !== null} onClose={onClose} maxWidth="sm" fullWidth>
      <DialogTitle sx={{ fontWeight: 700, pr: 6 }}>{lead?.title ?? "Заявка"}</DialogTitle>
      <DialogContent>
        {lead && (
          <Stack spacing={2} sx={{ pt: 0.5 }}>
            <Stack direction="row" spacing={0.75} sx={{ flexWrap: "wrap", gap: 0.75 }}>
              <LeadStatusChip status={lead.status} />
              <Chip size="small" variant="outlined" label={lead.industry} sx={{ borderRadius: "10px" }} />
              <Chip
                size="small"
                label={`Бюджет внедрения ${money(lead.budget)}`}
                sx={{ bgcolor: tonal(tokens.primary, 0.12), color: tokens.primary, fontWeight: 600 }}
              />
              {assignedTo && <ToneChip tone="success" label={`Исполнитель: ${assignedTo}`} />}
            </Stack>

            {(role || goal) && (
              <Stack spacing={0.5}>
                <Typography variant="overline" color="text.secondary" sx={{ lineHeight: 1.4 }}>
                  Роль и цель
                </Typography>
                <Typography variant="body2">
                  {role && <b>{role}. </b>}
                  {goal}
                </Typography>
              </Stack>
            )}

            <Stack spacing={0.5}>
              <Typography variant="overline" color="text.secondary" sx={{ lineHeight: 1.4 }}>
                Боль / процесс
              </Typography>
              <Typography variant="body2">{lead.pain}</Typography>
            </Stack>

            {baselineCurrent && (
              <Stack spacing={0.5}>
                <Typography variant="overline" color="text.secondary" sx={{ lineHeight: 1.4 }}>
                  Как устроено сейчас
                </Typography>
                <Typography variant="body2">{baselineCurrent}</Typography>
              </Stack>
            )}

            <Stack spacing={0.5}>
              <Typography variant="overline" color="text.secondary" sx={{ lineHeight: 1.4 }}>
                Целевые KPI
              </Typography>
              <Stack direction="row" spacing={0.75} sx={{ flexWrap: "wrap", gap: 0.75 }}>
                {lead.target_kpis.length === 0 ? (
                  <Typography variant="body2" color="text.secondary">
                    KPI не зафиксированы
                  </Typography>
                ) : (
                  lead.target_kpis.map((kpi) => (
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

            {milestones.length > 0 && (
              <Box sx={{ p: 1.5, borderRadius: 3, bgcolor: tokens.surfaceContainer }}>
                <ImplementationRoadmap milestones={milestones} />
              </Box>
            )}

            {technologies.length > 0 && (
              <Stack spacing={0.75}>
                <Typography variant="overline" color="text.secondary" sx={{ lineHeight: 1.4 }}>
                  Рекомендуемые ИИ-технологии
                </Typography>
                {technologies.map((tech) => (
                  <Box
                    key={tech.code}
                    sx={{
                      p: 1.5,
                      borderRadius: 3,
                      bgcolor: tonal(tokens.secondary, 0.1),
                      border: `1px solid ${alpha(tokens.secondary, 0.22)}`,
                    }}
                  >
                    <Typography variant="subtitle2" sx={{ fontWeight: 700 }}>
                      {tech.name}
                    </Typography>
                    {tech.why && (
                      <Typography variant="body2" color="text.secondary" sx={{ mt: 0.25 }}>
                        {tech.why}
                      </Typography>
                    )}
                  </Box>
                ))}
              </Stack>
            )}

            {draftTz && (
              <Stack spacing={0.5}>
                <Typography variant="overline" color="text.secondary" sx={{ lineHeight: 1.4 }}>
                  Черновик ТЗ
                </Typography>
                <Box sx={{ p: 1.5, borderRadius: 3, bgcolor: tokens.surfaceContainer }}>
                  <Typography variant="body2" sx={{ whiteSpace: "pre-wrap" }}>
                    {draftTz}
                  </Typography>
                </Box>
              </Stack>
            )}
          </Stack>
        )}
      </DialogContent>
      <DialogActions sx={{ px: 3, pb: 2 }}>
        <Button onClick={onClose}>Закрыть</Button>
        {lead?.status === "draft" && (
          <Button
            variant="contained"
            startIcon={<PublishedWithChangesRoundedIcon />}
            onClick={() => {
              onSend(lead);
              onClose();
            }}
          >
            Отправить заявку
          </Button>
        )}
        {lead && lead.status !== "draft" && MATCHABLE_STATUSES.includes(lead.status) && (
          <Button variant="contained" startIcon={<PersonSearchRoundedIcon />} onClick={() => onMatch(lead)}>
            Подобрать исполнителей
          </Button>
        )}
      </DialogActions>
    </Dialog>
  );
}
