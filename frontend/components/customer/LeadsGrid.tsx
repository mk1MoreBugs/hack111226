"use client";

import { Box, Button, Stack } from "@mui/material";
import PlayCircleRoundedIcon from "@mui/icons-material/PlayCircleRounded";
import PublishedWithChangesRoundedIcon from "@mui/icons-material/PublishedWithChangesRounded";
import PersonSearchRoundedIcon from "@mui/icons-material/PersonSearchRounded";
import TaskAltRoundedIcon from "@mui/icons-material/TaskAltRounded";
import { LeadCard } from "@/components/market";
import { isAssignedPilotStatus, stageOf, stageToLeadStatus } from "@/lib/implementations";
import type { Lead, Pilot } from "@/lib/types";

/** Сетка заявок: чип стадии потока, исполнитель и действия (публикация / подбор / запуск / завершение). */
export function LeadsGrid({
  leads,
  pilotsByLead,
  onSelect,
  onPublish,
  onMatch,
  onStart,
  onComplete,
}: {
  leads: Lead[];
  pilotsByLead: ReadonlyMap<string, Pilot>;
  onSelect: (lead: Lead) => void;
  onPublish: (lead: Lead) => void;
  onMatch: (lead: Lead) => void;
  /** ЛПР запускает внедрение: «Исполнитель выбран» → «В работе». */
  onStart: (lead: Lead, pilot: Pilot) => void;
  /** ЛПР завершает внедрение: «В работе» → «Завершено». */
  onComplete: (lead: Lead, pilot: Pilot) => void;
}) {
  return (
    <Box
      sx={{
        display: "grid",
        gap: 2,
        // Три карточки в ряд на ноутбуках и шире, две — на планшете.
        gridTemplateColumns: { xs: "1fr", sm: "1fr 1fr", lg: "repeat(3, minmax(0, 1fr))" },
      }}
    >
      {leads.map((lead) => {
        const assignedPilot = pilotsByLead.get(String(lead.id)) ?? null;
        // Отменённые вне потока — им остаётся сырой статус заявки.
        const stage = stageOf(lead, assignedPilot);

        // Кнопки переходов показываем только там, где переход возможен:
        // «В работу» — исполнитель выбран, внедрение ещё не запущено;
        // «Завершено» — внедрение уже идёт.
        const canStart = assignedPilot !== null && stage === "awarded" && isAssignedPilotStatus(assignedPilot.status);
        const canComplete = assignedPilot !== null && stage === "in_work";
        // Подбор доступен только до запуска внедрения: у завершённых и отменённых заявок его нет.
        const canMatch = stage === "published" || stage === "awarded";

        const actions = (
          <Stack direction="row" spacing={1} sx={{ flexWrap: "wrap", rowGap: 1 }}>
            {lead.status === "draft" && (
              <Button
                size="small"
                variant="contained"
                startIcon={<PublishedWithChangesRoundedIcon />}
                onClick={() => onPublish(lead)}
              >
                Опубликовать
              </Button>
            )}

            {canMatch && (
              <Button
                size="small"
                variant={assignedPilot ? "text" : "outlined"}
                startIcon={<PersonSearchRoundedIcon />}
                onClick={() => onMatch(lead)}
              >
                {assignedPilot ? "Подборка" : "Подобрать"}
              </Button>
            )}

            {canStart && assignedPilot && (
              <Button
                size="small"
                variant="contained"
                startIcon={<PlayCircleRoundedIcon />}
                onClick={() => onStart(lead, assignedPilot)}
              >
                В работу
              </Button>
            )}

            {canComplete && assignedPilot && (
              <Button
                size="small"
                variant="contained"
                color="success"
                startIcon={<TaskAltRoundedIcon />}
                onClick={() => onComplete(lead, assignedPilot)}
              >
                Завершено
              </Button>
            )}
          </Stack>
        );

        const hasActions = lead.status === "draft" || canMatch || canStart || canComplete;

        return (
          <LeadCard
            key={lead.id}
            lead={lead}
            status={stage === "cancelled" ? undefined : stageToLeadStatus(stage)}
            assignedTo={assignedPilot?.performer_name ?? null}
            onSelect={() => onSelect(lead)}
            action={
              hasActions ? <Box onClick={(event) => event.stopPropagation()}>{actions}</Box> : undefined
            }
          />
        );
      })}
    </Box>
  );
}
