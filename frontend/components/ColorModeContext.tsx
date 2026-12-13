"use client";

import * as React from "react";
import { type PaletteMode } from "@mui/material/styles";
import { applyHtmlMode, persistMode, readCookieMode, readStoredMode, readSystemMode } from "@/lib/colorMode";

interface ColorModeContextValue {
  mode: PaletteMode;
  toggleMode: () => void;
  setMode: (mode: PaletteMode) => void;
}

const ColorModeContext = React.createContext<ColorModeContextValue | null>(null);

/**
 * SSR не знает ни localStorage, ни prefers-color-scheme, поэтому сервер отдаёт тему из cookie
 * (её же пишет COLOR_MODE_BOOT_SCRIPT). Гидратация начинается ровно с серверного значения,
 * и только после неё подключается реальный выбор браузера.
 *
 * Раньше тема читалась прямо в useState-инициализаторе: клиент рендерил тёмную тему поверх
 * светлого HTML, React считал атрибуты className рассинхроном и НЕ правил их («will not be
 * patched up» в консоли). Светлые стили карточек оставались в DOM на тёмном фоне — тот самый
 * неконтрастный текст, который «лечился» двойным переключением темы.
 */
function resolveClientMode(): PaletteMode {
  return readStoredMode() ?? readCookieMode() ?? readSystemMode();
}

interface ModeStore {
  mode: PaletteMode;
  listeners: Set<() => void>;
}

function createStore(fallback: PaletteMode): ModeStore {
  // На сервере window нет — берём серверную схему, чтобы HTML и первый рендер совпали.
  return { mode: typeof window === "undefined" ? fallback : resolveClientMode(), listeners: new Set() };
}

export function ColorModeProvider({
  initialMode = "light",
  children,
}: {
  /** Схема, отрисованная сервером (cookie), — стартовое значение для гидратации. */
  initialMode?: PaletteMode;
  children: React.ReactNode;
}) {
  const storeRef = React.useRef<ModeStore | null>(null);
  if (storeRef.current === null) storeRef.current = createStore(initialMode);
  const store = storeRef.current;

  const subscribe = React.useCallback(
    (onStoreChange: () => void) => {
      store.listeners.add(onStoreChange);
      return () => {
        store.listeners.delete(onStoreChange);
      };
    },
    [store],
  );
  const getSnapshot = React.useCallback(() => store.mode, [store]);
  // При гидратации React использует серверный снимок, поэтому рассинхрона с HTML нет.
  const getServerSnapshot = React.useCallback(() => initialMode, [initialMode]);

  const mode = React.useSyncExternalStore(subscribe, getSnapshot, getServerSnapshot);

  const setMode = React.useCallback(
    (next: PaletteMode) => {
      if (store.mode === next) return;
      store.mode = next;
      persistMode(next);
      applyHtmlMode(next);
      store.listeners.forEach((listener) => listener());
    },
    [store],
  );

  // Догоняем выбор, который уже сделан в браузере (первый заход без cookie, смена системной темы):
  // тему из ОС тоже запоминаем в cookie, чтобы следующий SSR отрисовал ровно её.
  React.useEffect(() => {
    persistMode(mode);
    applyHtmlMode(mode);
  }, [mode]);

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
