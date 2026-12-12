"use client";

import * as React from "react";
import { Box, Button, Card, CardContent, Chip, Divider, Rating, Stack, Tooltip, Typography } from "@mui/material";
import { alpha, useTheme } from "@mui/material/styles";
import VerifiedRoundedIcon from "@mui/icons-material/VerifiedRounded";
import PersonRoundedIcon from "@mui/icons-material/PersonRounded";
import { ClientTime } from "@/components/ClientTime";
import { initials, money, percent, plural, statusMeta, LEAD_STATUS, type ChipTone } from "@/lib/format";
import { tonal, useTokens, type BrandTokens } from "@/lib/theme";
import { scalePx } from "@/lib/layout";
import { PortfolioCaseSummary, VerifiedCasesChip } from "@/components/portfolio";
import type { Lead, LeadStatus, PerformerProfile, PortfolioCase } from "@/lib/types";

/** Сколько кейсов показываем прямо в карточке: остальные живут в профиле. */
const PORTFOLIO_PREVIEW_SIZE = 2;

/**
 * Chip tones resolve against the active theme instead of hardcoded hex values —
 * a static #4f46e5 label on a dark tonal container only reaches ~2.4:1.
 */
const TONE_TOKEN: Record<ChipTone, keyof BrandTokens> = {
  neutral: "textSecondary",
  primary: "primary",
  success: "success",
  warning: "warning",
  error: "error",
  info: "info",
};

/** MD3-style tonal chip: soft container + strong label, readable in both color modes. */
export function ToneChip({ tone, label, size = "small", ...rest }: { tone: ChipTone; label: string; size?: "small" | "medium" } & Omit<React.ComponentProps<typeof Chip>, "tone" | "label">) {
  const mode = useTheme().palette.mode;
  const color = useTokens()[TONE_TOKEN[tone]];
  return (
    <Chip
      size={size}
      label={label}
      sx={{
        fontWeight: 600,
        borderRadius: "10px",
        bgcolor: tonal(color, mode === "dark" ? 0.22 : 0.13),
        color: color,
        border: `1px solid ${alpha(color, mode === "dark" ? 0.35 : 0.25)}`,
      }}
      {...rest}
    />
  );
}

export function LeadStatusChip({ status }: { status: string }) {
  const meta = statusMeta(LEAD_STATUS, status);
  return <ToneChip tone={meta.tone} label={meta.label} />;
}

export function SectionHeader({ title, subtitle, action }: { title: string; subtitle?: string; action?: React.ReactNode }) {
  return (
    <Stack
      // На телефоне крупный заголовок и кнопки-фильтры делят 360px: экшен встаёт под текст,
      // а не выдавливает заголовок в нулевую ширину. С sm — снова одна строка.
      direction={{ xs: "column", sm: "row" }}
      spacing={2}
      sx={{ alignItems: { xs: "flex-start", sm: "center" }, mb: 2 }}
    >
      <Box sx={{ minWidth: 0, flex: 1 }}>
        <Typography variant="h5" sx={{ fontWeight: 700, lineHeight: 1.25 }}>
          {title}
        </Typography>
        {subtitle && (
          <Typography variant="body2" color="text.secondary">
            {subtitle}
          </Typography>
        )}
      </Box>
      {action}
    </Stack>
  );
}

interface LeadRecommendation {
  score: number;
  reasons: string[];
}

interface LeadCardProps {
  lead: Lead;
  /** Optional trailing action (publish, respond…). */
  action?: React.ReactNode;
  onSelect?: () => void;
  selected?: boolean;
  /** Имя организации исполнителя, если по заявке уже создан пилот. */
  assignedTo?: string | null;
  /** Рекомендация движка подбора: показывается внутри карточки, а не отдельным блоком. */
  recommendation?: LeadRecommendation;
  /**
   * Стадия потока для чипа статуса: заказчику показываем «В работе»/«Завершено»
   * по прогрессу внедрения, а не сырой статус заявки. По умолчанию — статус заявки.
   */
  status?: LeadStatus;
}

export function LeadCard({ lead, action, onSelect, selected, assignedTo, recommendation, status }: LeadCardProps) {
  const tokens = useTokens();
  return (
    <Card
      variant="outlined"
      onClick={onSelect}
      sx={{
        height: "100%",
        display: "flex",
        flexDirection: "column",
        cursor: onSelect ? "pointer" : "default",
        borderColor: selected ? tokens.primary : tokens.outlineVariant,
        borderWidth: selected ? 2 : 1,
        transition: "border-color .15s ease, transform .15s ease",
        "&:hover": onSelect ? { transform: "translateY(-2px)", borderColor: alpha(tokens.primary, 0.5) } : undefined,
      }}
    >
      <CardContent sx={{ flex: 1, p: 2.5, "&:last-child": { pb: 2.5 } }}>
        <Stack direction="row" spacing={1} sx={{alignItems: "center",  mb: 1.5, flexWrap: "wrap", gap: 0.75 }}>
          <LeadStatusChip status={status ?? lead.status} />
          <Chip size="small" variant="outlined" label={lead.industry} sx={{ borderRadius: "10px" }} />
          <Box sx={{ flex: 1 }} />
          <Typography variant="caption" color="text.secondary">
            <ClientTime value={lead.created_at} mode="relative" />
          </Typography>
        </Stack>

        <Typography variant="subtitle1" sx={{ fontWeight: 700, lineHeight: 1.3, mb: 0.75 }}>
          {lead.title}
        </Typography>
        {assignedTo && (
          <Stack direction="row" spacing={0.75} sx={{ alignItems: "center", mb: 1 }}>
            <PersonRoundedIcon fontSize="small" sx={{ color: tokens.success }} />
            <Typography variant="caption" sx={{ fontWeight: 600, color: tokens.success }}>
              Исполнитель: {assignedTo}
            </Typography>
          </Stack>
        )}
        <Typography
          variant="body2"
          color="text.secondary"
          sx={{ mb: 1.75, display: "-webkit-box", WebkitLineClamp: 2, WebkitBoxOrient: "vertical", overflow: "hidden" }}
        >
          {lead.pain}
        </Typography>

        <Stack direction="row" sx={{ flexWrap: "wrap", gap: 0.75, mb: 2 }}>
          {lead.target_kpis.slice(0, 3).map((kpi) => (
            <Tooltip key={kpi.code} title={`Целевой KPI · вес в приёмке: ${typeof kpi.weight === "number" ? percent(kpi.weight) : "—"}`}>
              <Chip
                size="small"
                label={`${kpi.name}: ${kpi.target} ${kpi.unit}`}
                sx={{ bgcolor: tonal(tokens.secondary, 0.12), color: tokens.secondary, fontWeight: 600 }}
              />
            </Tooltip>
          ))}
        </Stack>

        {recommendation && (
          <Box
            sx={{
              mb: 1.5,
              p: 2,
              // Рамка облегает содержимое (+ padding), а не растягивается на всю карточку.
              width: "fit-content",
              maxWidth: "100%",
              borderRadius: 3,
              bgcolor: tonal(recommendation.score >= 0.6 ? tokens.success : tokens.warning, 0.08),
              border: `1px solid ${alpha(recommendation.score >= 0.6 ? tokens.success : tokens.warning, 0.22)}`,
            }}
          >
            <Stack direction="row" spacing={1} sx={{ alignItems: "center", mb: 0.5 }}>
              <Chip
                size="small"
                label={`${Math.round(recommendation.score * 100)}% fit`}
                sx={{
                  fontWeight: 700,
                  borderRadius: "10px",
                  bgcolor: tonal(recommendation.score >= 0.6 ? tokens.success : tokens.warning, 0.16),
                  color: recommendation.score >= 0.6 ? tokens.success : tokens.warning,
                }}
              />
              <Typography variant="caption" color="text.secondary">
                рекомендация для вашего профиля
              </Typography>
            </Stack>
            <Stack spacing={0.5}>
              {recommendation.reasons.slice(0, 3).map((reason) => (
                <Typography key={reason} variant="caption" color="text.secondary" sx={{ display: "block" }}>
                  • {reason}
                </Typography>
              ))}
            </Stack>
          </Box>
        )}

        <Divider sx={{ mb: 1.5 }} />
        <Stack direction="row" sx={{ alignItems: "center", justifyContent: "space-between" }}>
          <Box>
            <Typography variant="caption" color="text.secondary" sx={{ display: "block", lineHeight: 1.2 }}>
              Бюджет внедрения
            </Typography>
            <Typography variant="subtitle1" sx={{ fontWeight: 700, color: tokens.primary }}>
              {money(lead.budget)}
            </Typography>
          </Box>
          {action}
        </Stack>
      </CardContent>
    </Card>
  );
}

interface PerformerCardProps {
  performer: PerformerProfile;
  /** Портфолио исполнителя; длина списка задаёт число на зелёной плашке. */
  cases?: PortfolioCase[];
  /** Relevance score 0..1 shown as a match badge when provided. */
  matchScore?: number;
  matchHint?: string;
  onPrimary?: () => void;
  primaryLabel?: string;
  /** Makes the whole card clickable (e.g. to open the public performer profile). */
  onOpen?: () => void;
}

export function PerformerCard({ performer, cases = [], matchScore, matchHint, onPrimary, primaryLabel = "Профиль", onOpen }: PerformerCardProps) {
  const tokens = useTokens();
  const caps = performer.capabilities;
  const name = performer.display_name ?? "Исполнитель";
  const previewCases = cases.slice(0, PORTFOLIO_PREVIEW_SIZE);
  const restCases = cases.length - previewCases.length;
  return (
    <Card
      variant="outlined"
      onClick={onOpen}
      sx={{
        height: "100%",
        display: "flex",
        flexDirection: "column",
        cursor: onOpen ? "pointer" : "default",
        transition: "border-color .15s ease, transform .15s ease",
        "&:hover": onOpen ? { transform: "translateY(-2px)", borderColor: alpha(tokens.primary, 0.5) } : undefined,
      }}
    >
      <CardContent sx={{ flex: 1, p: 2.5, "&:last-child": { pb: 2.5 } }}>
        <Stack direction="row" spacing={1.5} sx={{alignItems: "flex-start",  mb: 1.5 }}>
          <Box
            sx={{
              width: scalePx(44),
              height: scalePx(44),
              borderRadius: "18px",
              flexShrink: 0,
              display: "grid",
              placeItems: "center",
              bgcolor: performer.verified ? tonal(tokens.primary, 0.14) : tokens.surfaceContainerHigh,
              color: performer.verified ? tokens.primary : "text.secondary",
              fontWeight: 700,
              fontSize: scalePx(15),
            }}
          >
            {initials(name)}
          </Box>
          <Box sx={{ minWidth: 0, flex: 1 }}>
            <Stack direction="row" spacing={0.5} sx={{ alignItems: "center" }}>
              {/* Имя переносится на вторую строку: при кегле x1.25 длинные юрлица
                  не влезают в одну строку и обрезались бы многоточием. */}
              <Typography variant="subtitle1" sx={{ fontWeight: 700, lineHeight: 1.25, minWidth: 0 }}>
                {name}
              </Typography>
              {performer.verified && (
                <Tooltip title="Верифицированный исполнитель">
                  <VerifiedRoundedIcon fontSize="small" sx={{ color: tokens.info, flexShrink: 0 }} />
                </Tooltip>
              )}
            </Stack>
            <Typography variant="caption" color="text.secondary" sx={{ display: "block" }} noWrap>
              {caps.city ?? "Удалённо"} · {caps.experience_years ?? "—"} лет опыта
            </Typography>
            <Stack direction="row" spacing={0.75} sx={{alignItems: "center",  mt: 0.25 }}>
              <Rating value={caps.rating ?? 0} precision={0.1} size="small" readOnly />
              <Typography variant="caption" color="text.secondary">
                {(caps.rating ?? 0).toFixed(1)} ({caps.reviews_count ?? 0})
              </Typography>
            </Stack>
          </Box>
          {typeof matchScore === "number" && (
            <Tooltip title={matchHint ?? "Релевантность задаче"}>
              <Chip
                label={`${Math.round(matchScore * 100)}% fit`}
                sx={{
                  fontWeight: 700,
                  borderRadius: "10px",
                  bgcolor: tonal(tokens.success, 0.14),
                  color: tokens.success,
                  border: `1px solid ${alpha(tokens.success, 0.3)}`,
                }}
              />
            </Tooltip>
          )}
        </Stack>

        <Typography
          variant="body2"
          sx={{ mb: 1.5, display: "-webkit-box", WebkitLineClamp: 2, WebkitBoxOrient: "vertical", overflow: "hidden" }}
        >
          {performer.headline}
        </Typography>

        <Stack direction="row" sx={{ flexWrap: "wrap", gap: 0.75, mb: 2 }}>
          {(caps.industries ?? []).slice(0, 3).map((industry) => (
            <Chip key={industry} size="small" variant="outlined" label={industry} sx={{ borderRadius: "10px" }} />
          ))}
          <VerifiedCasesChip count={cases.length} />
          {caps.delivery_modes?.includes("mentor_mentee") && (
            <Chip size="small" icon={<PersonRoundedIcon />} label="Наставник + Стажёр" sx={{ bgcolor: tokens.surfaceContainerHigh }} />
          )}
        </Stack>

        {previewCases.length > 0 && (
          <Box sx={{ mb: 2 }}>
            <Typography variant="overline" color="text.secondary" sx={{ display: "block", mb: 0.75 }}>
              Портфолио
            </Typography>
            <Stack spacing={1}>
              {previewCases.map((item) => (
                <PortfolioCaseSummary key={item.id} item={item} />
              ))}
            </Stack>
            {restCases > 0 && (
              <Typography variant="caption" color="text.secondary" sx={{ display: "block", mt: 1 }}>
                Ещё {restCases} {plural(restCases, "кейс", "кейса", "кейсов")} — в профиле
              </Typography>
            )}
          </Box>
        )}

        <Divider sx={{ mb: 1.5 }} />
        <Stack direction="row" spacing={1} sx={{ alignItems: "center", justifyContent: "space-between" }}>
          <Stack spacing={0}>
            <Typography variant="caption" color="text.secondary" sx={{ lineHeight: 1.3 }}>
              от {money(caps.min_budget)} · {caps.hourly_rate ? `${money(caps.hourly_rate)}/час` : "—"}
            </Typography>
            <Typography variant="caption" color="text.secondary" sx={{ lineHeight: 1.3 }}>
              ответ за ~{caps.response_hours ?? "—"} ч
            </Typography>
          </Stack>
          {onPrimary && (
            <Button size="small" variant="contained" onClick={onPrimary} sx={{ flexShrink: 0 }}>
              {primaryLabel}
            </Button>
          )}
        </Stack>
      </CardContent>
    </Card>
  );
}