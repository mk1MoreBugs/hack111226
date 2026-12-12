"use client";

import { Box, Card, CardContent, Stack, Typography } from "@mui/material";
import SavingsRoundedIcon from "@mui/icons-material/SavingsRounded";
import CheckCircleRoundedIcon from "@mui/icons-material/CheckCircleRounded";
import AssignmentTurnedInRoundedIcon from "@mui/icons-material/AssignmentTurnedInRounded";
import { SectionHeader } from "@/components/market";
import { BudgetStatCard } from "@/components/customer/BudgetStatCard";
import { ImplementationCard } from "@/components/customer/ImplementationCard";
import { compactMoney } from "@/lib/format";
import type { MilestoneTotals } from "@/lib/implementations";
import { useTokens } from "@/lib/theme";
import type { Milestone, Pilot } from "@/lib/types";

/** Вкладка «Внедрения»: бюджет внедрений, выплаты по KPI и карточки проектов. */
export function ImplementationsPanel({
  implementations,
  milestonesFor,
  totals,
  budgetTotal,
  onOpen,
}: {
  implementations: Pilot[];
  milestonesFor: (pilotId: string | null | undefined) => Milestone[];
  totals: MilestoneTotals;
  budgetTotal: number;
  onOpen: (pilot: Pilot) => void;
}) {
  const tokens = useTokens();

  if (implementations.length === 0) {
    return (
      <Card variant="outlined">
        <CardContent sx={{ py: 4, textAlign: "center" }}>
          <Typography color="text.secondary">
            Внедрений пока нет. Опубликуйте задачу и выберите исполнителя из подборки.
          </Typography>
        </CardContent>
      </Card>
    );
  }

  return (
    <Stack spacing={2.5}>
      <SectionHeader title="Бюджет внедрения" subtitle="Суммы по внедрениям и выплаты после приёмки KPI на этапах" />

      <Box sx={{ display: "grid", gap: 2, gridTemplateColumns: { xs: "1fr", sm: "repeat(3, 1fr)" } }}>
        <BudgetStatCard
          icon={<SavingsRoundedIcon />}
          label="Бюджет внедрений"
          value={compactMoney(budgetTotal)}
          tone={tokens.primary}
        />
        <BudgetStatCard
          icon={<CheckCircleRoundedIcon />}
          label="Выплачено по KPI"
          value={compactMoney(totals.releasedAmount)}
          tone={tokens.success}
        />
        <BudgetStatCard
          icon={<AssignmentTurnedInRoundedIcon />}
          label="Траншей закрыто"
          value={`${totals.releasedCount} из ${totals.count}`}
          tone={tokens.info}
        />
      </Box>

      <Box
        sx={{
          display: "grid",
          gap: 2,
          gridTemplateColumns: { xs: "1fr", md: "1fr 1fr", xl: "repeat(3, 1fr)" },
        }}
      >
        {implementations.map((pilot) => (
          <ImplementationCard
            key={pilot.id}
            pilot={pilot}
            milestones={milestonesFor(pilot.id)}
            onOpen={() => onOpen(pilot)}
          />
        ))}
      </Box>
    </Stack>
  );
}
