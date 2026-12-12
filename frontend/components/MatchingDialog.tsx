"use client";

import * as React from "react";
import {
  Alert,
  Box,
  Button,
  Card,
  CardContent,
  Chip,
  CircularProgress,
  Collapse,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  IconButton,
  LinearProgress,
  Stack,
  ToggleButton,
  ToggleButtonGroup,
  Tooltip,
  Typography,
  useMediaQuery,
} from "@mui/material";
import AutoAwesomeRoundedIcon from "@mui/icons-material/AutoAwesomeRounded";
import BlockRoundedIcon from "@mui/icons-material/BlockRounded";
import CheckCircleRoundedIcon from "@mui/icons-material/CheckCircleRounded";
import CloseRoundedIcon from "@mui/icons-material/CloseRounded";
import ExpandLessRoundedIcon from "@mui/icons-material/ExpandLessRounded";
import ExpandMoreRoundedIcon from "@mui/icons-material/ExpandMoreRounded";
import PersonAddAltRoundedIcon from "@mui/icons-material/PersonAddAltRounded";
import TipsAndUpdatesRoundedIcon from "@mui/icons-material/TipsAndUpdatesRounded";
import { alpha, useTheme } from "@mui/material/styles";
import { ToneChip } from "@/components/market";
import { percent, type ChipTone } from "@/lib/format";
import {
  assignErrorText,
  assignPerformer,
  componentLabel,
  filterReason,
  generateMatching,
  matchingErrorText,
  UUID_PATTERN,
  WEIGHTS_PROFILES,
  weightsProfileLabel,
} from "@/lib/matching";
import { tonal, useTokens } from "@/lib/theme";
import type { Lead, Matching, MatchingCandidate, Pilot, RejectedCandidate, WeightsProfile } from "@/lib/types";

const BAND_META: Record<string, { label: string; tone: ChipTone }> = {
  high: { label: "Высокая совместимость", tone: "success" },
  medium: { label: "Средняя совместимость", tone: "warning" },
  low: { label: "Низкая совместимость", tone: "neutral" },
};

const clampPercent = (value: number): number => Math.max(0, Math.min(100, value * 100));

/**
 * Подборка исполнителей по заявке: POST /customer/leads/{id}/matchings.
 * Результат приходит из движка v2 как есть — UI не досчитывает скоры и не подменяет
 * пустую подборку демо-данными. Назначение создаёт пилот прямо из карточки кандидата.
 */
export function MatchingDialog({
  lead,
  assigned,
  onAssigned,
  onClose,
}: {
  lead: Lead;
  /** Уже назначенный по заявке пилот: подборка остаётся для сравнения. */
  assigned?: Pilot | null;
  onAssigned?: (pilot: Pilot) => void;
  onClose: () => void;
}) {
  const tokens = useTokens();
  const theme = useTheme();
  const isSmall = useMediaQuery(theme.breakpoints.down("sm"));
  const leadIsPersisted = UUID_PATTERN.test(String(lead.id));
  const [profile, setProfile] = React.useState<WeightsProfile>("balanced");
  const [matching, setMatching] = React.useState<Matching | null>(null);
  const [loading, setLoading] = React.useState(leadIsPersisted);
  const [error, setError] = React.useState<string | null>(null);
  const [assigningId, setAssigningId] = React.useState<string | null>(null);
  const [assignError, setAssignError] = React.useState<string | null>(null);
  // Назначение из этого диалога перекрывает пропс: страница обновит список пилотов асинхронно.
  const [createdPilot, setCreatedPilot] = React.useState<Pilot | null>(null);
  const assignedPilot = createdPilot ?? assigned ?? null;

  const assign = async (candidate: MatchingCandidate) => {
    if (!candidate.performer_profile_id) return;
    setAssigningId(candidate.id);
    setAssignError(null);
    try {
      const pilot = await assignPerformer(
        String(lead.id),
        candidate.performer_profile_id,
        candidate.mentor_mentee_link_id,
      );
      setCreatedPilot(pilot);
      onAssigned?.(pilot);
    } catch (cause) {
      setAssignError(assignErrorText(cause));
    } finally {
      setAssigningId(null);
    }
  };

  const run = async (nextProfile: WeightsProfile, force: boolean) => {
    if (!leadIsPersisted) return;
    setLoading(true);
    setError(null);
    try {
      setMatching(await generateMatching(String(lead.id), nextProfile, force));
    } catch (cause) {
      setMatching(null);
      setError(matchingErrorText(cause));
    } finally {
      setLoading(false);
    }
  };

  // Расчёт идемпотентен по снимку заявки и профилю весов: при открытии берём активную подборку,
  // force остаётся только за кнопкой «Пересчитать». setState — только после ответа шлюза.
  React.useEffect(() => {
    if (!leadIsPersisted) return;
    let cancelled = false;
    void (async () => {
      try {
        const result = await generateMatching(String(lead.id), "balanced", false);
        if (!cancelled) setMatching(result);
      } catch (cause) {
        if (!cancelled) setError(matchingErrorText(cause));
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [lead.id, leadIsPersisted]);

  const changeProfile = (value: WeightsProfile | null) => {
    if (!value || value === profile) return;
    setProfile(value);
    void run(value, false);
  };

  const activeHint = WEIGHTS_PROFILES.find((item) => item.key === profile)?.hint;

  return (
    <Dialog open onClose={onClose} maxWidth="lg" fullWidth fullScreen={isSmall} aria-labelledby="matching-dialog-title">
      <DialogTitle id="matching-dialog-title" sx={{ pr: 6, pb: 1 }}>
        <Stack direction="row" spacing={1.5} sx={{ alignItems: "flex-start" }}>
          <Box sx={{ flex: 1, minWidth: 0 }}>
            <Typography variant="h5" component="span" sx={{ display: "block", fontWeight: 700 }}>
              Подборка исполнителей
            </Typography>
            <Typography variant="body2" color="text.secondary" sx={{ mt: 0.25 }}>
              {lead.title}
            </Typography>
          </Box>
          <IconButton onClick={onClose} aria-label="Закрыть подборку" size="small">
            <CloseRoundedIcon fontSize="small" />
          </IconButton>
        </Stack>
      </DialogTitle>

      <DialogContent dividers>
        <Stack spacing={2.5}>
          <Stack spacing={1.5}>
            <ToggleButtonGroup
              exclusive
              size="small"
              value={profile}
              onChange={(_event, value: WeightsProfile | null) => changeProfile(value)}
              disabled={loading}
              aria-label="Профиль весов подбора"
              sx={{ flexWrap: "wrap", gap: 1 }}
            >
              {WEIGHTS_PROFILES.map((item) => (
                <ToggleButton
                  key={item.key}
                  value={item.key}
                  sx={{
                    textTransform: "none",
                    borderRadius: "10px !important",
                    border: "1px solid",
                    borderColor: "divider",
                    px: 2,
                    color: tokens.textSecondary,
                    "&.Mui-selected": {
                      bgcolor: tonal(tokens.primary, 0.14),
                      color: tokens.primary,
                      borderColor: alpha(tokens.primary, 0.4),
                      "&:hover": { bgcolor: tonal(tokens.primary, 0.2) },
                    },
                  }}
                >
                  {item.label}
                </ToggleButton>
              ))}
            </ToggleButtonGroup>

            <Stack
              direction={{ xs: "column", sm: "row" }}
              spacing={1.5}
              sx={{ alignItems: { sm: "center" }, justifyContent: "space-between" }}
            >
              <Typography variant="body2" color="text.secondary">
                {activeHint}
              </Typography>
              <Button
                variant="contained"
                onClick={() => void run(profile, true)}
                disabled={loading || !leadIsPersisted}
                startIcon={loading ? <CircularProgress size={16} color="inherit" /> : <AutoAwesomeRoundedIcon />}
                sx={{ flexShrink: 0 }}
              >
                {loading ? "Считаем подборку…" : matching ? "Пересчитать" : "Сформировать подборку"}
              </Button>
            </Stack>
          </Stack>

          {!leadIsPersisted && (
            <Alert severity="info" variant="outlined">
              Заявка ещё не сохранена в базе. Движок подбирает исполнителей только по заявкам из базы: проведите
              диагностику и опубликуйте заявку, чтобы получить реальную подборку.
            </Alert>
          )}

          {assignedPilot && (
            <Alert severity="success" variant="outlined">
              Исполнитель уже назначен: <b>{assignedPilot.performer_name ?? "исполнитель из подборки"}</b>. Бюджет
              заморожен в эскроу, подборка ниже остаётся для сравнения — назначить второго нельзя.
            </Alert>
          )}

          {assignError && <Alert severity="error" variant="outlined">{assignError}</Alert>}

          {loading && <LinearProgress aria-label="Движок считает подборку" />}

          {error && <Alert severity="error" variant="outlined">{error}</Alert>}

          {matching && (
            <MatchingResult
              matching={matching}
              assigned={assignedPilot}
              assigningId={assigningId}
              canAssign={leadIsPersisted}
              onAssign={(candidate) => void assign(candidate)}
            />
          )}
        </Stack>
      </DialogContent>

      <DialogActions sx={{ px: 3, py: 2, gap: 2 }}>
        {!isSmall && (
          <Typography variant="caption" color="text.secondary" sx={{ flex: 1 }}>
            Подборка детерминированная: одинаковые данные заявки и веса дают тот же результат.
          </Typography>
        )}
        <Button onClick={onClose}>Закрыть</Button>
      </DialogActions>
    </Dialog>
  );
}

function MatchingResult({
  matching,
  assigned,
  assigningId,
  canAssign,
  onAssign,
}: {
  matching: Matching;
  assigned: Pilot | null;
  assigningId: string | null;
  canAssign: boolean;
  onAssign: (candidate: MatchingCandidate) => void;
}) {
  const candidates = matching.candidates ?? [];
  const rejected = matching.rejected ?? [];
  const failed = matching.run?.self_check?.failed ?? [];
  const passed = matching.run?.self_check?.passed ?? [];
  const stages = matching.run?.stages ?? [];

  return (
    <Stack spacing={2.5}>
      <Stack direction="row" sx={{ flexWrap: "wrap", gap: 0.75 }}>
        <ToneChip tone="primary" label={`Веса: ${weightsProfileLabel(matching.weights_profile)}`} />
        {matching.algorithm_version && <ToneChip tone="neutral" label={`Алгоритм ${matching.algorithm_version}`} />}
        {matching.dataset_version && <ToneChip tone="neutral" label={`Датасет ${matching.dataset_version}`} />}
        <ToneChip
          tone={failed.length > 0 ? "warning" : "success"}
          label={failed.length > 0 ? `Самопроверка: ${failed.length} замечания` : `Самопроверка пройдена (${passed.length})`}
        />
      </Stack>

      {failed.length > 0 && (
        <Alert severity="warning" variant="outlined">
          <Typography variant="subtitle2" sx={{ fontWeight: 700, mb: 0.5 }}>
            Самопроверка объяснений нашла замечания
          </Typography>
          <Stack component="ul" spacing={0.25} sx={{ m: 0, pl: 2.5 }}>
            {failed.map((item) => (
              <Typography key={item} component="li" variant="body2">
                {item}
              </Typography>
            ))}
          </Stack>
        </Alert>
      )}

      <Box>
        <Typography variant="subtitle2" sx={{ fontWeight: 700 }}>
          Топ-{candidates.length} исполнителей
        </Typography>
        <Typography variant="body2" color="text.secondary">
          Отсортированы движком по скору. Fit — совместимость с заявкой по шкале 0–100, уверенность — доля заполненных
          полей заявки, на которых считался скор.
        </Typography>
      </Box>

      {candidates.length === 0 ? (
        <Alert severity="info" variant="outlined">
          Подходящих исполнителей не нашлось. Движок не подставляет кандидатов, которые не проходят условия заявки —
          уточните бюджет или сроки и пересчитайте подборку.
        </Alert>
      ) : (
        <Stack spacing={2}>
          {candidates.map((candidate) => (
            <CandidateCard
              key={candidate.id}
              candidate={candidate}
              assignedProfileId={assigned?.performer_profile_id ?? null}
              canAssign={canAssign}
              assigning={assigningId === candidate.id}
              assignBlocked={assigned !== null || (assigningId !== null && assigningId !== candidate.id)}
              onAssign={() => onAssign(candidate)}
            />
          ))}
        </Stack>
      )}

      {rejected.length > 0 && <RejectedList rejected={rejected} />}

      {stages.length > 0 && (
        <Typography variant="caption" color="text.secondary">
          Конвейер: {stages.map((stage) => `${stage.name} — ${Math.round(stage.ms)} мс`).join(" · ")}
        </Typography>
      )}
    </Stack>
  );
}

function CandidateCard({
  candidate,
  assignedProfileId,
  canAssign,
  assigning,
  assignBlocked,
  onAssign,
}: {
  candidate: MatchingCandidate;
  assignedProfileId: string | null;
  canAssign: boolean;
  assigning: boolean;
  assignBlocked: boolean;
  onAssign: () => void;
}) {
  const tokens = useTokens();
  const [detailsOpen, setDetailsOpen] = React.useState(false);
  const band = BAND_META[candidate.band] ?? BAND_META.low;
  const bandColor =
    band.tone === "success" ? tokens.success : band.tone === "warning" ? tokens.warning : tokens.textSecondary;
  const isAssigned = assignedProfileId !== null && assignedProfileId === candidate.performer_profile_id;
  const canPick = canAssign && assignedProfileId === null && candidate.performer_profile_id !== null;
  const assignHint = !canAssign
    ? "Заявка ещё не сохранена в базе — назначение недоступно"
    : !candidate.performer_profile_id
      ? "У кандидата нет сохранённого профиля исполнителя"
      : isAssigned
        ? "Этот исполнитель уже получил проект по заявке"
        : assignedProfileId !== null
          ? "Исполнитель уже назначен: назначить второго нельзя"
          : "Создать пилот, заморозить бюджет в эскроу и открыть проект исполнителю";

  return (
    <Card variant="outlined">
      <CardContent>
        <Stack direction={{ xs: "column", sm: "row" }} spacing={2}>
          <Box
            sx={{
              width: { xs: "100%", sm: 96 },
              flexShrink: 0,
              px: 1,
              py: 1.25,
              textAlign: "center",
              borderRadius: 3,
              bgcolor: tonal(bandColor, 0.12),
              border: `1px solid ${alpha(bandColor, 0.32)}`,
            }}
          >
            <Typography variant="h3" sx={{ color: bandColor, fontWeight: 800, lineHeight: 1 }}>
              {candidate.fit}
            </Typography>
            <Typography variant="body2" sx={{ display: "block", mt: 0.5, color: tokens.textSecondary }}>
              fit из 100
            </Typography>
          </Box>

          <Box sx={{ flex: 1, minWidth: 0 }}>
            <Stack direction="row" sx={{ alignItems: "center", flexWrap: "wrap", gap: 0.75 }}>
              <Typography variant="subtitle1" sx={{ fontWeight: 700, lineHeight: 1.3 }}>
                {candidate.performer_name ?? "Исполнитель"}
              </Typography>
              <ToneChip tone={band.tone} label={band.label} />
              {candidate.mentor_mentee_link_id && <ToneChip tone="info" label="Наставник + стажёр" />}
              {isAssigned && <ToneChip tone="success" label="Назначен на заявку" />}
              <Box sx={{ flex: 1 }} />
              <Tooltip title={assignHint}>
                <Box component="span" sx={{ display: "inline-flex", flexShrink: 0 }}>
                  <Button
                    size="small"
                    variant={isAssigned ? "outlined" : "contained"}
                    startIcon={assigning ? <CircularProgress size={14} color="inherit" /> : <PersonAddAltRoundedIcon />}
                    onClick={onAssign}
                    disabled={!canPick || assigning || assignBlocked}
                    aria-label={`Назначить исполнителя ${candidate.performer_name ?? ""}`.trim()}
                  >
                    {isAssigned ? "Исполнитель назначен" : assigning ? "Назначаем…" : "Назначить"}
                  </Button>
                </Box>
              </Tooltip>
            </Stack>

            <Typography variant="caption" color="text.secondary" sx={{ display: "block", mt: 0.25 }}>
              #{candidate.rank} в подборке · уверенность {percent(candidate.confidence)} · скор{" "}
              {candidate.score.toFixed(2).replace(".", ",")}
            </Typography>

            <Typography variant="body2" sx={{ mt: 1 }}>
              {candidate.rationale}
            </Typography>

            {candidate.pros.length > 0 && (
              <Stack component="ul" spacing={0.5} sx={{ listStyle: "none", m: 0, mt: 1.25, p: 0 }}>
                {candidate.pros.map((pro) => (
                  <Stack component="li" key={pro} direction="row" spacing={0.75} sx={{ alignItems: "flex-start" }}>
                    <CheckCircleRoundedIcon fontSize="small" sx={{ color: tokens.success, mt: "2px", flexShrink: 0 }} />
                    <Typography variant="body2">{pro}</Typography>
                  </Stack>
                ))}
              </Stack>
            )}

            {candidate.cons.length > 0 && (
              <Stack component="ul" spacing={0.5} sx={{ listStyle: "none", m: 0, mt: 1, p: 0 }}>
                {candidate.cons.map((con) => (
                  <Stack component="li" key={con} direction="row" spacing={0.75} sx={{ alignItems: "flex-start" }}>
                    <BlockRoundedIcon fontSize="small" sx={{ color: tokens.error, mt: "2px", flexShrink: 0 }} />
                    <Typography variant="body2">{con}</Typography>
                  </Stack>
                ))}
              </Stack>
            )}

            {candidate.warnings.length > 0 && (
              <Alert severity="warning" variant="outlined" sx={{ mt: 1.5 }}>
                <Stack spacing={0.25}>
                  {candidate.warnings.map((warning) => (
                    <Typography key={warning} variant="body2">
                      {warning}
                    </Typography>
                  ))}
                </Stack>
              </Alert>
            )}

            {candidate.counterfactuals.length > 0 && (
              <Box
                sx={{
                  mt: 1.5,
                  p: 1.5,
                  borderRadius: 3,
                  bgcolor: tonal(tokens.info, 0.1),
                  border: `1px solid ${alpha(tokens.info, 0.24)}`,
                }}
              >
                <Stack direction="row" spacing={0.75} sx={{ alignItems: "flex-start" }}>
                  <TipsAndUpdatesRoundedIcon fontSize="small" sx={{ color: tokens.info, mt: "2px", flexShrink: 0 }} />
                  <Box sx={{ minWidth: 0 }}>
                    <Typography variant="subtitle2" sx={{ fontWeight: 700, color: tokens.info }}>
                      Что изменит подборку
                    </Typography>
                    <Stack spacing={0.25} sx={{ mt: 0.25 }}>
                      {candidate.counterfactuals.map((item) => (
                        <Typography key={item} variant="body2">
                          {item}
                        </Typography>
                      ))}
                    </Stack>
                  </Box>
                </Stack>
              </Box>
            )}

            {(candidate.tags.length > 0 || candidate.evidence_case_ids.length > 0) && (
              <Stack direction="row" sx={{ flexWrap: "wrap", gap: 0.75, mt: 1.5 }}>
                {candidate.tags.map((tag) => (
                  <Chip key={tag} size="small" variant="outlined" label={tag} sx={{ borderRadius: "10px" }} />
                ))}
                {candidate.evidence_case_ids.map((caseId) => (
                  <Chip
                    key={caseId}
                    size="small"
                    label={`кейс ${caseId}`}
                    sx={{ borderRadius: "10px", bgcolor: tokens.surfaceContainerHigh, color: tokens.textPrimary }}
                  />
                ))}
              </Stack>
            )}

            {candidate.components.length > 0 && (
              <Box sx={{ mt: 1.5 }}>
                <Button
                  size="small"
                  onClick={() => setDetailsOpen((open) => !open)}
                  endIcon={detailsOpen ? <ExpandLessRoundedIcon /> : <ExpandMoreRoundedIcon />}
                  aria-expanded={detailsOpen}
                  sx={{ px: 0, minHeight: 32 }}
                >
                  Из чего сложился скор
                </Button>
                <Collapse in={detailsOpen} unmountOnExit>
                  <Stack spacing={1} sx={{ mt: 1 }}>
                    {candidate.components.map((component) => (
                      <Box key={component.key}>
                        <Stack direction="row" spacing={1} sx={{ alignItems: "baseline", justifyContent: "space-between" }}>
                          <Typography variant="body2">{componentLabel(component.key)}</Typography>
                          <Typography variant="caption" color="text.secondary">
                            вес {Math.round(component.weight * 100)}% · вклад {percent(component.contribution, 1)}
                          </Typography>
                        </Stack>
                        <LinearProgress
                          variant="determinate"
                          value={clampPercent(component.contribution)}
                          aria-label={`Вклад компонента «${componentLabel(component.key)}»`}
                          sx={{ mt: 0.5 }}
                        />
                      </Box>
                    ))}
                  </Stack>
                </Collapse>
              </Box>
            )}
          </Box>
        </Stack>
      </CardContent>
    </Card>
  );
}

function RejectedList({ rejected }: { rejected: RejectedCandidate[] }) {
  const tokens = useTokens();
  return (
    <Box>
      <Typography variant="subtitle2" sx={{ fontWeight: 700 }}>
        Отсеяны жёсткими фильтрами ({rejected.length})
      </Typography>
      <Typography variant="body2" color="text.secondary" sx={{ mb: 1 }}>
        Эти исполнители не проходят обязательные условия заявки, поэтому в ранжирование не попали — даже если хорошо
        совпадают по смыслу.
      </Typography>
      <Stack spacing={1}>
        {rejected.map((item, index) => (
          <Box
            key={`${item.name}-${index}`}
            sx={{
              p: 1.5,
              borderRadius: 3,
              bgcolor: tokens.surfaceContainer,
              border: `1px solid ${tokens.outlineVariant}`,
            }}
          >
            <Stack direction="row" sx={{ alignItems: "center", flexWrap: "wrap", gap: 0.75 }}>
              <Typography variant="body2" sx={{ fontWeight: 700 }}>
                {item.name}
              </Typography>
              <ToneChip tone="warning" label={filterReason(item.filter_code)} />
              {typeof item.would_score === "number" && (
                <Typography variant="caption" color="text.secondary">
                  был бы скор {percent(item.would_score)}
                </Typography>
              )}
            </Stack>
            <Typography variant="body2" color="text.secondary" sx={{ mt: 0.5 }}>
              {item.filter_detail}
            </Typography>
          </Box>
        ))}
      </Stack>
    </Box>
  );
}
