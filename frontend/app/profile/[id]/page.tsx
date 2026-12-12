"use client";

import * as React from "react";
import { useParams, useRouter } from "next/navigation";
import {
  Box,
  Button,
  Card,
  CardContent,
  Chip,
  Divider,
  Rating,
  Stack,
  Tooltip,
  Typography,
} from "@mui/material";
import { alpha } from "@mui/material/styles";
import ArrowBackRoundedIcon from "@mui/icons-material/ArrowBackRounded";
import VerifiedRoundedIcon from "@mui/icons-material/VerifiedRounded";
import WorkHistoryRoundedIcon from "@mui/icons-material/WorkHistoryRounded";
import PersonRoundedIcon from "@mui/icons-material/PersonRounded";
import { demoPerformers, demoPortfolioCases, demoReviews } from "@/lib/demoData";
import { formatKpiValue, initials, money, shortDate } from "@/lib/format";
import { tonal, useTokens } from "@/lib/theme";

const DELIVERY_MODE_LABELS: Record<string, string> = {
  company: "Компания",
  mentor_mentee: "Наставник + Стажёр",
};

export default function PerformerProfilePage() {
  const tokens = useTokens();
  const router = useRouter();
  const params = useParams<{ id: string }>();
  const id = params?.id ?? "";

  const performer = demoPerformers.find((p) => p.id === id);
  const portfolio = React.useMemo(
    () => demoPortfolioCases.filter((c) => c.performer_profile_id === id),
    [id],
  );
  const reviews = React.useMemo(
    () => demoReviews.filter((r) => r.performer_profile_id === id),
    [id],
  );

  if (!performer) {
    return (
      <Stack spacing={2} sx={{ py: 8, alignItems: "center", textAlign: "center" }}>
        <Typography variant="h5" sx={{ fontWeight: 700 }}>
          Исполнитель не найден
        </Typography>
        <Button startIcon={<ArrowBackRoundedIcon />} onClick={() => router.push("/")}>
          На главную
        </Button>
      </Stack>
    );
  }

  const caps = performer.capabilities;
  const name = performer.display_name ?? "Исполнитель";
  const rating = caps.rating ?? 0;
  const reviewsCount = caps.reviews_count ?? reviews.length;

  return (
    <Stack spacing={2.5}>
      <Button startIcon={<ArrowBackRoundedIcon />} onClick={() => router.back()} sx={{ alignSelf: "flex-start" }}>
        Назад
      </Button>

      {/* Profile header */}
      <Card variant="outlined">
        <CardContent sx={{ p: { xs: 2.5, sm: 3 } }}>
          <Stack direction={{ xs: "column", sm: "row" }} spacing={2.5} sx={{ alignItems: { sm: "flex-start" } }}>
            <Box
              sx={{
                width: 72,
                height: 72,
                borderRadius: "20px",
                display: "grid",
                placeItems: "center",
                bgcolor: performer.verified ? tonal(tokens.primary, 0.14) : tokens.surfaceContainerHigh,
                color: performer.verified ? tokens.primary : "text.secondary",
                fontWeight: 800,
                fontSize: 24,
                flexShrink: 0,
              }}
            >
              {initials(name)}
            </Box>

            <Box sx={{ minWidth: 0, flex: 1 }}>
              <Stack direction="row" spacing={0.75} sx={{ alignItems: "center", flexWrap: "wrap", gap: 0.75 }}>
                <Typography variant="h5" sx={{ fontWeight: 800, lineHeight: 1.2 }}>
                  {name}
                </Typography>
                {performer.verified && (
                  <Tooltip title="Верифицированный исполнитель">
                    <VerifiedRoundedIcon fontSize="small" sx={{ color: tokens.info }} />
                  </Tooltip>
                )}
              </Stack>

              <Typography variant="body1" sx={{ mt: 0.5, maxWidth: 720 }}>
                {performer.headline}
              </Typography>

              <Stack direction="row" spacing={0.75} sx={{ alignItems: "center", mt: 1 }}>
                <Rating value={rating} precision={0.1} size="small" readOnly />
                <Typography variant="body2" sx={{ fontWeight: 700 }}>
                  {rating.toFixed(1)}
                </Typography>
                <Typography variant="body2" color="text.secondary">
                  · {reviewsCount} отзывов
                </Typography>
              </Stack>

              <Stack direction="row" spacing={0.75} sx={{ flexWrap: "wrap", gap: 0.75, mt: 1.5 }}>
                <Chip size="small" variant="outlined" label={`${caps.city ?? "Удалённо"} · ${caps.experience_years ?? "—"} лет опыта`} sx={{ borderRadius: "10px" }} />
                {(caps.delivery_modes ?? []).map((mode) => (
                  <Chip key={mode} size="small" icon={<PersonRoundedIcon />} label={DELIVERY_MODE_LABELS[mode] ?? mode} sx={{ bgcolor: tokens.surfaceContainerHigh }} />
                ))}
                {(caps.verified_cases ?? 0) > 0 && (
                  <Chip size="small" icon={<WorkHistoryRoundedIcon />} label={`${caps.verified_cases} подтверждённых кейса`} sx={{ bgcolor: tonal(tokens.success, 0.12), color: tokens.success, fontWeight: 600 }} />
                )}
              </Stack>
            </Box>
          </Stack>

          {caps.about && (
            <>
              <Divider sx={{ my: 2 }} />
              <Typography variant="overline" color="text.secondary" sx={{ display: "block" }}>
                О исполнителе
              </Typography>
              <Typography variant="body2" sx={{ mt: 0.5, maxWidth: 720 }}>
                {caps.about}
              </Typography>
            </>
          )}

          <Divider sx={{ my: 2 }} />

          <Stack direction={{ xs: "column", sm: "row" }} spacing={1.5} sx={{ flexWrap: "wrap" }}>
            <ProfileStat label="Минимальный бюджет" value={`от ${money(caps.min_budget)}`} />
            <ProfileStat label="Ставка" value={caps.hourly_rate ? `${money(caps.hourly_rate)}/час` : "—"} />
            <ProfileStat label="Скорость отклика" value={`~${caps.response_hours ?? "—"} ч`} />
          </Stack>

          {(caps.industries ?? []).length > 0 && (
            <Stack direction="row" spacing={0.75} sx={{ flexWrap: "wrap", gap: 0.75, mt: 2 }}>
              {(caps.industries ?? []).map((industry) => (
                <Chip key={industry} size="small" variant="outlined" label={industry} sx={{ borderRadius: "10px" }} />
              ))}
            </Stack>
          )}
        </CardContent>
      </Card>

      {/* Portfolio */}
      <Box>
        <Typography variant="h6" sx={{ fontWeight: 700, mb: 1.5 }}>
          Портфолио
        </Typography>
        {portfolio.length === 0 ? (
          <Card variant="outlined">
            <CardContent sx={{ py: 4, textAlign: "center" }}>
              <Typography color="text.secondary">Подтверждённых кейсов пока нет.</Typography>
            </CardContent>
          </Card>
        ) : (
          <Stack spacing={2}>
            {portfolio.map((item) => (
              <Card key={item.id} variant="outlined">
                <CardContent sx={{ p: 2.5 }}>
                  <Stack direction="row" spacing={1} sx={{ alignItems: "center", flexWrap: "wrap", gap: 0.75, mb: 1 }}>
                    <Chip size="small" icon={<VerifiedRoundedIcon />} label={item.industry} sx={{ bgcolor: tonal(tokens.info, 0.12), color: tokens.info, fontWeight: 600 }} />
                    <Chip size="small" icon={<WorkHistoryRoundedIcon />} label="KPI подтверждены" sx={{ bgcolor: tonal(tokens.success, 0.13), color: tokens.success, fontWeight: 600 }} />
                    <Box sx={{ flex: 1 }} />
                    <Typography variant="caption" color="text.secondary">
                      {shortDate(item.confirmed_at ?? item.created_at)}
                    </Typography>
                  </Stack>
                  <Typography variant="subtitle1" sx={{ fontWeight: 700, mb: 1 }}>
                    {item.task}
                  </Typography>
                  <Divider sx={{ mb: 1 }} />
                  <Stack spacing={0.75}>
                    {item.plan_kpis.map((kpi, idx) => {
                      const actual = item.actual_kpis[idx] ?? kpi;
                      return (
                        <Stack key={kpi.code} direction="row" spacing={1} sx={{ alignItems: "center", flexWrap: "wrap" }}>
                          <Typography variant="caption" sx={{ flex: 1, color: "text.secondary", minWidth: 140 }}>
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
                </CardContent>
              </Card>
            ))}
          </Stack>
        )}
      </Box>

      {/* Reviews */}
      <Box>
        <Typography variant="h6" sx={{ fontWeight: 700, mb: 1.5 }}>
          Отзывы
        </Typography>
        {reviews.length === 0 ? (
          <Card variant="outlined">
            <CardContent sx={{ py: 4, textAlign: "center" }}>
              <Typography color="text.secondary">Отзывов пока нет.</Typography>
            </CardContent>
          </Card>
        ) : (
          <Stack spacing={2}>
            {reviews.map((review) => (
              <Card key={review.id} variant="outlined">
                <CardContent sx={{ p: 2.5 }}>
                  <Stack direction="row" spacing={1} sx={{ alignItems: "center", flexWrap: "wrap", gap: 0.75, mb: 1 }}>
                    <Rating value={review.rating} readOnly size="small" />
                    <Typography variant="subtitle2" sx={{ fontWeight: 700 }}>
                      {review.author_name}
                    </Typography>
                    {review.author_company && (
                      <Typography variant="caption" color="text.secondary">
                        {review.author_company}
                      </Typography>
                    )}
                    {review.project && (
                      <Chip size="small" variant="outlined" label={review.project} sx={{ borderRadius: "10px" }} />
                    )}
                    <Box sx={{ flex: 1 }} />
                    <Typography variant="caption" color="text.secondary">
                      {shortDate(review.created_at)}
                    </Typography>
                  </Stack>
                  <Typography variant="body2" color="text.secondary">
                    {review.text}
                  </Typography>
                </CardContent>
              </Card>
            ))}
          </Stack>
        )}
      </Box>
    </Stack>
  );
}

function ProfileStat({ label, value }: { label: string; value: string }) {
  const tokens = useTokens();
  return (
    <Box
      sx={{
        px: 2,
        py: 1.5,
        borderRadius: "14px",
        bgcolor: tokens.surfaceContainer,
        border: `1px solid ${alpha(tokens.outlineVariant, 0.6)}`,
        minWidth: 150,
        flex: "1 1 150px",
      }}
    >
      <Typography variant="caption" color="text.secondary" sx={{ display: "block" }}>
        {label}
      </Typography>
      <Typography variant="subtitle2" sx={{ fontWeight: 700, mt: 0.25 }}>
        {value}
      </Typography>
    </Box>
  );
}
