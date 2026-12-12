"use client";

import { Box, Card, CardContent, Stack, Typography } from "@mui/material";
import { tonal } from "@/lib/theme";
import { scalePx } from "@/lib/layout";

/** Компактная метрика вкладки «Внедрения»: бюджет, выплаты по KPI, закрытые транши. */
export function BudgetStatCard({
  icon,
  label,
  value,
  tone,
}: {
  icon: React.ReactNode;
  label: string;
  value: string;
  tone: string;
}) {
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
            <Typography variant="caption" color="text.secondary" sx={{ display: "block" }}>
              {label}
            </Typography>
            <Typography variant="h6" sx={{ fontWeight: 700, lineHeight: 1.2 }}>
              {value}
            </Typography>
          </Box>
        </Stack>
      </CardContent>
    </Card>
  );
}
