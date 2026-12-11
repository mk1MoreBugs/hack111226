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
  Button,
  Divider,
  Drawer,
  IconButton,
  List,
  ListItemButton,
  ListItemIcon,
  ListItemText,
  Menu,
  MenuItem,
  Toolbar,
  Tooltip,
  Typography,
  useMediaQuery,
} from "@mui/material";
import { alpha, useTheme } from "@mui/material/styles";
import DarkModeRoundedIcon from "@mui/icons-material/DarkModeRounded";
import LightModeRoundedIcon from "@mui/icons-material/LightModeRounded";
import SmartToyRoundedIcon from "@mui/icons-material/SmartToyRounded";
import InsightsRoundedIcon from "@mui/icons-material/InsightsRounded";
import StorefrontRoundedIcon from "@mui/icons-material/StorefrontRounded";
import CorporateFareRoundedIcon from "@mui/icons-material/CorporateFareRounded";
import SupportAgentRoundedIcon from "@mui/icons-material/SupportAgentRounded";
import AccountBalanceWalletRoundedIcon from "@mui/icons-material/AccountBalanceWalletRounded";
import { useColorMode } from "./ColorModeContext";
import { contrastOn, useTokens } from "@/lib/theme";

export const DRAWER_WIDTH = 268;

interface NavItem {
  href: string;
  label: string;
  short: string;
  icon: React.ReactNode;
  hint: string;
}

const NAV_ITEMS: NavItem[] = [
  { href: "/", label: "Маркетплейс", short: "Главная", icon: <StorefrontRoundedIcon fontSize="small" />, hint: "Каталог задач и исполнителей" },
  { href: "/customer", label: "Кабинет заказчика", short: "Заказчик", icon: <CorporateFareRoundedIcon fontSize="small" />, hint: "Диагностика, пилоты, эскроу" },
  { href: "/performer", label: "Кабинет исполнителя", short: "Исполнитель", icon: <SupportAgentRoundedIcon fontSize="small" />, hint: "Лиды, отклики, портфолио" },
  { href: "/operator", label: "Кабинет оператора", short: "Оператор", icon: <InsightsRoundedIcon fontSize="small" />, hint: "Воронка, споры, аудит" },
];

const MOBILE_NAV = [
  { href: "/", label: "Главная", icon: <StorefrontRoundedIcon /> },
  { href: "/customer", label: "Заказчик", icon: <CorporateFareRoundedIcon /> },
  { href: "/performer", label: "Исполнитель", icon: <SupportAgentRoundedIcon /> },
  { href: "/operator", label: "Оператор", icon: <InsightsRoundedIcon /> },
];

const PERSONAS = [
  { key: "decision_maker", label: "ЛПР · Заказчик", href: "/customer" },
  { key: "performer", label: "Исполнитель / Наставник", href: "/performer" },
  { key: "operator", label: "Оператор платформы", href: "/operator" },
];

interface AppShellProps {
  children: React.ReactNode;
  onOpenDiagnostics: () => void;
}

export default function AppShell({ children, onOpenDiagnostics }: AppShellProps) {
  const theme = useTheme();
  const tokens = useTokens();
  const pathname = usePathname();
  const router = useRouter();
  const isDesktop = useMediaQuery(theme.breakpoints.up("lg"));
  const isTablet = useMediaQuery(theme.breakpoints.up("md"));
  const [mobileOpen, setMobileOpen] = React.useState(false);
  const [personaAnchor, setPersonaAnchor] = React.useState<null | HTMLElement>(null);
  const { mode, toggleMode } = useColorMode();

  const activeHref = React.useMemo(() => {
    const match = NAV_ITEMS.filter((item) => item.href !== "/").find((item) => pathname.startsWith(item.href));
    return match?.href ?? "/";
  }, [pathname]);

  const activeItem = NAV_ITEMS.find((item) => item.href === activeHref);
  const persona = PERSONAS.find((p) => p.href === activeHref) ?? PERSONAS[0];

  const navigate = (href: string) => {
    setMobileOpen(false);
    router.push(href);
  };

  const drawerContent = (
    <Box sx={{ display: "flex", flexDirection: "column", height: "100%" }}>
      <Box sx={{ px: 2.5, py: 2.5, display: "flex", alignItems: "center", gap: 1.5 }}>
        <Box
          sx={{
            width: 40,
            height: 40,
            borderRadius: "14px",
            display: "grid",
            placeItems: "center",
            background: `linear-gradient(135deg, ${tokens.primary}, ${tokens.secondary})`,
            // The gradient's lightest stop decides the ink: white in light mode, near-black in dark.
            color: contrastOn(tokens.secondary),
            flexShrink: 0,
          }}
        >
          <AccountBalanceWalletRoundedIcon />
        </Box>
        <Box sx={{ minWidth: 0 }}>
          <Typography variant="subtitle1" sx={{ fontWeight: 700, lineHeight: 1.2 }}>
            ЯсноПросто
          </Typography>
          <Typography variant="caption" color="text.secondary">
            ИИ-решения → воронка
          </Typography>
        </Box>
      </Box>
      <Divider />
      <List sx={{ px: 1.5, py: 1.5, flex: 1 }}>
        {NAV_ITEMS.map((item) => {
          const active = item.href === activeHref;
          return (
            <ListItemButton
              key={item.href}
              selected={active}
              onClick={() => navigate(item.href)}
              sx={{
                mb: 0.5,
                py: 1.1,
                "&.Mui-selected": {
                  backgroundColor: alpha(tokens.primary, 0.12),
                  "&:hover": { backgroundColor: alpha(tokens.primary, 0.16) },
                },
              }}
            >
              <ListItemIcon sx={{ minWidth: 38, color: active ? tokens.primary : "text.secondary" }}>{item.icon}</ListItemIcon>
              <ListItemText
                primary={item.label}
                secondary={item.hint}
                slotProps={{
                  primary: { variant: "body2", sx: { fontWeight: active ? 700 : 500 } },
                  secondary: { variant: "caption", noWrap: true },
                }}
              />
            </ListItemButton>
          );
        })}
      </List>

      <Box sx={{ p: 2 }}>
        <Button
          fullWidth
          variant="contained"
          startIcon={<SmartToyRoundedIcon />}
          onClick={() => {
            setMobileOpen(false);
            onOpenDiagnostics();
          }}
          sx={{ py: 1.2 }}
        >
          AI-диагностика
        </Button>
        <Typography variant="caption" color="text.secondary" sx={{ display: "block", mt: 1.5, px: 0.5 }}>
          Демо-режим: данные синтетические, результат не является офертой.
        </Typography>
      </Box>
    </Box>
  );

  return (
    <Box sx={{ display: "flex", minHeight: "100vh", bgcolor: "background.default" }}>
      {isDesktop && (
        <Drawer
          variant="permanent"
          sx={{
            width: DRAWER_WIDTH,
            flexShrink: 0,
            "& .MuiDrawer-paper": { width: DRAWER_WIDTH, boxSizing: "border-box", borderRight: `1px solid ${tokens.outlineVariant}` },
          }}
          open
        >
          {drawerContent}
        </Drawer>
      )}

      {!isDesktop && (
        <Drawer
          variant="temporary"
          open={mobileOpen}
          onClose={() => setMobileOpen(false)}
          ModalProps={{ keepMounted: true }}
          sx={{ "& .MuiDrawer-paper": { width: DRAWER_WIDTH, boxSizing: "border-box" } }}
        >
          {drawerContent}
        </Drawer>
      )}

      <Box component="section" sx={{ flex: 1, minWidth: 0, display: "flex", flexDirection: "column" }}>
        <AppBar position="sticky" elevation={0} sx={{ borderBottom: `1px solid ${tokens.outlineVariant}` }}>
          <Toolbar sx={{ gap: 1, px: { xs: 1, sm: 2, md: 3 } }}>
            {!isDesktop && (
              <IconButton edge="start" onClick={() => setMobileOpen(true)} aria-label="Открыть меню">
                <Box component="span" sx={{ display: "grid", placeItems: "center", width: 24, height: 24 }}>
                  <svg viewBox="0 0 24 24" width="22" height="22" fill="currentColor" aria-hidden>
                    <path d="M3 6h18v2H3zm0 5h18v2H3zm0 5h18v2H3z" />
                  </svg>
                </Box>
              </IconButton>
            )}

            <Box sx={{ minWidth: 0, flex: 1 }}>
              <Typography variant={isTablet ? "h6" : "subtitle1"} noWrap sx={{ fontWeight: 700 }}>
                {activeItem?.label ?? "ЯсноПросто"}
              </Typography>
              {isTablet && (
                <Typography variant="caption" color="text.secondary" noWrap>
                  {activeItem?.hint}
                </Typography>
              )}
            </Box>

            <Button
              variant="contained"
              startIcon={<SmartToyRoundedIcon />}
              onClick={onOpenDiagnostics}
              sx={{ display: { xs: "none", sm: "inline-flex" } }}
            >
              AI-диагностика
            </Button>
            <IconButton onClick={onOpenDiagnostics} aria-label="AI-диагностика" sx={{ display: { xs: "inline-flex", sm: "none" } }}>
              <SmartToyRoundedIcon />
            </IconButton>

            <Tooltip title={mode === "dark" ? "Светлая тема" : "Тёмная тема"}>
              <IconButton onClick={toggleMode} aria-label="Переключить тему">
                {mode === "dark" ? <LightModeRoundedIcon fontSize="small" /> : <DarkModeRoundedIcon fontSize="small" />}
              </IconButton>
            </Tooltip>

            <Tooltip title="Демо-персона">
              <IconButton onClick={(e) => setPersonaAnchor(e.currentTarget)} sx={{ p: 0.5 }} aria-label="Выбрать персону">
                <Avatar sx={{ width: 34, height: 34, bgcolor: alpha(tokens.primary, 0.16), color: tokens.primary, fontSize: 13, fontWeight: 700 }}>
                  {persona.label.slice(0, 1)}
                </Avatar>
              </IconButton>
            </Tooltip>
            <Menu anchorEl={personaAnchor} open={Boolean(personaAnchor)} onClose={() => setPersonaAnchor(null)}>
              <Typography variant="overline" sx={{ px: 2, color: "text.secondary" }}>
                Демо-персона
              </Typography>
              {PERSONAS.map((p) => (
                <MenuItem
                  key={p.key}
                  selected={p.key === persona.key}
                  onClick={() => {
                    setPersonaAnchor(null);
                    navigate(p.href);
                  }}
                >
                  {p.label}
                </MenuItem>
              ))}
            </Menu>
          </Toolbar>
        </AppBar>

        <Box component="main" sx={{ flex: 1, px: { xs: 1.5, sm: 3, md: 4 }, py: { xs: 2, sm: 3 }, pb: { xs: 12, md: 4 }, maxWidth: 1440, width: "100%", mx: "auto" }}>
          {children}
        </Box>
      </Box>

      {!isTablet && (
        <BottomNavigation
          showLabels
          value={activeHref}
          onChange={(_e, value: string) => navigate(value)}
          sx={{ position: "fixed", bottom: 0, left: 0, right: 0, zIndex: (t) => t.zIndex.drawer + 1, pb: "env(safe-area-inset-bottom)" }}
        >
          {MOBILE_NAV.map((item) => (
            <BottomNavigationAction key={item.href} value={item.href} label={item.label} icon={item.icon} />
          ))}
        </BottomNavigation>
      )}
    </Box>
  );
}

export { Link };