"use client";

import * as React from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  AppBar,
  Avatar,
  Box,
  BottomNavigation,
  BottomNavigationAction,
  Divider,
  IconButton,
  Menu,
  MenuItem,
  Stack,
  Toolbar,
  Tooltip,
  Typography,
  useMediaQuery,
} from "@mui/material";
import { alpha, useTheme } from "@mui/material/styles";
import DarkModeRoundedIcon from "@mui/icons-material/DarkModeRounded";
import LightModeRoundedIcon from "@mui/icons-material/LightModeRounded";
import InsightsRoundedIcon from "@mui/icons-material/InsightsRounded";
import StorefrontRoundedIcon from "@mui/icons-material/StorefrontRounded";
import CorporateFareRoundedIcon from "@mui/icons-material/CorporateFareRounded";
import SupportAgentRoundedIcon from "@mui/icons-material/SupportAgentRounded";
import AccountBalanceWalletRoundedIcon from "@mui/icons-material/AccountBalanceWalletRounded";
import { useColorMode } from "./ColorModeContext";
import { contrastOn, useTokens } from "@/lib/theme";

interface NavItem {
  href: string;
  label: string;
  short: string;
  icon: React.ReactNode;
  hint: string;
  persona: string;
}

const NAV_ITEMS: NavItem[] = [
  { href: "/", label: "Маркетплейс", short: "Главная", icon: <StorefrontRoundedIcon />, hint: "Каталог задач и исполнителей", persona: "Маркетплейс" },
  { href: "/customer", label: "Кабинет заказчика", short: "Заказчик", icon: <CorporateFareRoundedIcon />, hint: "Диагностика, пилоты, эскроу", persona: "ЛПР · Заказчик" },
  { href: "/performer", label: "Кабинет исполнителя", short: "Исполнитель", icon: <SupportAgentRoundedIcon />, hint: "Лиды, отклики, портфолио", persona: "Исполнитель / Наставник" },
  { href: "/operator", label: "Кабинет оператора", short: "Оператор", icon: <InsightsRoundedIcon />, hint: "Воронка, споры, аудит", persona: "Оператор платформы" },
];

interface AppShellProps {
  children: React.ReactNode;
}

/**
 * App chrome: brand-only header (the left navigation menu was removed on purpose),
 * a persona switcher, the theme toggle and the mobile bottom navigation.
 * The single AI-diagnostics entry point lives in the page content.
 */
export default function AppShell({ children }: AppShellProps) {
  const theme = useTheme();
  const tokens = useTokens();
  const pathname = usePathname();
  const router = useRouter();
  const isTablet = useMediaQuery(theme.breakpoints.up("md"));
  const isCompact = useMediaQuery(theme.breakpoints.down("sm"));
  const [personaAnchor, setPersonaAnchor] = React.useState<null | HTMLElement>(null);
  const { mode, toggleMode } = useColorMode();

  const activeHref = React.useMemo(() => {
    const match = NAV_ITEMS.filter((item) => item.href !== "/").find((item) => pathname.startsWith(item.href));
    return match?.href ?? "/";
  }, [pathname]);

  const activeItem = NAV_ITEMS.find((item) => item.href === activeHref) ?? NAV_ITEMS[0];

  return (
    <Box sx={{ display: "flex", flexDirection: "column", minHeight: "100vh", bgcolor: "background.default" }}>
      <AppBar position="sticky" elevation={0} sx={{ borderBottom: `1px solid ${tokens.outlineVariant}` }}>
        <Toolbar sx={{ gap: { xs: 1, sm: 1.5 }, minHeight: { xs: 60, sm: 68 }, px: { xs: 1.5, sm: 2, md: 3 } }}>
          {/* Brand only — the sidebar menu is gone. */}
          <Stack
            direction="row"
            spacing={1.25}
            component={Link}
            href="/"
            aria-label="ЯсноПросто — на главную"
            sx={{ alignItems: "center", textDecoration: "none", color: "inherit", flexShrink: 0 }}
          >
            <Box
              sx={{
                width: 38,
                height: 38,
                borderRadius: "13px",
                display: "grid",
                placeItems: "center",
                background: `linear-gradient(135deg, ${tokens.primary}, ${tokens.secondary})`,
                // The gradient's lightest stop decides the ink: white in light mode, near-black in dark.
                color: contrastOn(tokens.secondary),
                flexShrink: 0,
              }}
            >
              <AccountBalanceWalletRoundedIcon fontSize="small" />
            </Box>
            <Typography variant="subtitle1" noWrap sx={{ fontWeight: 800, display: { xs: "none", sm: "block" } }}>
              ЯсноПросто
            </Typography>
          </Stack>

          <Divider orientation="vertical" flexItem sx={{ my: 2, display: { xs: "none", md: "block" } }} />

          <Box sx={{ minWidth: 0, flex: 1 }}>
            <Typography variant="subtitle1" noWrap sx={{ fontWeight: 700 }}>
              {activeItem.label}
            </Typography>
            {isTablet && (
              <Typography variant="caption" color="text.secondary" noWrap sx={{ display: "block" }}>
                {activeItem.hint}
              </Typography>
            )}
          </Box>

          <Tooltip title={mode === "dark" ? "Светлая тема" : "Тёмная тема"}>
            <IconButton onClick={toggleMode} aria-label="Переключить тему">
              {mode === "dark" ? <LightModeRoundedIcon fontSize="small" /> : <DarkModeRoundedIcon fontSize="small" />}
            </IconButton>
          </Tooltip>

          <Tooltip title="Сменить кабинет">
            {/* On mobile the same four destinations are already in the bottom bar. */}
            <IconButton
              onClick={(e) => setPersonaAnchor(e.currentTarget)}
              sx={{ p: 0.5, display: { xs: "none", sm: "inline-flex" } }}
              aria-label="Выбрать кабинет"
            >
              <Avatar sx={{ width: 34, height: 34, bgcolor: alpha(tokens.primary, 0.16), color: tokens.primary, "& svg": { fontSize: 19 } }}>
                {activeItem.icon}
              </Avatar>
            </IconButton>
          </Tooltip>
          <Menu anchorEl={personaAnchor} open={Boolean(personaAnchor)} onClose={() => setPersonaAnchor(null)}>
            <Typography variant="overline" sx={{ px: 2, color: "text.secondary" }}>
              Кабинеты
            </Typography>
            {NAV_ITEMS.map((item) => (
              <MenuItem
                key={item.href}
                selected={item.href === activeHref}
                onClick={() => {
                  setPersonaAnchor(null);
                  router.push(item.href);
                }}
              >
                {item.persona}
              </MenuItem>
            ))}
          </Menu>
        </Toolbar>
      </AppBar>

      <Box
        component="main"
        sx={{ flex: 1, px: { xs: 1.5, sm: 3, md: 4 }, py: { xs: 2, sm: 3 }, pb: { xs: 11, sm: 3 }, maxWidth: 1440, width: "100%", mx: "auto" }}
      >
        {children}
        <Typography variant="caption" color="text.secondary" sx={{ display: "block", mt: 4, textAlign: "center" }}>
          Демо-режим: данные синтетические, результат не является офертой.
        </Typography>
      </Box>

      {isCompact && (
        <BottomNavigation
          showLabels
          value={activeHref}
          onChange={(_e, value: string) => router.push(value)}
          sx={{ position: "fixed", bottom: 0, left: 0, right: 0, zIndex: (t) => t.zIndex.drawer + 1, pb: "env(safe-area-inset-bottom)" }}
        >
          {NAV_ITEMS.map((item) => (
            <BottomNavigationAction key={item.href} value={item.href} label={item.short} icon={item.icon} />
          ))}
        </BottomNavigation>
      )}
    </Box>
  );
}

export { Link };
