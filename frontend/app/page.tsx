"use client";

import * as React from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  Box,
  Button,
  Card,
  CardContent,
  Chip,
  InputAdornment,
  Stack,
  TextField,
  Typography,
} from "@mui/material";
import { alpha } from "@mui/material/styles";
import SmartToyRoundedIcon from "@mui/icons-material/SmartToyRounded";
import AutoAwesomeRoundedIcon from "@mui/icons-material/AutoAwesomeRounded";
import ScienceRoundedIcon from "@mui/icons-material/ScienceRounded";
import AccountBalanceWalletRoundedIcon from "@mui/icons-material/AccountBalanceWalletRounded";
import WorkspacePremiumRoundedIcon from "@mui/icons-material/WorkspacePremiumRounded";
import SearchRoundedIcon from "@mui/icons-material/SearchRounded";
import CorporateFareRoundedIcon from "@mui/icons-material/CorporateFareRounded";
import SupportAgentRoundedIcon from "@mui/icons-material/SupportAgentRounded";
import InsightsRoundedIcon from "@mui/icons-material/InsightsRounded";
import ArrowForwardRoundedIcon from "@mui/icons-material/ArrowForwardRounded";
import { LeadCard, PerformerCard, SectionHeader } from "@/components/market";
import { emitOpenDiagnostics } from "@/lib/events";
import { demoLeads, demoPerformers } from "@/lib/demoData";
import { useTokens, tonal } from "@/lib/theme";

const STEPS = [
  { icon: <SmartToyRoundedIcon />, title: "AI-диагностика", text: "5 вопросов — черновик ТЗ, KPI и бюджет пилота" },
  { icon: <AutoAwesomeRoundedIcon />, title: "Умный подбор", text: "Ранжирование исполнителей по релевантности задаче" },
  { icon: <ScienceRoundedIcon />, title: "Песочница", text: "Прогон решения на обезличенных данных, план vs факт" },
  { icon: <AccountBalanceWalletRoundedIcon />, title: "Эскроу", text: "Бюджет в траншах: деньги уходят только после приёмки KPI" },
  { icon: <WorkspacePremiumRoundedIcon />, title: "Кейс", text: "Подтверждённый результат пополняет портфолио исполнителя" },
];

const PERSONAS = [
  { href: "/customer", icon: <CorporateFareRoundedIcon />, title: "Кабинет заказчика", text: "Заявки, пилоты, приёмка KPI, эскроу-сделки" },
  { href: "/performer", icon: <SupportAgentRoundedIcon />, title: "Кабинет исполнителя", text: "Лента задач с матч-скорингом, отклики, портфолио" },
  { href: "/operator", icon: <InsightsRoundedIcon />, title: "Кабинет оператора", text: "Воронка платформы, споры, аудит событий" },
];

function matchesQuery(text: string, query: string): boolean {
  return text.toLowerCase().includes(query.toLowerCase());
}

export default function MarketplacePage() {
  const tokens = useTokens();
  const router = useRouter();
  const [query, setQuery] = React.useState("");

  const openLeads = React.useMemo(() => {
    const active = demoLeads.filter((lead) => ["published", "matching", "in_sandbox", "in_pilot"].includes(lead.status));
    if (!query.trim()) return active;
    return active.filter(
      (lead) => matchesQuery(lead.title, query) || matchesQuery(lead.industry, query) || matchesQuery(lead.pain, query),
    );
  }, [query]);

  const performers = React.useMemo(() => {
    const sorted = [...demoPerformers].sort((a, b) => (b.capabilities.rating ?? 0) - (a.capabilities.rating ?? 0));
    if (!query.trim()) return sorted;
    return sorted.filter((p) => {
      const haystack = `${p.display_name ?? ""} ${p.headline ?? ""} ${(p.capabilities.industries ?? []).join(" ")}`;
      return matchesQuery(haystack, query);
    });
  }, [query]);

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
        <Chip
          icon={<AutoAwesomeRoundedIcon />}
          label="Маркетплейс ИИ-решений"
          sx={{ mb: 2, bgcolor: alpha(tokens.surface, 0.7), fontWeight: 600, borderRadius: "10px" }}
        />
        <Typography variant="h2" sx={{ fontSize: { xs: "1.75rem", sm: "2.25rem", md: "2.75rem" }, fontWeight: 800, lineHeight: 1.15, maxWidth: 720 }}>
          От идеи до подтверждённого ИИ-кейса — через диагностику, песочницу и эскроу
        </Typography>
        <Typography variant="body1" color="text.secondary" sx={{ mt: 1.5, maxWidth: 640 }}>
          Опишите боль — AI соберёт ТЗ и KPI, подберёт исполнителей с подтверждённым опытом, а оплата уйдёт только после приёмки результатов.
        </Typography>

        <Stack direction={{ xs: "column", sm: "row" }} spacing={1.5} sx={{ mt: 3 }}>
          <Button size="large" variant="contained" startIcon={<SmartToyRoundedIcon />} onClick={emitOpenDiagnostics} sx={{ px: 3, py: 1.4 }}>
            Пройти AI-диагностику
          </Button>
          <Button size="large" variant="outlined" onClick={scrollToCatalog} endIcon={<ArrowForwardRoundedIcon />} sx={{ px: 3, py: 1.4 }}>
            Смотреть каталог
          </Button>
        </Stack>

        <TextField
          fullWidth
          placeholder="Поиск: отрасль, задача, исполнитель…"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          sx={{ mt: 3, maxWidth: 560, "& .MuiOutlinedInput-root": { bgcolor: alpha(tokens.surface, 0.75) } }}
          slotProps={{ input: { startAdornment: <InputAdornment position="start"><SearchRoundedIcon /></InputAdornment> } }}
        />
      </Box>

      {/* How it works */}
      <Box>
        <SectionHeader title="Как это работает" subtitle="Пять шагов управляемой воронки — от боли бизнеса до кейса в портфолио" />
        <Box
          sx={{
            display: "grid",
            gap: 1.5,
            gridTemplateColumns: { xs: "1fr", sm: "repeat(2, 1fr)", md: "repeat(5, 1fr)" },
          }}
        >
          {STEPS.map((step, i) => (
            <Card key={step.title} variant="outlined" sx={{ height: "100%" }}>
              <CardContent sx={{ p: 2, "&:last-child": { pb: 2 } }}>
                <Stack direction="row" spacing={1.25} sx={{alignItems: "center",  mb: 1 }}>
                  <Box
                    sx={{
                      width: 34,
                      height: 34,
                      borderRadius: "11px",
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
          subtitle={query.trim() ? `Найдено по запросу «${query}»: ${openLeads.length}` : "Задачи, опубликованные заказчиками и готовые к откликам"}
        />
        {openLeads.length === 0 ? (
          <Card variant="outlined">
            <CardContent sx={{ py: 4, textAlign: "center" }}>
              <Typography color="text.secondary">Ничего не найдено. Попробуйте другой запрос или начните с AI-диагностики.</Typography>
            </CardContent>
          </Card>
        ) : (
          <Box sx={{ display: "grid", gap: 2, gridTemplateColumns: { xs: "1fr", sm: "1fr 1fr", lg: "repeat(3, 1fr)" } }}>
            {openLeads.map((lead) => (
              <LeadCard key={lead.id} lead={lead} />
            ))}
          </Box>
        )}
      </Box>

      <Box>
        <SectionHeader
          title="Исполнители"
          subtitle="Рейтинг, верификация и подтверждённые кейсы — как в маркетплейсе услуг"
          action={
            <Button component={Link} href="/performer" variant="text" endIcon={<ArrowForwardRoundedIcon />} sx={{ display: { xs: "none", sm: "inline-flex" } }}>
              Все исполнители
            </Button>
          }
        />
        <Box sx={{ display: "grid", gap: 2, gridTemplateColumns: { xs: "1fr", sm: "1fr 1fr", lg: "repeat(2, 1fr)" } }}>
          {performers.map((performer) => (
            <PerformerCard key={performer.id} performer={performer} primaryLabel="Открыть подбор" onPrimary={() => router.push("/performer")} />
          ))}
        </Box>
      </Box>

      {/* Personas */}
      <Box>
        <SectionHeader title="Кабинеты" subtitle="Каждая роль видит свою воронку: заказчик, исполнитель и оператор платформы" />
        <Box sx={{ display: "grid", gap: 2, gridTemplateColumns: { xs: "1fr", md: "repeat(3, 1fr)" } }}>
          {PERSONAS.map((persona) => (
            <Card key={persona.href} variant="outlined" component={Link} href={persona.href} sx={{ textDecoration: "none", color: "inherit", transition: "transform .15s ease", "&:hover": { transform: "translateY(-2px)" } }}>
              <CardContent sx={{ p: 2.5 }}>
                <Stack direction="row" spacing={1.5} sx={{alignItems: "center",  mb: 1 }}>
                  <Box sx={{ color: tokens.primary, display: "grid", placeItems: "center" }}>{persona.icon}</Box>
                  <Typography variant="subtitle1" sx={{ fontWeight: 700 }}>
                    {persona.title}
                  </Typography>
                </Stack>
                <Typography variant="body2" color="text.secondary">
                  {persona.text}
                </Typography>
              </CardContent>
            </Card>
          ))}
        </Box>
      </Box>
    </Stack>
  );
}