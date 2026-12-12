import { createTheme, alpha, useTheme, type Theme, type PaletteMode } from "@mui/material/styles";

/**
 * Material Design 3 inspired design tokens.
 * Surfaces use tonal containers instead of heavy shadows, buttons/chips are pill shaped,
 * typography follows the MD3 scale (display / headline / title / body / label).
 */
export const brandColors = {
  light: {
    primary: "#4f46e5",
    primaryContainer: "#e0e7ff",
    onPrimaryContainer: "#1e1b4b",
    secondary: "#0f766e",
    secondaryContainer: "#ccfbf1",
    tertiary: "#92400e",
    tertiaryContainer: "#fef3c7",
    error: "#b91c1c",
    errorContainer: "#fee2e2",
    success: "#166534",
    successContainer: "#dcfce7",
    warning: "#92400e",
    warningContainer: "#fef3c7",
    info: "#075985",
    infoContainer: "#e0f2fe",
    background: "#f6f7fb",
    surface: "#ffffff",
    surfaceContainer: "#eef1f7",
    surfaceContainerHigh: "#e4e8f1",
    outline: "#c9d1e0",
    outlineVariant: "#e2e8f0",
    textPrimary: "#0f172a",
    textSecondary: "#4b5563",
  },
  dark: {
    primary: "#a5b4fc",
    primaryContainer: "#312e81",
    onPrimaryContainer: "#e0e7ff",
    secondary: "#5eead4",
    secondaryContainer: "#115e59",
    tertiary: "#fcd34d",
    tertiaryContainer: "#78350f",
    error: "#fca5a5",
    errorContainer: "#7f1d1d",
    success: "#86efac",
    successContainer: "#14532d",
    warning: "#fcd34d",
    warningContainer: "#78350f",
    info: "#7dd3fc",
    infoContainer: "#0c4a6e",
    background: "#0b1120",
    surface: "#111827",
    surfaceContainer: "#1b2434",
    surfaceContainerHigh: "#243044",
    outline: "#334155",
    outlineVariant: "#243044",
    textPrimary: "#e5e7eb",
    textSecondary: "#9ca3af",
  },
} as const;

/** Token map shape shared by both color schemes (literal types widen to string). */
export interface BrandTokens {
  primary: string;
  primaryContainer: string;
  onPrimaryContainer: string;
  secondary: string;
  secondaryContainer: string;
  tertiary: string;
  tertiaryContainer: string;
  error: string;
  errorContainer: string;
  success: string;
  successContainer: string;
  warning: string;
  warningContainer: string;
  info: string;
  infoContainer: string;
  background: string;
  surface: string;
  surfaceContainer: string;
  surfaceContainerHigh: string;
  outline: string;
  outlineVariant: string;
  textPrimary: string;
  textSecondary: string;
}

const fontFamily =
  '"Inter", "Roboto", -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif';

export function createAppTheme(mode: PaletteMode): Theme {
  const t = brandColors[mode];
  /** Ink that stays readable on every filled accent colour of this mode. */
  const onSolid = mode === "light" ? "#ffffff" : "#0b1120";

  return createTheme({
    palette: {
      mode,
      // Filled surfaces always carry an explicit on-color: light mode uses white on the
      // (darkened) accents, dark mode uses the near-black background ink on light accents.
      primary: { main: t.primary, contrastText: onSolid },
      secondary: { main: t.secondary, contrastText: onSolid },
      success: { main: t.success, contrastText: onSolid },
      warning: { main: t.warning, contrastText: onSolid },
      error: { main: t.error, contrastText: onSolid },
      info: { main: t.info, contrastText: onSolid },
      background: { default: t.background, paper: t.surface },
      text: { primary: t.textPrimary, secondary: t.textSecondary },
      divider: t.outlineVariant,
    },
    shape: { borderRadius: 16 },
    typography: {
      fontFamily,
      h1: { fontSize: 34, fontWeight: 700, lineHeight: 1.25, letterSpacing: "-0.02em" },
      h2: { fontSize: 28, fontWeight: 700, lineHeight: 1.3, letterSpacing: "-0.01em" },
      h3: { fontSize: 23, fontWeight: 650, lineHeight: 1.35 },
      h4: { fontSize: 20, fontWeight: 650, lineHeight: 1.4 },
      h5: { fontSize: 18, fontWeight: 600, lineHeight: 1.45 },
      h6: { fontSize: 15.5, fontWeight: 600, lineHeight: 1.5 },
      subtitle1: { fontSize: 16.5, fontWeight: 500 },
      subtitle2: { fontSize: 15, fontWeight: 600, letterSpacing: "0.01em" },
      body1: { fontSize: 15.5, lineHeight: 1.62 },
      body2: { fontSize: 14.5, lineHeight: 1.62 },
      caption: { fontSize: 13.5, lineHeight: 1.5 },
      button: { textTransform: "none", fontWeight: 600, fontSize: 15 },
      overline: { textTransform: "none", fontWeight: 600, fontSize: 12.5, letterSpacing: "0.06em" },
    },
    spacing: 8,
    components: {
      MuiCssBaseline: {
        styleOverrides: {
          body: { backgroundColor: t.background, WebkitFontSmoothing: "antialiased" },
          "*::-webkit-scrollbar": { width: 10, height: 10 },
          "*::-webkit-scrollbar-thumb": {
            backgroundColor: alpha(t.textSecondary, 0.3),
            borderRadius: 8,
          },
        },
      },
      MuiPaper: {
        defaultProps: { elevation: 0 },
        styleOverrides: {
          outlined: { borderColor: t.outlineVariant },
        },
      },
      MuiCard: {
        defaultProps: { variant: "outlined" },
        styleOverrides: {
          root: {
            borderRadius: 20,
            borderColor: t.outlineVariant,
            backgroundColor: t.surface,
            boxShadow: "none",
            transition: "box-shadow .18s ease, transform .18s ease, border-color .18s ease",
          },
        },
      },
      MuiCardHeader: {
        styleOverrides: { root: { padding: "16px 20px 8px" }, title: { fontSize: 17, fontWeight: 650 } },
      },
      MuiCardContent: { styleOverrides: { root: { padding: 20, "&:last-child": { paddingBottom: 20 } } } },
      MuiCardActions: { styleOverrides: { root: { padding: "8px 16px 16px", gap: 8 } } },
      MuiButton: {
        defaultProps: { disableElevation: true },
        styleOverrides: {
          root: {
            borderRadius: 999,
            paddingHorizontal: 18,
            minHeight: 40,
            // MUI's default disabled label (26% alpha) is barely legible; keep it muted but readable.
            "&.Mui-disabled": { color: alpha(t.textPrimary, 0.45) },
          },
          sizeSmall: { minHeight: 32, paddingHorizontal: 14 },
          outlined: { borderColor: alpha(t.primary, mode === "light" ? 0.7 : 0.5), "&:hover": { borderColor: t.primary } },
          text: { fontWeight: 600 },
        },
      },
      MuiIconButton: { styleOverrides: { root: { borderRadius: 999 } } },
      MuiChip: {
        styleOverrides: {
          root: { borderRadius: 10, fontWeight: 600, fontSize: 13.5, height: 30 },
          sizeSmall: { height: 26, fontSize: 12.5 },
          outlined: { borderWidth: 1 },
        },
      },
      MuiTextField: {
        defaultProps: { size: "small" },
        styleOverrides: {
          root: {
            "& .MuiOutlinedInput-root": { borderRadius: 14, backgroundColor: alpha(t.surface, 0.6) },
            "& .MuiInputBase-input": { fontSize: 15 },
          },
        },
      },
      MuiOutlinedInput: {
        styleOverrides: {
          notchedOutline: { borderColor: alpha(t.textSecondary, mode === "light" ? 0.65 : 0.55) },
        },
      },
      MuiMenuItem: { styleOverrides: { root: { fontSize: 15 } } },
      MuiDialog: {
        styleOverrides: {
          paper: { borderRadius: 24 },
        },
      },
      MuiAppBar: {
        styleOverrides: { root: { backgroundColor: alpha(t.surface, 0.9), color: t.textPrimary, boxShadow: "none", backdropFilter: "blur(12px)" } },
      },
      MuiToolbar: { defaultProps: { variant: "regular" } },
      MuiTabs: {
        styleOverrides: {
          root: { minHeight: 44, borderBottom: `1px solid ${t.outlineVariant}` },
          indicator: { height: 3, borderRadius: 3 },
        },
      },
      MuiTab: {
        styleOverrides: { root: { textTransform: "none", fontWeight: 600, fontSize: 15, minHeight: 46 } },
      },
      MuiTableCell: {
        styleOverrides: { root: { borderBottom: `1px solid ${t.outlineVariant}`, fontSize: 14.5 } },
      },
      MuiListItemButton: { styleOverrides: { root: { borderRadius: 12 } } },
      MuiAlert: { styleOverrides: { root: { borderRadius: 14 } } },
      MuiSkeleton: { styleOverrides: { root: { borderRadius: 12 } } },
      MuiLinearProgress: { styleOverrides: { root: { borderRadius: 999, height: 8, backgroundColor: alpha(t.primary, 0.14) } } },
      MuiTooltip: { styleOverrides: { tooltip: { borderRadius: 8, fontSize: 13.5 } } },
      MuiBottomNavigation: {
        styleOverrides: { root: { borderTop: `1px solid ${t.outlineVariant}`, backgroundColor: t.surface } },
      },
    },
  });
}

/** Design tokens for the active color scheme (containers, outlines, text). */
export function useTokens(): BrandTokens {
  const theme = useTheme();
  return brandColors[theme.palette.mode];
}

/** Relative luminance (WCAG 2.x) of a #rrggbb colour. */
function luminance(hex: string): number {
  const channels = [1, 3, 5].map((offset) => parseInt(hex.slice(offset, offset + 2), 16) / 255);
  const [r, g, b] = channels.map((c) => (c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4));
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

/**
 * Readable ink for an arbitrary background colour: near-black on light surfaces,
 * white on dark ones. Use it for icons/labels painted on top of gradients or
 * accent-coloured fills (avatar badge, milestone rail, hero chips…).
 */
export function contrastOn(background: string): string {
  const dark = "#0b1120";
  const light = "#ffffff";
  const ratio = (fg: string) => {
    const [hi, lo] = [luminance(fg), luminance(background)].sort((a, b) => b - a);
    return (hi + 0.05) / (lo + 0.05);
  };
  return ratio(dark) >= ratio(light) ? dark : light;
}

/** Tonal container helper: soft tinted background for a semantic palette color. */
export function tonal(color: string, opacity = 0.12): string {
  return alpha(color, opacity);
}