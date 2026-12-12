"use client";

import * as React from "react";
import { Alert, Box, Card, CardContent, Snackbar, Stack, Typography } from "@mui/material";
import GavelRoundedIcon from "@mui/icons-material/GavelRounded";
import InsightsRoundedIcon from "@mui/icons-material/InsightsRounded";
import PaidRoundedIcon from "@mui/icons-material/PaidRounded";
import PublishRoundedIcon from "@mui/icons-material/PublishRounded";
import { AuditPanel } from "@/components/operator/AuditPanel";
import { DisputesPanel, isOpenDispute } from "@/components/operator/DisputesPanel";
import { FunnelPanel } from "@/components/operator/FunnelPanel";
import { useActorNames, useOperatorFeed } from "@/components/operator/operatorData";
import { apiGet } from "@/lib/api";
import { demoDisputes, demoLeads, demoPilots } from "@/lib/demoData";
import { tonal, useTokens } from "@/lib/theme";
import { scalePx } from "@/lib/layout";
import { useRemote } from "@/lib/useRemote";
import type { Dispute, Lead, Pilot } from "@/lib/types";

/** Внедрения, которые ещё идут: завершённые и отменённые не требуют внимания оператора. */
const FINISHED_PILOT_STATUSES = ["completed", "cancelled"];

export default function OperatorPage() {
  const tokens = useTokens();
  const [snack, setSnack] = React.useState<string | null>(null);

  const feed = useOperatorFeed();
  const actorName = useActorNames();
  // Шлюз отдаёт все внедрения площадки: завершённые нужны для карточек споров и аудита.
  const pilots = useRemote<Pilot>(() => apiGet<Pilot[]>("/api/v1/operator/pilots", "operator"), demoPilots);
  const leads = useRemote<Lead>(() => apiGet<Lead[]>("/api/v1/operator/leads", "operator"), demoLeads);
  const disputes = useRemote<Dispute>(() => apiGet<Dispute[]>("/api/v1/operator/disputes", "operator"), demoDisputes);

  const openDisputes = disputes.data.filter(isOpenDispute);
  const activePilots = pilots.data.filter((pilot) => !FINISHED_PILOT_STATUSES.includes(pilot.status));
  const publishedLeads = leads.data.filter((lead) => lead.status !== "draft");

  // Демо-спор ссылается на демо-внедрение вне активного списка: подмешиваем фикстуру,
  // чтобы карточка спора всё равно показывала исполнителя и бюджет.
  const pilotById = React.useMemo(() => {
    const map = new Map(pilots.data.map((pilot) => [pilot.id, pilot]));
    if (disputes.usingFallback) {
      demoPilots.forEach((pilot) => {
        if (!map.has(pilot.id)) map.set(pilot.id, pilot);
      });
    }
    return map;
  }, [pilots.data, disputes.usingFallback]);

  const offline = feed.usingFallback || disputes.usingFallback || pilots.usingFallback || leads.usingFallback;

  return (
    <Stack spacing={2.5}>
      {offline && (
        <Alert severity="info" variant="outlined" sx={{ borderRadius: 3 }}>
          Часть живых данных недоступна — соответствующие блоки показаны на синтетических фикстурах. Решения по спорам
          применяются локально и уйдут на шлюз, как только он ответит.
        </Alert>
      )}

      <Box sx={{ display: "grid", gap: 2, gridTemplateColumns: { xs: "1fr", sm: "1fr 1fr", xl: "repeat(4, 1fr)" } }}>
        <StatCard icon={<InsightsRoundedIcon />} label="Событий в журнале" value={String(feed.total)} tone={tokens.primary} />
        <StatCard icon={<PublishRoundedIcon />} label="Заявок опубликовано" value={String(publishedLeads.length)} tone={tokens.info} />
        <StatCard icon={<PaidRoundedIcon />} label="Активных внедрений" value={String(activePilots.length)} tone={tokens.success} />
        <StatCard
          icon={<GavelRoundedIcon />}
          label="Открытых споров"
          value={String(openDisputes.length)}
          tone={openDisputes.length > 0 ? tokens.error : tokens.success}
        />
      </Box>

      <FunnelPanel events={feed.events} />
      <DisputesPanel disputes={disputes} pilotById={pilotById} actorName={actorName} notify={setSnack} />
      <AuditPanel events={feed.events} total={feed.total} loading={feed.loading} actorName={actorName} />

      <Snackbar
        open={snack !== null}
        autoHideDuration={4000}
        onClose={() => setSnack(null)}
        message={snack ?? ""}
        anchorOrigin={{ vertical: "bottom", horizontal: "center" }}
      />
    </Stack>
  );
}

function StatCard({ icon, label, value, tone }: { icon: React.ReactNode; label: string; value: string; tone: string }) {
  return (
    <Card variant="outlined">
      <CardContent sx={{ p: 2.5, "&:last-child": { pb: 2.5 } }}>
        <Stack direction="row" spacing={1.5} sx={{ alignItems: "center" }}>
          <Box
            sx={{
              width: scalePx(40),
              height: scalePx(40),
              borderRadius: "16px",
              display: "grid",
              placeItems: "center",
              bgcolor: tonal(tone, 0.14),
              color: tone,
              flexShrink: 0,
            }}
          >
            {icon}
          </Box>
          <Box sx={{ minWidth: 0 }}>
            {/* Без noWrap: при крупном кегле подписи вроде «Заявок опубликовано» честно
                переносятся на вторую строку, и карточки в ряду остаются одной высоты. */}
            <Typography variant="caption" color="text.secondary" sx={{ display: "block", lineHeight: 1.35 }}>
              {label}
            </Typography>
            <Typography variant="h5" sx={{ fontWeight: 700, lineHeight: 1.2 }}>
              {value}
            </Typography>
          </Box>
        </Stack>
      </CardContent>
    </Card>
  );
}
