/**
 * Цветовая схема: единственное место, где живёт «источник правды» о теме.
 *
 * Тема выбирается на клиенте (localStorage) и дублируется в cookie, чтобы сервер
 * отрисовал ту же схему, что увидит браузер. Иначе первый рендер на сервере всегда
 * светлый, а hydrate — тёмный: React считает это рассинхроном атрибутов и НЕ правит
 * className'ы (см. «will not be patched up» в консоли). Компоненты навсегда остаются
 * со светлыми стилями при тёмном фоне — это и был «неконтрастный текст» на первом заходе.
 */

export type ColorMode = "light" | "dark";

/** Ключ в localStorage — прежнее значение, чтобы настройки пользователей не потерялись. */
export const COLOR_MODE_STORAGE_KEY = "ai-funnel-color-mode";

/** Тот же ключ в cookie: сервер читает его в app/layout.tsx до отдачи HTML. */
export const COLOR_MODE_COOKIE = "ai-funnel-color-mode";

const COOKIE_MAX_AGE = 60 * 60 * 24 * 365;

/** Атрибут на <html> для «предгидрационных» правил из app/globals.css. */
export const COLOR_MODE_ATTRIBUTE = "data-theme";

export function parseColorMode(value: string | null | undefined): ColorMode | null {
  return value === "light" || value === "dark" ? value : null;
}

/** Выбор пользователя из localStorage (может быть недоступен — приватный режим, запрет cookies). */
export function readStoredMode(): ColorMode | null {
  try {
    return parseColorMode(window.localStorage.getItem(COLOR_MODE_STORAGE_KEY));
  } catch {
    return null;
  }
}

/** Выбор пользователя из cookie — то же значение, что видел SSR. */
export function readCookieMode(): ColorMode | null {
  try {
    const match = document.cookie.match(/(?:^|;\s*)ai-funnel-color-mode=(light|dark)/);
    return parseColorMode(match?.[1]);
  } catch {
    return null;
  }
}

/** Системная настройка (prefers-color-scheme), светлая по умолчанию. */
export function readSystemMode(): ColorMode {
  try {
    return window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
  } catch {
    return "light";
  }
}

/** Запомнить выбор: localStorage — для клиента, cookie — для сервера. */
export function persistMode(mode: ColorMode): void {
  try {
    window.localStorage.setItem(COLOR_MODE_STORAGE_KEY, mode);
  } catch {
    // storage может быть недоступен — тема продолжит работать в памяти
  }
  try {
    document.cookie = `${COLOR_MODE_COOKIE}=${mode}; path=/; max-age=${COOKIE_MAX_AGE}; SameSite=Lax`;
  } catch {
    // cookie может быть запрещён — тогда следующий SSR отрисует светлую тему
  }
}

/** Синхронизировать атрибут на <html> до/после гидратации (предгидрационные правила CSS). */
export function applyHtmlMode(mode: ColorMode): void {
  document.documentElement.setAttribute(COLOR_MODE_ATTRIBUTE, mode);
}

/**
 * Блокирующий скрипт в начале <body>: выставляет data-theme до первой отрисовки,
 * чтобы не было вспышки чужой темы, и запоминает тему в cookie для следующих SSR.
 */
export const COLOR_MODE_BOOT_SCRIPT = `(function(){try{
var m=null;
var c=document.cookie.match(/(?:^|;\\s*)${COLOR_MODE_COOKIE}=(light|dark)/);
if(c)m=c[1];
if(!m){var s=localStorage.getItem('${COLOR_MODE_STORAGE_KEY}');if(s==='light'||s==='dark')m=s;}
if(!m){m=window.matchMedia('(prefers-color-scheme: dark)').matches?'dark':'light';}
document.documentElement.setAttribute('${COLOR_MODE_ATTRIBUTE}',m);
if(!c){document.cookie='${COLOR_MODE_COOKIE}='+m+'; path=/; max-age=${COOKIE_MAX_AGE}; SameSite=Lax';}
}catch(e){}})();`;
