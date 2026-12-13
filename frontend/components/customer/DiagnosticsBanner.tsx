"use client";

import { Box, Button, Card, CardContent, Stack, Typography } from "@mui/material";
import SmartToyRoundedIcon from "@mui/icons-material/SmartToyRounded";
import { alpha } from "@mui/material/styles";
import { emitOpenDiagnostics } from "@/lib/events";
import { tonal, useTokens } from "@/lib/theme";

/** Верхний баннер кабинета: вход в AI-диагностику, которая собирает черновик ТЗ. */
export function DiagnosticsBanner() {
  const tokens = useTokens();

  return (
    <Card
      variant="outlined"
      sx={{
        background: `linear-gradient(120deg, ${tonal(tokens.primary, 0.12)}, ${tonal(tokens.secondary, 0.1)})`,
        border: `1px solid ${alpha(tokens.primary, 0.2)}`,
      }}
    >
      <CardContent sx={{ p: { xs: 2.5, sm: 3 } }}>
        <Stack direction={{ xs: "column", sm: "row" }} spacing={2} sx={{ alignItems: { sm: "center" } }}>
          <Box sx={{ flex: 1, minWidth: 0 }}>
            <Typography variant="h6" sx={{ fontWeight: 700, mb: 0.5 }}>
              Начните с AI-диагностики
            </Typography>
            <Typography variant="body2" color="text.secondary">
              10 вопросов — и у вас готовый черновик ТЗ: рекомендованные ИИ-технологии, целевые KPI и бюджет
              внедрения. Дальше задачу можно сохранить черновиком или сразу отправить исполнителям.
            </Typography>
          </Box>
          <Button
            variant="contained"
            size="large"
            startIcon={<SmartToyRoundedIcon />}
            onClick={emitOpenDiagnostics}
            sx={{ px: 3, py: 1.2, flexShrink: 0 }}
          >
            Пройти диагностику
          </Button>
        </Stack>
      </CardContent>
    </Card>
  );
}
