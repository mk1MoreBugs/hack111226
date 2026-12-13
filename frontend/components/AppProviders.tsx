"use client";

import * as React from "react";
import { CssBaseline, ThemeProvider } from "@mui/material";
import AppShell from "./AppShell";
import AiDiagnosticsDialog from "./AiDiagnosticsDialog";
import { MatchingDialog } from "./MatchingDialog";
import { ColorModeProvider, useColorMode } from "./ColorModeContext";
import { createAppTheme } from "@/lib/theme";
import { EV_OPEN_DIAGNOSTICS, EV_OPEN_MATCHING, emitPilotAssigned, onEvent } from "@/lib/events";
import type { Lead } from "@/lib/types";

/** Renders the shell with the global AI-diagnostics and matching dialogs opened via the event bus. */
function ShellWithDiagnostics({ children }: { children: React.ReactNode }) {
  const [diagnosticsOpen, setDiagnosticsOpen] = React.useState(false);
  const [matchingLead, setMatchingLead] = React.useState<Lead | null>(null);

  React.useEffect(
    () =>
      onEvent(EV_OPEN_DIAGNOSTICS, () => {
        setDiagnosticsOpen(true);
      }),
    [],
  );

  // Диагностика публикует заявку и просит сразу показать подбор — работаем поверх любого кабинета.
  React.useEffect(
    () =>
      onEvent(EV_OPEN_MATCHING, (event) => {
        const detail = (event as CustomEvent<{ lead: Lead }>).detail;
        if (detail?.lead) setMatchingLead(detail.lead);
      }),
    [],
  );

  return (
    <>
      <AppShell>{children}</AppShell>
      {diagnosticsOpen && <AiDiagnosticsDialog open onClose={() => setDiagnosticsOpen(false)} />}
      {matchingLead && (
        <MatchingDialog
          lead={matchingLead}
          onAssigned={(pilot) => {
            emitPilotAssigned(pilot, { ...matchingLead, status: "awarded" });
            setMatchingLead(null);
          }}
          onClose={() => setMatchingLead(null)}
        />
      )}
    </>
  );
}

function ThemedRoot({ children }: { children: React.ReactNode }) {
  const { mode } = useColorMode();
  const theme = React.useMemo(() => createAppTheme(mode), [mode]);
  return (
    <ThemeProvider theme={theme}>
      <CssBaseline enableColorScheme />
      <ShellWithDiagnostics>{children}</ShellWithDiagnostics>
    </ThemeProvider>
  );
}

export default function AppProviders({
  initialMode,
  children,
}: {
  /** Схема, отрисованная сервером (cookie), — стартовое значение для гидратации. */
  initialMode: "light" | "dark";
  children: React.ReactNode;
}) {
  return (
    <ColorModeProvider initialMode={initialMode}>
      <ThemedRoot>{children}</ThemedRoot>
    </ColorModeProvider>
  );
}