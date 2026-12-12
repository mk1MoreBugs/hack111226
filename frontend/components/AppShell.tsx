"use client";

import * as React from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  AppBar,
  Box,
  BottomNavigation,
  BottomNavigationAction,
  Divider,
  Drawer,
  IconButton,
  List,
  ListItem,
  ListItemButton,
  ListItemIcon,
  ListItemText,
  Stack,
  Toolbar,
  Tooltip,
  Typography,
  useMediaQuery,
} from "@mui/material";
import { useTheme } from "@mui/material/styles";
import DarkModeRoundedIcon from "@mui/icons-material/DarkModeRounded";
import LightModeRoundedIcon from "@mui/icons-material/LightModeRounded";
import MenuRoundedIcon from "@mui/icons-material/MenuRounded";
import InsightsRoundedIcon from "@mui/icons-material/InsightsRounded";
import StorefrontRoundedIcon from "@mui/icons-material/StorefrontRounded";
import CorporateFareRoundedIcon from "@mui/icons-material/CorporateFareRounded";
import SupportAgentRoundedIcon from "@mui/icons-material/SupportAgentRounded";
import AccountBalanceWalletRoundedIcon from "@mui/icons-material/AccountBalanceWalletRounded";
import { useColorMode } from "./ColorModeContext";
import { contrastOn, useTokens } from "@/lib/theme";
import { DRAWER_WIDTH } from "@/lib/layout";

const TOOLBAR_MIN_HEIGHT = { xs: 60, sm: 68 };

interface NavItem {
  href: string;
  label: string;
  short: string;
  icon: React.ReactNode;
  hint: string;
  persona: string;
}

const NAV_ITEMS: NavItem[] = [
  { href: "/", label: "Главная", short: "Главная", icon: <StorefrontRoundedIcon />, hint: "Каталог задач и исполнителей", persona: "Главная" },
  { href: "/customer", label: "Кабинет заказчика", short: "Заказчик", icon: <CorporateFareRoundedIcon />, hint: "Диагностика, пилоты, эскроу", persona: "Заказчик" },
  { href: "/performer", label: "Кабинет исполнителя", short: "Исполнитель", icon: <SupportAgentRoundedIcon />, hint: "Лиды, отклики, портфолио", persona: "Исполнитель" },
  { href: "/operator", label: "Кабинет оператора", short: "Оператор", icon: <InsightsRoundedIcon />, hint: "Воронка, споры, аудит", persona: "Оператор платформы" },
];

interface AppShellProps {
  children: React.ReactNode;
}

/**
 * App chrome: a pinned left panel that carries the logo and the navigation as one
 * continuous surface, with the page header to its right. On tablet the panel collapses
 * behind a hamburger drawer; on phones the bottom bar handles navigation.
 */
export default function AppShell({ children }: AppShellProps) {
  const theme = useTheme();
  const tokens = useTokens();
  const pathname = usePathname();
  const router = useRouter();
  const isDesktop = useMediaQuery(theme.breakpoints.up("md"));
  const isCompact = useMediaQuery(theme.breakpoints.down("sm"));
  const [drawerOpen, setDrawerOpen] = React.useState(false);
  const { mode, toggleMode } = useColorMode();

  const activeHref = React.useMemo(() => {
    const match = NAV_ITEMS.filter((item) => item.href !== "/").find((item) => pathname.startsWith(item.href));
    return match?.href ?? "/";
  }, [pathname]);

  const activeItem = NAV_ITEMS.find((item) => item.href === activeHref) ?? NAV_ITEMS[0];

  const navigate = (href: string) => {
    setDrawerOpen(false);
    router.push(href);
  };

  return (
    <Box sx={{ display: "flex", minHeight: "100vh", bgcolor: "background.default" }}>
      <AppBar
        position="fixed"
        elevation={0}
        sx={{
          width: isDesktop ? `calc(100% - ${DRAWER_WIDTH}px)` : "100%",
          ml: isDesktop ? `${DRAWER_WIDTH}px` : 0,
          zIndex: (t) => t.zIndex.drawer + 1,
          borderBottom: `1px solid ${tokens.outlineVariant}`,
        }}
      >
        <Toolbar sx={{ gap: { xs: 1, sm: 1.5 }, minHeight: TOOLBAR_MIN_HEIGHT, px: { xs: 1.5, sm: 2, md: 3 } }}>
          {/* Hamburger only on tablet (phones use the bottom bar, desktop has the pinned menu). */}
          <IconButton
            edge="start"
            onClick={() => setDrawerOpen(true)}
            aria-label="Открыть боковое меню"
            sx={{ display: { xs: "none", sm: "inline-flex", md: "none" } }}
          >
            <MenuRoundedIcon />
          </IconButton>

          <Box sx={{ minWidth: 0, flex: 1 }}>
            <Typography variant="subtitle1" noWrap sx={{ fontWeight: 700 }}>
              {activeItem.label}
            </Typography>
            {isDesktop && (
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
        </Toolbar>
      </AppBar>

      {isDesktop && (
        <Drawer
          variant="permanent"
          sx={{
            width: DRAWER_WIDTH,
            flexShrink: 0,
            "& .MuiDrawer-paper": {
              width: DRAWER_WIDTH,
              boxSizing: "border-box",
              display: "flex",
              flexDirection: "column",
              boxShadow: "none",
              borderRight: `1px solid ${tokens.outlineVariant}`,
            },
          }}
        >
          <Box sx={{ px: 2, py: 2 }}>
            <Brand />
          </Box>
          <Divider />
          <NavList activeHref={activeHref} onNavigate={navigate} />
        </Drawer>
      )}

      <Box component="main" sx={{ flexGrow: 1, minWidth: 0 }}>
        <Toolbar sx={{ minHeight: TOOLBAR_MIN_HEIGHT }} />
        <Box sx={{ px: { xs: 1.5, sm: 3, md: 4 }, py: { xs: 2, sm: 3 }, pb: { xs: 11, sm: 3 }, maxWidth: 1440, width: "100%", mx: "auto" }}>
          {children}
        </Box>
      </Box>

      <Drawer anchor="left" open={drawerOpen} onClose={() => setDrawerOpen(false)}>
        <Box sx={{ width: DRAWER_WIDTH, height: "100%", display: "flex", flexDirection: "column", pt: 2, pb: 1 }} role="presentation">
          <Box sx={{ px: 2, mb: 1.5 }}>
            <Brand />
          </Box>
          <Divider sx={{ mb: 1 }} />
          <NavList activeHref={activeHref} onNavigate={navigate} />
        </Box>
      </Drawer>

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

function Brand() {
  const tokens = useTokens();
  return (
    <Stack
      direction="row"
      spacing={1.25}
      component={Link}
      href="/"
      aria-label="ЯсноПросто — на главную"
      sx={{ alignItems: "center", textDecoration: "none", color: "inherit" }}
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
      <Typography variant="subtitle1" noWrap sx={{ fontWeight: 800, lineHeight: 1.2 }}>
        ЯсноПросто
      </Typography>
    </Stack>
  );
}

function NavList({ activeHref, onNavigate }: { activeHref: string; onNavigate: (href: string) => void }) {
  const tokens = useTokens();
  return (
    <List sx={{ px: 1, py: 1, flex: 1, display: "flex", flexDirection: "column", gap: 0.5 }}>
      {NAV_ITEMS.map((item) => (
        <ListItem key={item.href} disablePadding sx={{ flex: "1 1 0", minHeight: 72, display: "flex", alignItems: "stretch" }}>
          <ListItemButton
            selected={item.href === activeHref}
            onClick={() => onNavigate(item.href)}
            sx={{ borderRadius: "12px", width: "100%", alignItems: "center" }}
          >
            <ListItemIcon sx={{ minWidth: 40, color: item.href === activeHref ? tokens.primary : "text.secondary" }}>
              {item.icon}
            </ListItemIcon>
            <ListItemText
              primary={item.persona}
              secondary={item.hint}
              slotProps={{ primary: { sx: { fontWeight: 700 } } }}
            />
          </ListItemButton>
        </ListItem>
      ))}
    </List>
  );
}

export { Link };
