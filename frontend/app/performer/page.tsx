"use client";

import * as React from "react";
import {
  Alert,
  Box,
  Button,
  Card,
  CardContent,
  Chip,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  Divider,
  InputAdornment,
  LinearProgress,
  MenuItem,
  Snackbar,
  Stack,
  Tab,
  Tabs,
  TextField,
  ToggleButton,
  ToggleButtonGroup,
  Tooltip,
  Typography,
  useMediaQuery,
} from "@mui/material";import { alpha, useTheme } from "@mui/material/styles";
import SearchRoundedIcon from "@mui/icons-material/SearchRounded";
import SendRoundedIcon from "@mui/icons-material/SendRounded";
import WorkspacePremiumRoundedIcon from "@mui/icons-material/WorkspacePremiumRounded";
import VerifiedRoundedIcon from "@mui/icons-material/VerifiedRounded";
import GroupRoundedIcon from "@mui/icons-material/GroupRounded";
import { LeadCard, SectionHeader, ToneChip } from "@/components/market";
import { apiGet, apiPost, tryCall } from "@/lib/api";
import { useRemote } from "@/lib/useRemote";
import { demoLeads, demoPerformers, demoPortfolioCases, demoProjects } from "@/lib/demoData";
import { dateTime, formatKpiValue, money, relativeTime, statusMeta, MILESTONE_STATUS, PILOT_STATUS, PROPOSAL_STATUS } from "@/lib/format";
import { tonal, useTokens } from "@/lib/theme";
import { SEED } from "@/lib/constants";
import type { Lead, PerformerCapabilities, Pilot, PortfolioCase, Proposal } from "@/lib/types";

type SortKey = "relevance" | "budget" | "fresh";

const SORTS: { key: SortKey; label: string }[] = [
  { key: "relevance", label: "Релевантность" },
  { key: "budget", label: "Бюджет ↓" },
  { key: "fresh", label: "Сначала новые" },
];

const REVIEW_CADENCES = [
  { value: "weekly", label: "Еженедельные созвоны" },
  { value: "biweekly", label: "Раз в две недели" },
  { value: "final", label: "Только финальная приёмка" },
];

/** Mirrors backend matching stub weights: industry .4 · cases .3 · mentor_mentee .2 · verified .1 */
function relevance(lead: Lead, caps: PerformerCapabilities): { score: number; reasons: string[] } {
  const reasons: string[] = [];
  let score = 0;
  const industryHit = (caps.industries ?? []).some((i) => i.toLowerCase() === lead.industry.toLowerCase());
  if (industryHit) {
    score += 0.4;
    reasons.push(`отрасль «${lead.industry}» в вашем профиле (+0.40)`);
  } else {
    reasons.push("отрасль не совпадает с профилем (+0.00 из 0.40)");
  }
  const casesPart = (0.3 * Math.min(caps.verified_cases ?? 0, 3)) / 3;
  if (casesPart > 0) {
    score += casesPart;
    reasons.push(`${caps.verified_cases ?? 0} подтверждённых кейса (+${casesPart.toFixed(2)})`);
  }
  if (caps.delivery_modes?.includes("mentor_mentee")) {
    score += 0.2;
    reasons.push("доступен формат Наставник + Стажёр (+0.20)");
  }
  if ((caps.min_budget ?? 0) <= Number(lead.budget ?? 0)) {
    score += 0.1;
    reasons.push(`бюджет задачи ≥ вашего минимума ${money(caps.min_budget)} (+0.10)`);
  }
  return { score: Math.min(score, 1), reasons };
}

export default function PerformerPage() {
  const tokens = useTokens();
  const theme = useTheme();
  const isSmall = useMediaQuery(theme.breakpoints.down("sm"));

  const [tab, setTab] = React.useState(0);
  const [query, setQuery] = React.useState("");
  const [industry, setIndustry] = React.useState<string>("all");
  const [sort, setSort] = React.useState<SortKey>("relevance");
  const [snack, setSnack] = React.useState<string | null>(null);

  // Шлюз отдаёт исполнителю только опубликованные заявки.
  const leadsTable = useRemote<Lead>(() => apiGet<Lead[]>("/api/v1/performer/leads", "performer"), demoLeads);
  const portfolioTable = useRemote<PortfolioCase>(() => apiGet<PortfolioCase[]>("/api/v1/performer/portfolio", "performer"), demoPortfolioCases);
  // Проекты появляются, когда заказчик назначил исполнителя из подборки.
  const projectsTable = useRemote<Pilot>(() => apiGet<Pilot[]>("/api/v1/performer/projects", "performer"), demoProjects);

  // Demo identity: this cabinet acts as perf-01 (verified, mentor_mentee capable).
  const caps: PerformerCapabilities =
    demoPerformers.find((p) => p.id === "perf-01")?.capabilities ?? { verified_cases: 0, min_budget: 0 };

  const [proposals, setProposals] = React.useState<Proposal[]>(DEMO_PROPOSALS);
  const [dialogLead, setDialogLead] = React.useState<Lead | null>(null);
  const [coverLetter, setCoverLetter] = React.useState("");
  const [cadence, setCadence] = React.useState("weekly");

  const industries = React.useMemo(() => {
    const set = new Set<string>();
    leadsTable.data.forEach((lead) => lead.industry && set.add(lead.industry));
    return Array.from(set).sort();
  }, [leadsTable.data]);

  const feed = React.useMemo(() => {
    const open = leadsTable.data.filter((lead) => ["published", "matching"].includes(lead.status));
    const filtered = open.filter((lead) => {
      if (industry !== "all" && lead.industry !== industry) return false;
      if (!query.trim()) return true;
      const hay = `${lead.title} ${lead.industry} ${lead.pain}`.toLowerCase();
      return hay.includes(query.toLowerCase());
    });
    const scored = filtered.map((lead) => ({ lead, match: relevance(lead, caps) }));
    switch (sort) {
      case "budget":
        scored.sort((a, b) => Number(b.lead.budget ?? 0) - Number(a.lead.budget ?? 0));
        break;
      case "fresh":
        scored.sort((a, b) => new Date(b.lead.created_at).getTime() - new Date(a.lead.created_at).getTime());
        break;
      default:
        scored.sort((a, b) => b.match.score - a.match.score);
    }
    return scored;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [leadsTable.data, query, industry, sort]);

  const openProposalDialog = (lead: Lead) => {
    setDialogLead(lead);
    setCoverLetter(
      `Здравствуйте! Задача «${lead.title}» близка к моему опыту: ${caps.technologies?.slice(0, 2).join(", ")}. ` +
        `Предлагаю начать с пилота на реальных задачах и довести KPI «${lead.target_kpis[0]?.name ?? "целевой"}» до факта. Готов стартовать на этой неделе.`,
    );
    setCadence("weekly");
  };

  const submitProposal = () => {
    if (!dialogLead) return;
    const proposal: Proposal = {
      id: `prop-${Date.now()}`,
      lead_id: dialogLead.id,
      owner_user_id: SEED.performerUser,
      performer_profile_id: SEED.performerProfile,
      mentor_mentee_link_id: null,
      team_composition: [{ user_id: null, full_name: "Андрей Мельников", role: "performer" }],
      curator_role: "performer",
      review_terms: { reviewer: "customer", cadence },
      cover_letter: coverLetter,
      status: "submitted",
      created_at: new Date().toISOString(),
    };
    setProposals((prev) => [proposal, ...prev]);
    // Демо-id заявок не UUID: шлюз ответит 422/404, `tryCall` проглотит это и оставит отклик локальным.
    void tryCall(() =>
      apiPost<Proposal>(
        `/api/v1/performer/leads/${proposal.lead_id}/proposals`,
        {
          team_composition: proposal.team_composition,
          curator_role: proposal.curator_role,
          review_terms: proposal.review_terms,
          cover_letter: proposal.cover_letter,
        },
        "performer",
      ),
    ).then((saved) => {
      if (!saved) return;
      // Ответ шлюза не содержит owner_user_id — сохраняем его из оптимистичной записи.
      setProposals((prev) => prev.map((item) => (item.id === proposal.id ? { ...item, ...saved, owner_user_id: item.owner_user_id } : item)));
    });
    setDialogLead(null);
    setSnack(`Отклик отправлен по задаче «${dialogLead.title}» — заказчик увидит его в шорт-листе`);
  };

  return (
    <Stack spacing={2.5}>
      <Box sx={{ borderBottom: 1, borderColor: "divider" }}>
        <Tabs value={tab} onChange={(_e, v: number) => setTab(v)} variant={isSmall ? "scrollable" : "standard"} scrollButtons="auto">
          <Tab label={`Лента задач (${feed.length})`} />
          <Tab label={`Мои отклики (${proposals.length})`} />
          <Tab label={`Мои проекты (${projectsTable.data.length})`} />
          <Tab label="Портфолио" />
        </Tabs>
      </Box>

      {/* Feed tab */}
      {tab === 0 && (
        <Stack spacing={2}>
          <Stack direction={{ xs: "column", md: "row" }} spacing={1.5} sx={{ alignItems: { md: "center" } }}>
            <TextField
              size="small"
              placeholder="Поиск по задачам…"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              sx={{ maxWidth: { md: 340 }, flex: 1 }}
              slotProps={{ input: { startAdornment: <InputAdornment position="start"><SearchRoundedIcon /></InputAdornment> } }}
            />
            <ToggleButtonGroup size="small" exclusive value={industry} onChange={(_e, value: string | null) => value && setIndustry(value)} sx={{ flexWrap: "wrap" }}>
              <ToggleButton value="all" sx={{ textTransform: "none", borderRadius: "10px !important", border: "1px solid", borderColor: "divider", px: 1.5 }}>
                Все отрасли
              </ToggleButton>
              {industries.map((ind) => (
                <ToggleButton key={ind} value={ind} sx={{ textTransform: "none", borderRadius: "10px !important", border: "1px solid", borderColor: "divider", px: 1.5 }}>
                  {ind}
                </ToggleButton>
              ))}
            </ToggleButtonGroup>
            <TextField select size="small" value={sort} onChange={(e) => setSort(e.target.value as SortKey)} sx={{ minWidth: 170 }}>
              {SORTS.map((s) => (
                <MenuItem key={s.key} value={s.key}>
                  {s.label}
                </MenuItem>
              ))}
            </TextField>
          </Stack>

          {feed.length === 0 ? (
            <Card variant="outlined">
              <CardContent sx={{ py: 4, textAlign: "center" }}>
                <Typography color="text.secondary">Под фильтры ничего не подошло. Сбросьте отрасль или запрос.</Typography>
              </CardContent>
            </Card>
          ) : (
            <Stack spacing={2}>
              {feed.map(({ lead, match }) => (
                <Box key={lead.id} sx={{ display: "grid", gap: 2, gridTemplateColumns: { xs: "1fr", lg: "2fr 1fr" }, alignItems: "stretch" }}>
                  <LeadCard
                    lead={lead}
                    action={
                      <Button size="small" variant="contained" startIcon={<SendRoundedIcon />} onClick={() => openProposalDialog(lead)}>
                        Откликнуться
                      </Button>
                    }
                  />
                  <Card
                    variant="outlined"
                    sx={{ bgcolor: match.score >= 0.6 ? tonal(tokens.success, 0.08) : tokens.surface }}
                  >
                    <CardContent sx={{ p: 2.5 }}>
                      <Stack direction="row" spacing={1} sx={{alignItems: "center",  mb: 1 }}>
                        <Tooltip title="Как посчитана релевантность (веса движка подбора)">
                          <Chip
                            label={`${Math.round(match.score * 100)}% fit`}
                            sx={{
                              fontWeight: 700,
                              borderRadius: "10px",
                              bgcolor: tonal(match.score >= 0.6 ? tokens.success : tokens.warning, 0.16),
                              color: match.score >= 0.6 ? tokens.success : tokens.warning,
                            }}
                          />
                        </Tooltip>
                        <Typography variant="caption" color="text.secondary">
                          рекомендация для вашего профиля
                        </Typography>
                      </Stack>
                      <Stack spacing={0.5}>
                        {match.reasons.slice(0, 3).map((reason) => (
                          <Typography key={reason} variant="caption" color="text.secondary" sx={{ display: "block" }}>
                            • {reason}
                          </Typography>
                        ))}
                      </Stack>
                    </CardContent>
                  </Card>
                </Box>
              ))}
            </Stack>
          )}
        </Stack>
      )}

      {/* Proposals tab */}
      {tab === 1 && (
        <Stack spacing={2}>
          <SectionHeader title="Мои отклики" subtitle="Статусы обновляет заказчик после просмотра подборки" />
          {proposals.length === 0 ? (
            <Card variant="outlined">
              <CardContent sx={{ py: 4, textAlign: "center" }}>
                <Typography color="text.secondary">Откликов пока нет — выберите задачу в ленте.</Typography>
              </CardContent>
            </Card>
          ) : (
            proposals.map((proposal) => {
              const lead = leadsTable.data.find((l) => l.id === proposal.lead_id);
              const meta = statusMeta(PROPOSAL_STATUS, proposal.status);
              return (
                <Card key={proposal.id} variant="outlined">
                  <CardContent sx={{ p: 2.5 }}>
                    <Stack direction={{ xs: "column", sm: "row" }} spacing={1.5} sx={{ alignItems: { sm: "center" } }}>
                      <Box sx={{ flex: 1, minWidth: 0 }}>
                        <Typography variant="subtitle1" sx={{ fontWeight: 700 }}>
                          {lead?.title ?? `Задача ${proposal.lead_id}`}
                        </Typography>
                        <Typography variant="caption" color="text.secondary">
                          отправлен {dateTime(proposal.created_at)} · команда: {proposal.team_composition.map((t) => t.full_name).join(", ")}
                        </Typography>
                        {proposal.cover_letter && (
                          <Typography variant="body2" color="text.secondary" sx={{ mt: 0.75, display: "-webkit-box", WebkitLineClamp: 2, WebkitBoxOrient: "vertical", overflow: "hidden" }}>
                            {proposal.cover_letter}
                          </Typography>
                        )}
                      </Box>
                      <Stack direction="row" spacing={1} sx={{ alignItems: "center" }}>
                        <ToneChip tone={meta.tone} label={meta.label} />
                        {lead && <Chip size="small" variant="outlined" label={money(lead.budget)} sx={{ borderRadius: "10px" }} />}
                      </Stack>
                    </Stack>
                  </CardContent>
                </Card>
              );
            })
          )}
        </Stack>
      )}

      {/* Projects tab: пилоты, где заказчик назначил исполнителем вас */}
      {tab === 2 && (
        <Stack spacing={2}>
          <SectionHeader
            title="Мои проекты"
            subtitle="Заявки, по которым заказчик назначил вас исполнителем: этапы, транши и эскроу"
          />
          {projectsTable.data.length === 0 ? (
            <Card variant="outlined">
              <CardContent sx={{ py: 4, textAlign: "center" }}>
                <Typography color="text.secondary">
                  Пока нет назначений. Откликайтесь на задачи в ленте — заказчик может назначить вас из подборки.
                </Typography>
              </CardContent>
            </Card>
          ) : (
            <Box sx={{ display: "grid", gap: 2, gridTemplateColumns: { xs: "1fr", lg: "1fr 1fr" } }}>
              {projectsTable.data.map((pilot) => (
                <ProjectCard key={pilot.id} pilot={pilot} />
              ))}
            </Box>
          )}
        </Stack>
      )}

      {/* Portfolio tab */}
      {tab === 3 && (
        <Stack spacing={2}>
          <SectionHeader title="Портфолио" subtitle="Кейсы с подтверждёнными заказчиком KPI — они поднимают вас в подборке" />
          <Box sx={{ display: "grid", gap: 2, gridTemplateColumns: { xs: "1fr", md: "1fr 1fr" } }}>
            {portfolioTable.data.map((item) => (
              <Card key={item.id} variant="outlined">
                <CardContent sx={{ p: 2.5 }}>
                  <Stack direction="row" spacing={1} sx={{alignItems: "center",  mb: 1.25, flexWrap: "wrap", gap: 0.75 }}>
                    <Chip size="small" icon={<VerifiedRoundedIcon />} label={item.industry} sx={{ bgcolor: tonal(tokens.info, 0.12), color: tokens.info, fontWeight: 600 }} />
                    <Chip size="small" icon={<WorkspacePremiumRoundedIcon />} label="KPI подтверждены" sx={{ bgcolor: tonal(tokens.success, 0.13), color: tokens.success, fontWeight: 600 }} />
                    <Box sx={{ flex: 1 }} />
                    <Typography variant="caption" color="text.secondary">
                      {relativeTime(item.confirmed_at ?? item.created_at)}
                    </Typography>
                  </Stack>
                  <Typography variant="subtitle2" sx={{ fontWeight: 700, mb: 1 }}>
                    {item.task}
                  </Typography>
                  <Divider sx={{ mb: 1 }} />
                  <Stack spacing={0.75}>
                    {item.plan_kpis.map((kpi, idx) => {
                      const actual = item.actual_kpis[idx] ?? kpi;
                      return (
                        <Stack key={kpi.code} direction="row" spacing={1} sx={{ alignItems: "center" }}>
                          <Typography variant="caption" sx={{ flex: 1, color: "text.secondary" }}>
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
          </Box>
        </Stack>
      )}

      {/* Proposal dialog */}
      <Dialog open={dialogLead !== null} onClose={() => setDialogLead(null)} fullWidth maxWidth="sm" fullScreen={isSmall}>
        <DialogTitle sx={{ fontWeight: 700 }}>Отклик на задачу</DialogTitle>
        <DialogContent sx={{ display: "flex", flexDirection: "column", gap: 2, pt: "8px !important" }}>
          {dialogLead && (
            <>
              <Box sx={{ p: 1.75, borderRadius: 3, bgcolor: tokens.surfaceContainer }}>
                <Typography variant="subtitle2" sx={{ fontWeight: 700 }}>
                  {dialogLead.title}
                </Typography>
                <Typography variant="caption" color="text.secondary">
                  {dialogLead.industry} · бюджет {money(dialogLead.budget)} · KPI: {dialogLead.target_kpis.map((k) => k.name).join(", ")}
                </Typography>
              </Box>

              <TextField
                label="Сопроводительное письмо"
                multiline
                minRows={4}
                value={coverLetter}
                onChange={(e) => setCoverLetter(e.target.value)}
                helperText="Расскажите, как именно решите задачу и какой первый шаг предложите"
              />

              <TextField select label="Формат ревью" value={cadence} onChange={(e) => setCadence(e.target.value)} helperText="Как часто сверяться с заказчиком в пилоте">
                {REVIEW_CADENCES.map((c) => (
                  <MenuItem key={c.value} value={c.value}>
                    {c.label}
                  </MenuItem>
                ))}
              </TextField>

              <Stack direction="row" spacing={1} sx={{ alignItems: "center" }}>
                <GroupRoundedIcon fontSize="small" sx={{ color: "text.secondary" }} />
                <Typography variant="caption" color="text.secondary">
                  Команда: Андрей Мельников (исполнитель) · наставник подключается на Stage 1 при формате «Наставник + Стажёр»
                </Typography>
              </Stack>

              <Alert severity="success" variant="outlined" sx={{ borderRadius: 3 }}>
                После отклика задача появится в шорт-листе заказчика. Деньги резервируются только после выбора исполнителя.
              </Alert>
            </>
          )}
        </DialogContent>
        <DialogActions sx={{ px: 3, pb: 2 }}>
          <Button onClick={() => setDialogLead(null)}>Отмена</Button>
          <Button variant="contained" startIcon={<SendRoundedIcon />} onClick={submitProposal} disabled={!coverLetter.trim()}>
            Отправить отклик
          </Button>
        </DialogActions>
      </Dialog>

      <Snackbar open={snack !== null} autoHideDuration={4000} onClose={() => setSnack(null)} message={snack ?? ""} anchorOrigin={{ vertical: "bottom", horizontal: "center" }} />
    </Stack>
  );
}

/** Seeded demo proposals so the "Мои отклики" tab is alive before any real submission. */
const DEMO_PROPOSALS: Proposal[] = [
  {
    id: "prop-demo-1",
    lead_id: "lead-02",
    owner_user_id: SEED.performerUser,
    performer_profile_id: SEED.performerProfile,
    mentor_mentee_link_id: null,
    team_composition: [{ user_id: null, full_name: "Андрей Мельников", role: "performer" }],
    curator_role: "performer",
    review_terms: { reviewer: "customer", cadence: "weekly" },
    cover_letter: "Классификация обращений — мой основной профиль: соберу разметку, обучу catboost-классификатор и подключу человека на спорных кейсах.",
    status: "shortlisted",
    created_at: new Date(Date.now() - 3 * 86_400_000).toISOString(),
  },
  {
    id: "prop-demo-2",
    lead_id: "lead-01",
    owner_user_id: SEED.performerUser,
    performer_profile_id: SEED.performerProfile,
    mentor_mentee_link_id: null,
    team_composition: [{ user_id: null, full_name: "Андрей Мельников", role: "performer" }],
    curator_role: "performer",
    review_terms: { reviewer: "customer", cadence: "biweekly" },
    cover_letter: "Агент КП: уже делал похожий проект в оптовой торговле — сократил подготовку с 45 до 18 минут за 6 недель.",
    status: "submitted",
    created_at: new Date(Date.now() - 6 * 86_400_000).toISOString(),
  },
];
/** Карточка назначенного проекта: статус пилота, прогресс траншей и этапы дорожной карты. */
function ProjectCard({ pilot }: { pilot: Pilot }) {
  const tokens = useTokens();
  const meta = statusMeta(PILOT_STATUS, pilot.status);
  const milestones = pilot.milestones ?? [];
  const released = milestones.filter((m) => m.status === "released").length;
  const progress = milestones.length > 0 ? (released / milestones.length) * 100 : 0;
  const held = Number(pilot.escrow?.balance_held ?? 0);

  return (
    <Card variant="outlined">
      <CardContent sx={{ p: 2.5 }}>
        <Stack direction="row" spacing={1} sx={{ alignItems: "center", flexWrap: "wrap", gap: 0.75, mb: 1 }}>
          <ToneChip tone={meta.tone} label={meta.label} />
          {pilot.industry && <Chip size="small" variant="outlined" label={pilot.industry} sx={{ borderRadius: "10px" }} />}
          <Box sx={{ flex: 1 }} />
          <Typography variant="caption" color="text.secondary">
            назначен {relativeTime(pilot.created_at)}
          </Typography>
        </Stack>

        <Typography variant="subtitle1" sx={{ fontWeight: 700, lineHeight: 1.3 }}>
          {pilot.lead_title ?? `Задача ${pilot.lead_id}`}
        </Typography>
        <Typography variant="caption" color="text.secondary">
          бюджет {money(pilot.budget)} · в эскроу {money(held)} · траншей закрыто {released} из {milestones.length}
        </Typography>

        <LinearProgress
          variant="determinate"
          value={progress}
          aria-label={`Прогресс по траншам проекта ${pilot.lead_title ?? pilot.lead_id}`}
          sx={{ mt: 1.5, mb: 1.5 }}
        />

        <Stack spacing={1}>
          {milestones.map((milestone) => {
            const milestoneMeta = statusMeta(MILESTONE_STATUS, milestone.status);
            const isReleased = milestone.status === "released";
            return (
              <Stack key={milestone.id} direction="row" spacing={1} sx={{ alignItems: "center" }}>
                <Box
                  sx={{
                    width: 24,
                    height: 24,
                    borderRadius: "50%",
                    display: "grid",
                    placeItems: "center",
                    fontSize: 12,
                    fontWeight: 700,
                    flexShrink: 0,
                    bgcolor: isReleased ? tonal(tokens.success, 0.18) : tokens.surfaceContainerHigh,
                    color: isReleased ? tokens.success : tokens.textSecondary,
                  }}
                >
                  {milestone.seq}
                </Box>
                <Typography variant="body2" sx={{ flex: 1, minWidth: 0 }}>
                  {milestone.name}
                </Typography>
                <Typography variant="caption" color="text.secondary">
                  {money(milestone.tranche_amount)}
                </Typography>
                <ToneChip tone={milestoneMeta.tone} label={milestoneMeta.label} />
              </Stack>
            );
          })}
          {milestones.length === 0 && (
            <Typography variant="body2" color="text.secondary">
              Дорожная карта ещё формируется — этапы появятся после старта пилота.
            </Typography>
          )}
        </Stack>
      </CardContent>
    </Card>
  );
}
