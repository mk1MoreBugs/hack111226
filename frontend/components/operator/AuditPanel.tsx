"use client";

import * as React from "react";
import {
  Box,
  Card,
  CardContent,
  Chip,
  Dialog,
  DialogContent,
  DialogTitle,
  Divider,
  InputAdornment,
  LinearProgress,
  Stack,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  TextField,
  ToggleButton,
  ToggleButtonGroup,
  Typography,
} from "@mui/material";
import SearchRoundedIcon from "@mui/icons-material/SearchRounded";
import { SectionHeader } from "@/components/market";
import { ClientTime } from "@/components/ClientTime";
import { FUNNEL_STAGE_LABELS } from "@/lib/format";
import { tonal, useTokens } from "@/lib/theme";
import { scalePx } from "@/lib/layout";
import type { FunnelEvent } from "@/lib/types";
import type { ActorNameResolver } from "@/components/operator/operatorData";

interface AuditPanelProps {
  events: FunnelEvent[];
  /** Полное число событий в базе: таблица показывает лишь загруженную страницу. */
  total: number;
  loading: boolean;
  actorName: ActorNameResolver;
}

/** Человекочитаемая подпись события: известные стадии — из справочника, прочие — сырой тип. */
function eventLabel(type: string): string {
  return FUNNEL_STAGE_LABELS[type] ?? type.replaceAll("_", " ");
}

export function AuditPanel({ events, total, loading, actorName }: AuditPanelProps) {
  const tokens = useTokens();
  const [query, setQuery] = React.useState("");
  const [typeFilter, setTypeFilter] = React.useState("all");
  const [selected, setSelected] = React.useState<FunnelEvent | null>(null);

  // Фильтр собираем из фактически полученных событий: пустые типы не должны занимать панель.
  const types = React.useMemo(() => {
    const present = new Set(events.map((event) => event.type));
    const known = Object.keys(FUNNEL_STAGE_LABELS).filter((type) => present.has(type));
    const unknown = [...present].filter((type) => !(type in FUNNEL_STAGE_LABELS)).sort();
    return [...known, ...unknown];
  }, [events]);

  const filtered = React.useMemo(() => {
    const needle = query.trim().toLowerCase();
    return events.filter((event) => {
      if (typeFilter !== "all" && event.type !== typeFilter) return false;
      if (!needle) return true;
      const haystack = [
        event.type,
        eventLabel(event.type),
        event.aggregate_type,
        event.aggregate_id,
        event.actor_user_id ?? "",
        actorName(event.actor_user_id),
        JSON.stringify(event.payload),
      ]
        .join(" ")
        .toLowerCase();
      return haystack.includes(needle);
    });
  }, [events, typeFilter, query, actorName]);

  return (
    <Card variant="outlined">
      <CardContent sx={{ p: { xs: 2, sm: 3 } }}>
        <SectionHeader
          title="Аудит-трейл"
          subtitle={`Каждое действие платформы фиксируется в журнале событий · показано ${filtered.length} из ${total} событий`}
        />

        <Stack spacing={1.5} sx={{ mb: 2 }}>
          <TextField
            placeholder="Поиск по объекту, актору или payload"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            fullWidth
            slotProps={{
              input: {
                startAdornment: (
                  <InputAdornment position="start">
                    <SearchRoundedIcon fontSize="small" />
                  </InputAdornment>
                ),
              },
            }}
          />
          <ToggleButtonGroup
            size="small"
            exclusive
            value={typeFilter}
            onChange={(_event, value: string | null) => value && setTypeFilter(value)}
            sx={{ flexWrap: "wrap", rowGap: 0.75, columnGap: 0.75 }}
          >
            <ToggleButton value="all" sx={{ textTransform: "none", px: 1.5 }}>
              Все · {events.length}
            </ToggleButton>
            {types.map((type) => (
              <ToggleButton key={type} value={type} sx={{ textTransform: "none", px: 1.5 }}>
                {eventLabel(type)} · {events.filter((event) => event.type === type).length}
              </ToggleButton>
            ))}
          </ToggleButtonGroup>
        </Stack>

        {loading && <LinearProgress sx={{ mb: 1.5 }} />}

        <TableContainer sx={{ overflowX: "auto" }}>
          <Table size="small" sx={{ minWidth: 680 }}>
            <TableHead>
              <TableRow>
                <TableCell>Время</TableCell>
                <TableCell>Событие</TableCell>
                <TableCell>Объект</TableCell>
                <TableCell>Актор</TableCell>
                <TableCell align="right">Опубликовано</TableCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {filtered.map((event) => (
                <TableRow
                  key={event.id}
                  hover
                  onClick={() => setSelected(event)}
                  sx={{ cursor: "pointer" }}
                  // Строка открывает детали и с клавиатуры — аудит должен читаться без мыши.
                  tabIndex={0}
                  onKeyDown={(keyEvent) => {
                    if (keyEvent.key === "Enter" || keyEvent.key === " ") {
                      keyEvent.preventDefault();
                      setSelected(event);
                    }
                  }}
                >
                  <TableCell sx={{ whiteSpace: "nowrap" }}>
                    <ClientTime value={event.occurred_at} />
                  </TableCell>
                  <TableCell>
                    <Chip
                      size="small"
                      label={eventLabel(event.type)}
                      sx={{ bgcolor: tonal(tokens.primary, 0.1), color: tokens.primary, fontWeight: 600 }}
                    />
                  </TableCell>
                  <TableCell>
                    <Typography variant="body2" color="text.secondary" noWrap sx={{ maxWidth: scalePx(240) }}>
                      {event.aggregate_type} · {event.aggregate_id.slice(0, 8)}…
                    </Typography>
                  </TableCell>
                  <TableCell>{actorName(event.actor_user_id)}</TableCell>
                  <TableCell align="right">
                    <Chip size="small" label={event.published ? "да" : "нет"} variant="outlined" sx={{ borderRadius: "8px" }} />
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </TableContainer>

        {filtered.length === 0 && (
          <Typography variant="body2" color="text.secondary" sx={{ py: 3, textAlign: "center" }}>
            {events.length === 0
              ? "Журнал пуст — событий пока нет."
              : "Под фильтр ничего не попалось: измените запрос или тип события."}
          </Typography>
        )}
      </CardContent>

      <EventDetailsDialog event={selected} actorName={actorName} onClose={() => setSelected(null)} />
    </Card>
  );
}

function EventDetailsDialog({
  event,
  actorName,
  onClose,
}: {
  event: FunnelEvent | null;
  actorName: ActorNameResolver;
  onClose: () => void;
}) {
  const tokens = useTokens();

  return (
    <Dialog open={event !== null} onClose={onClose} maxWidth="sm" fullWidth>
      <DialogTitle sx={{ fontWeight: 700 }}>Детали события</DialogTitle>
      <DialogContent>
        {event && (
          <Stack spacing={1.25} sx={{ pt: 0.5 }}>
            <DetailRow label="Событие" value={`${eventLabel(event.type)} (${event.type})`} />
            <DetailRow label="Объект" value={`${event.aggregate_type} · ${event.aggregate_id}`} />
            <DetailRow label="Актор" value={`${actorName(event.actor_user_id)} · ${event.actor_user_id ?? "—"}`} />
            <DetailRow
              label="Произошло"
              value={
                <>
                  <ClientTime value={event.occurred_at} /> · <ClientTime value={event.occurred_at} mode="relative" />
                </>
              }
            />
            <DetailRow label="Опубликовано" value={event.published ? "да" : "нет"} />
            <Divider />
            <Typography variant="overline" color="text.secondary">
              Payload
            </Typography>
            <Box
              component="pre"
              sx={{
                m: 0,
                p: 1.5,
                borderRadius: 3,
                bgcolor: tonal(tokens.textPrimary, 0.06),
                border: `1px solid ${tokens.outlineVariant}`,
                fontSize: scalePx(12.5),
                lineHeight: 1.5,
                overflowX: "auto",
                whiteSpace: "pre-wrap",
                wordBreak: "break-word",
              }}
            >
              {JSON.stringify(event.payload, null, 2)}
            </Box>
          </Stack>
        )}
      </DialogContent>
    </Dialog>
  );
}

function DetailRow({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <Stack direction={{ xs: "column", sm: "row" }} spacing={{ xs: 0.25, sm: 1.5 }}>
      <Typography variant="caption" color="text.secondary" sx={{ minWidth: scalePx(104) }}>
        {label}
      </Typography>
      <Typography variant="body2" sx={{ wordBreak: "break-word" }}>
        {value}
      </Typography>
    </Stack>
  );
}
