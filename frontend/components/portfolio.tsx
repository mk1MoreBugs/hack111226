"use client";

import { Box, Card, CardContent, Chip, Divider, Stack, Typography } from "@mui/material";
import { alpha } from "@mui/material/styles";
import VerifiedRoundedIcon from "@mui/icons-material/VerifiedRounded";
import WorkHistoryRoundedIcon from "@mui/icons-material/WorkHistoryRounded";
import ScheduleRoundedIcon from "@mui/icons-material/ScheduleRounded";
import { caseTitle } from "@/lib/portfolio";
import { ClientTime } from "@/components/ClientTime";
import { formatKpiValue, plural } from "@/lib/format";
import { tonal, useTokens } from "@/lib/theme";
import type { PortfolioCase } from "@/lib/types";

/** Срок внедрения строкой: 21 день / 23 дня / 38 дней. */
const durationLabel = (days: number): string => `${days} ${plural(days, "день", "дня", "дней")}`;

/** Длинный текст кейса режется двумя строками — целиком он раскрыт на странице профиля. */
const CLAMP_TWO_LINES = {
  display: "-webkit-box",
  WebkitLineClamp: 2,
  WebkitBoxOrient: "vertical",
  overflow: "hidden",
} as const;

/**
 * Зелёная плашка профиля. Принимает длину портфолио, а не `capabilities.verified_cases`:
 * счётчик и список кейсов берутся из одного источника и не расходятся.
 */
export function VerifiedCasesChip({ count }: { count: number }) {
  const tokens = useTokens();
  if (count <= 0) return null;
  return (
    <Chip
      size="small"
      icon={<WorkHistoryRoundedIcon />}
      label={`${count} ${plural(count, "подтверждённый кейс", "подтверждённых кейса", "подтверждённых кейсов")}`}
      sx={{ bgcolor: tonal(tokens.success, 0.12), color: tokens.success, fontWeight: 600 }}
    />
  );
}

interface PortfolioCaseProps {
  item: PortfolioCase;
}

/** Компактный кейс для карточки исполнителя: название, проблема, решение, срок и результат. */
export function PortfolioCaseSummary({ item }: PortfolioCaseProps) {
  const tokens = useTokens();
  return (
    <Box
      sx={{
        p: 1.5,
        borderRadius: "14px",
        bgcolor: tokens.surfaceContainer,
        border: `1px solid ${alpha(tokens.outlineVariant, 0.7)}`,
      }}
    >
      <Stack direction="row" spacing={1} sx={{ alignItems: "baseline", justifyContent: "space-between" }}>
        <Typography variant="subtitle2" sx={{ fontWeight: 700, lineHeight: 1.3, flex: 1, ...CLAMP_TWO_LINES }}>
          {caseTitle(item)}
        </Typography>
        {typeof item.duration_days === "number" && (
          <Typography variant="caption" color="text.secondary" sx={{ whiteSpace: "nowrap" }}>
            {durationLabel(item.duration_days)}
          </Typography>
        )}
      </Stack>
      <Stack spacing={0.5} sx={{ mt: 0.75 }}>
        {item.problem && <CaseLine label="Проблема" text={item.problem} />}
        {item.solution && <CaseLine label="Решение" text={item.solution} />}
        {item.result && <CaseLine label="Результат" text={item.result} tone={tokens.success} />}
      </Stack>
    </Box>
  );
}

/** Полный кейс портфолио: история внедрения и приёмка план/факт по KPI. */
export function PortfolioCaseDetails({ item }: PortfolioCaseProps) {
  const tokens = useTokens();
  return (
    <Card variant="outlined">
      <CardContent sx={{ p: 2.5, "&:last-child": { pb: 2.5 } }}>
        <Stack direction="row" spacing={1} sx={{ alignItems: "center", flexWrap: "wrap", gap: 0.75, mb: 1 }}>
          <Chip
            size="small"
            icon={<VerifiedRoundedIcon />}
            label={item.industry}
            sx={{ bgcolor: tonal(tokens.info, 0.12), color: tokens.info, fontWeight: 600 }}
          />
          <Chip
            size="small"
            icon={<WorkHistoryRoundedIcon />}
            label="KPI подтверждены"
            sx={{ bgcolor: tonal(tokens.success, 0.13), color: tokens.success, fontWeight: 600 }}
          />
          {typeof item.duration_days === "number" && (
            <Chip
              size="small"
              variant="outlined"
              icon={<ScheduleRoundedIcon />}
              label={`Внедрение: ${durationLabel(item.duration_days)}`}
              sx={{ borderRadius: "10px" }}
            />
          )}
          <Box sx={{ flex: 1 }} />
          <Typography variant="caption" color="text.secondary">
            <ClientTime value={item.confirmed_at ?? item.created_at} mode="shortDate" />
          </Typography>
        </Stack>

        <Typography variant="subtitle1" sx={{ fontWeight: 700, mb: 1 }}>
          {caseTitle(item)}
        </Typography>
        <Divider sx={{ mb: 1.5 }} />

        <Stack spacing={1.25}>
          {item.problem && <CaseSection label="Проблема" text={item.problem} />}
          {item.solution && <CaseSection label="Решение" text={item.solution} />}
          {item.result && (
            <Box
              sx={{
                p: 1.5,
                borderRadius: "12px",
                bgcolor: tonal(tokens.success, 0.08),
                border: `1px solid ${alpha(tokens.success, 0.22)}`,
              }}
            >
              <Typography variant="caption" sx={{ fontWeight: 700, color: tokens.success, display: "block" }}>
                Результат внедрения
              </Typography>
              <Typography variant="body2">{item.result}</Typography>
            </Box>
          )}
        </Stack>

        {item.plan_kpis.length > 0 && <CaseKpis item={item} />}
      </CardContent>
    </Card>
  );
}

function CaseLine({ label, text, tone }: { label: string; text: string; tone?: string }) {
  return (
    <Typography variant="caption" sx={{ lineHeight: 1.45, color: tone ?? "text.secondary", ...CLAMP_TWO_LINES }}>
      <Box component="span" sx={{ fontWeight: 700, color: tone ?? "text.primary" }}>
        {label}:{" "}
      </Box>
      {text}
    </Typography>
  );
}

function CaseSection({ label, text }: { label: string; text: string }) {
  return (
    <Box>
      <Typography variant="caption" sx={{ fontWeight: 700, color: "text.secondary", display: "block" }}>
        {label}
      </Typography>
      <Typography variant="body2" sx={{ mt: 0.25 }}>
        {text}
      </Typography>
    </Box>
  );
}

function CaseKpis({ item }: PortfolioCaseProps) {
  const tokens = useTokens();
  return (
    <Box sx={{ mt: 1.75 }}>
      <Typography variant="overline" color="text.secondary" sx={{ display: "block" }}>
        План / факт KPI
      </Typography>
      <Stack spacing={0.75} sx={{ mt: 0.5 }}>
        {item.plan_kpis.map((kpi, idx) => {
          const actual = item.actual_kpis[idx] ?? kpi;
          return (
            <Stack key={kpi.code} direction="row" spacing={1} sx={{ alignItems: "center", flexWrap: "wrap" }}>
              <Typography variant="caption" sx={{ flex: 1, minWidth: 140, color: "text.secondary" }}>
                {kpi.name}
              </Typography>
              <Typography variant="caption">план {formatKpiValue(kpi.target, kpi.unit)}</Typography>
              <Typography variant="caption" sx={{ fontWeight: 700, color: tokens.success }}>
                факт {formatKpiValue(actual.target, actual.unit)}
              </Typography>
            </Stack>
          );
        })}
      </Stack>
    </Box>
  );
}
