"use client";

import * as React from "react";
import { CssBaseline, ThemeProvider } from "@mui/material";
import AppShell from "./AppShell";
import AiDiagnosticsDialog from "./AiDiagnosticsDialog";
import { ColorModeProvider, useColorMode } from "./ColorModeContext";
import { createAppTheme } from "@/lib/theme";
import { EV_OPEN_DIAGNOSTICS, onEvent } from "@/lib/events";

/** Renders the shell with the global AI-diagnostics dialog opened via the event bus. */
function ShellWithDiagnostics({ children }: { children: React.ReactNode }) {
  const [diagnosticsOpen, setDiagnosticsOpen] = React.useState(false);

  React.useEffect(
    () =>
      onEvent(EV_OPEN_DIAGNOSTICS, () => {
        setDiagnosticsOpen(true);
      }),
    [],
  );

  return (
    <AppShell onOpenDiagnostics={() => setDiagnosticsOpen(true)}>
      {children}
      {diagnosticsOpen && <AiDiagnosticsDialog open onClose={() => setDiagnosticsOpen(false)} />}
    </AppShell>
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

export default function AppProviders({ children }: { children: React.ReactNode }) {
  return (
    <ColorModeProvider>
      <ThemedRoot>{children}</ThemedRoot>
    </ColorModeProvider>
  );
}