"use client";

import * as React from "react";
import { type PaletteMode } from "@mui/material/styles";

const STORAGE_KEY = "ai-funnel-color-mode";

interface ColorModeContextValue {
  mode: PaletteMode;
  toggleMode: () => void;
  setMode: (mode: PaletteMode) => void;
}

const ColorModeContext = React.createContext<ColorModeContextValue | null>(null);

/** Reads the persisted preference; defaults to the OS preference, then light. SSR-safe (light on server). */
function resolveInitialMode(): PaletteMode {
  if (typeof window === "undefined") return "light";
  try {
    const stored = window.localStorage.getItem(STORAGE_KEY);
    if (stored === "light" || stored === "dark") return stored;
    return window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
  } catch {
    return "light";
  }
}

export function ColorModeProvider({ children }: { children: React.ReactNode }) {
  // Lazy initializer: SSR/prerender sees "light" (no window), the client reads storage/OS once.
  const [mode, setModeState] = React.useState<PaletteMode>(() => resolveInitialMode());

  const setMode = React.useCallback((next: PaletteMode) => {
    setModeState(next);
    try {
      window.localStorage.setItem(STORAGE_KEY, next);
    } catch {
      // storage can be unavailable (private mode) — theme still works in-memory
    }
  }, []);

  const toggleMode = React.useCallback(() => {
    setMode(mode === "dark" ? "light" : "dark");
  }, [mode, setMode]);

  const value = React.useMemo<ColorModeContextValue>(() => ({ mode, toggleMode, setMode }), [mode, toggleMode, setMode]);

  return <ColorModeContext.Provider value={value}>{children}</ColorModeContext.Provider>;
}

export function useColorMode(): ColorModeContextValue {
  const ctx = React.useContext(ColorModeContext);
  if (!ctx) throw new Error("useColorMode must be used within ColorModeProvider");
  return ctx;
}