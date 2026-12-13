"use client";

import * as React from "react";
import { useRouter } from "next/navigation";
import {
  Box,
  Button,
  Card,
  CardContent,
  Stack,
  Typography,
} from "@mui/material";
import { alpha } from "@mui/material/styles";
import SmartToyRoundedIcon from "@mui/icons-material/SmartToyRounded";
import AutoAwesomeRoundedIcon from "@mui/icons-material/AutoAwesomeRounded";
import AccountBalanceWalletRoundedIcon from "@mui/icons-material/AccountBalanceWalletRounded";
import WorkspacePremiumRoundedIcon from "@mui/icons-material/WorkspacePremiumRounded";
import ArrowForwardRoundedIcon from "@mui/icons-material/ArrowForwardRounded";
import { LeadCard, PerformerCard, SectionHeader } from "@/components/market";
import { apiGet } from "@/lib/api";
import { emitOpenDiagnostics } from "@/lib/events";
import { useRemote } from "@/lib/useRemote";
import { demoLeads, demoPerformers } from "@/lib/demoData";
import { portfolioFor } from "@/lib/portfolio";
import { useTokens, tonal } from "@/lib/theme";
import { scalePx } from "@/lib/layout";
import type { Lead } from "@/lib/types";
import { AlignVerticalCenter } from "@mui/icons-material";

const STEPS = [
  { icon: <SmartToyRoundedIcon />, title: "AI-диагностика", text: "10 вопросов — ИИ-технологии, KPI и черновик ТЗ" },
  { icon: <AutoAwesomeRoundedIcon />, title: "Умный подбор", text: "Ранжирование исполнителей по релевантности задаче" },
  { icon: <AccountBalanceWalletRoundedIcon />, title: "Эскроу", text: "Бюджет в траншах: деньги уходят только после приёмки KPI" },
  { icon: <WorkspacePremiumRoundedIcon />, title: "Кейс", text: "Подтверждённый результат пополняет портфолио исполнителя" },
];

export default function MarketplacePage() {
  const tokens = useTokens();
  const router = useRouter();

  // The customer cabinet is the source of truth for leads on the home page.
  const leads = useRemote<Lead>(() => apiGet<Lead[]>("/api/v1/customer/leads", "decision_maker"), demoLeads);

  const openLeads = React.useMemo(
    () => leads.data.filter((lead) => ["published", "matching", "awarded", "in_pilot"].includes(lead.status)),
    [leads.data],
  );

  const performers = React.useMemo(
    () => [...demoPerformers].sort((a, b) => (b.capabilities.rating ?? 0) - (a.capabilities.rating ?? 0)),
    [],
  );

  // Портфолио отдаётся карточке целиком: из него же считается плашка «N подтверждённых кейсов».
  const portfolioByPerformer = React.useMemo(
    () => new Map(performers.map((performer) => [performer.id, portfolioFor(performer.id)])),
    [performers],
  );

  const scrollToCatalog = () => {
    document.getElementById("catalog")?.scrollIntoView({ behavior: "smooth", block: "start" });
  };

  return (
    <Stack spacing={{ xs: 4, md: 6 }}>
      {/* Hero */}
      <Box
        sx={{
          borderRadius: { xs: 4, md: 6 },
          p: { xs: 3, sm: 4, md: 6 },
          background: `linear-gradient(135deg, ${tonal(tokens.primary, 0.14)}, ${tonal(tokens.secondary, 0.12)})`,
          border: `1px solid ${alpha(tokens.primary, 0.2)}`,
        }}
      >
        <Typography variant="h2" sx={{ fontSize: { xs: "1.6rem", sm: "2rem", md: "2.25rem", lg: "2.75rem" }, fontWeight: 800, lineHeight: 1.15, maxWidth: 720 }}>
          От идеи до подтверждённого ИИ-кейса
        </Typography>
        <Typography variant="body1" color="text.secondary" sx={{ mt: 1.5, maxWidth: 640 }}>
          Опишите боль — AI соберёт ТЗ и KPI, подберёт исполнителей с подтверждённым опытом, а оплата уйдёт только после приёмки результатов.
        </Typography>

        <Stack direction={{ xs: "column", sm: "row" }} spacing={1.5} sx={{ mt: 3 }}>
          <Button size="large" variant="contained" startIcon={<SmartToyRoundedIcon />} onClick={emitOpenDiagnostics} sx={{ px: 3, py: 1.4 }}>
            Пройти AI-диагностику
          </Button>
        </Stack>
      </Box>

      {/* How it works */}
      <Box>
        <SectionHeader title="Как это работает" subtitle="Пять шагов управляемой воронки — от боли бизнеса до кейса в портфолио" />
        <Box
          sx={{
            display: "grid",
            gap: 1.5,
            gridTemplateColumns: { xs: "1fr", sm: "repeat(2, 1fr)", md: "repeat(3, 1fr)", lg: "repeat(4, 1fr)", xl: "repeat(5, 1fr)" },
          }}
        >
          {STEPS.map((step, i) => (
            <Card key={step.title} variant="outlined" sx={{ height: "100%" }}>
              <CardContent sx={{ p: 2, "&:last-child": { pb: 2 } }}>
                <Stack direction="row" spacing={1.25} sx={{alignItems: "center",  mb: 1 }}>
                  <Box
                    sx={{
                      width: scalePx(34),
                      height: scalePx(34),
                      borderRadius: "15px",
                      display: "grid",
                      placeItems: "center",
                      bgcolor: tonal(i % 2 === 0 ? tokens.primary : tokens.secondary, 0.14),
                      color: i % 2 === 0 ? tokens.primary : tokens.secondary,
                      flexShrink: 0,
                    }}
                  >
                    {step.icon}
                  </Box>
                  <Typography variant="caption" sx={{ fontWeight: 700, color: "text.secondary" }}>
                    Шаг {i + 1}
                  </Typography>
                </Stack>
                <Typography variant="subtitle2" sx={{ fontWeight: 700, mb: 0.5 }}>
                  {step.title}
                </Typography>
                <Typography variant="caption" color="text.secondary" sx={{ display: "block", lineHeight: 1.45 }}>
                  {step.text}
                </Typography>
              </CardContent>
            </Card>
          ))}
        </Box>
      </Box>

      {/* Catalog */}
      <Box id="catalog">
        <SectionHeader
          title="Активные задачи"
          subtitle="Задачи, опубликованные заказчиками и готовые к откликам"
        />
        {openLeads.length === 0 ? (
          <Card variant="outlined">
            <CardContent sx={{ py: 4, textAlign: "center" }}>
              <Typography color="text.secondary">Пока нет открытых задач — начните с AI-диагностики.</Typography>
            </CardContent>
          </Card>
        ) : (
          <Box sx={{ display: "grid", gap: 2, gridTemplateColumns: { xs: "1fr", sm: "1fr 1fr", lg: "repeat(3, 1fr)" } }}>
            {openLeads.map((lead) => (
              <LeadCard key={lead.id} lead={lead} onSelect={() => router.push("/customer")} />
            ))}
          </Box>
        )}
      </Box>

      <Box>
        <SectionHeader
          title="Исполнители"
          subtitle="Рейтинг, верификация и подтверждённые кейсы — как в маркетплейсе услуг"
        />
        <Box sx={{ display: "grid", gap: 2, gridTemplateColumns: { xs: "1fr", sm: "1fr 1fr", lg: "repeat(2, 1fr)" } }}>
          {performers.map((performer) => (
            <PerformerCard
              key={performer.id}
              performer={performer}
              cases={portfolioByPerformer.get(performer.id) ?? []}
              onOpen={() => router.push(`/profile/${performer.id}`)}
            />
          ))}
        </Box>
      </Box>
    </Stack>
  );
}
