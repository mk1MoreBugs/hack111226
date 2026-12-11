"use client";

import * as React from "react";
import {
  Alert,
  Box,
  Button,
  Chip,
  CircularProgress,
  Dialog,
  Divider,
  IconButton,
  InputAdornment,
  LinearProgress,
  Snackbar,
  Stack,
  TextField,
  Typography,
  useMediaQuery,
} from "@mui/material";
import { alpha, useTheme } from "@mui/material/styles";
import CloseRoundedIcon from "@mui/icons-material/CloseRounded";
import SendRoundedIcon from "@mui/icons-material/SendRounded";
import SmartToyRoundedIcon from "@mui/icons-material/SmartToyRounded";
import RestartAltRoundedIcon from "@mui/icons-material/RestartAltRounded";
import CheckCircleOutlineRoundedIcon from "@mui/icons-material/CheckCircleOutlineRounded";
import { getSupabase } from "@/lib/supabase";
import { emitLeadCreated } from "@/lib/events";
import { money } from "@/lib/format";
import type { Kpi, Lead } from "@/lib/types";
import { contrastOn, useTokens } from "@/lib/theme";

interface Question {
  key: string;
  question: string;
  hint: string;
  placeholder: string;
  suggestions: string[];
  /** Optional quick numeric shortcuts appended to suggestions (budget question). */
  parse?: (raw: string) => string;
}

const QUESTIONS: Question[] = [
  {
    key: "industry",
    question: "В какой отрасли работает ваш бизнес?",
    hint: "Отрасль влияет на подбор исполнителей и целевые KPI.",
    placeholder: "Например: оптовая торговля",
    suggestions: ["Оптовая торговля", "Финтех", "Ритейл", "Производство", "Логистика"],
  },
  {
    key: "pain",
    question: "Какой процесс или боль вы хотите улучшить с помощью ИИ?",
    hint: "Опишите, что делается вручную и сколько это занимает.",
    placeholder: "Например: менеджеры собирают КП вручную, 50 минут на proposal",
    suggestions: ["Подготовка коммерческих предложений", "Классификация обращений в поддержку", "Сравнение предложений поставщиков", "Разбор документов (OCR)", "Прогноз спроса и дефицита"],
  },
  {
    key: "constraints",
    question: "Какие ограничения по данным есть (форматы, регуляторика, обезличивание)?",
    hint: "Если данные чувствительные — отметьте обезличивание, оно попадёт в ТЗ.",
    placeholder: "Например: csv из 1С, нужно обезличивание, 152-ФЗ",
    suggestions: ["CSV / XLSX из 1С", "Данные через API", "JSONL-выгрузки", "Нужно обезличивание", "Требования 152-ФЗ"],
  },
  {
    key: "kpis",
    question: "Какой целевой KPI и ожидаемый эффект хотите получить?",
    hint: "Сформулируйте измеримую цель — по ней примем пилот.",
    placeholder: "Например: сократить время подготовки КП до 20 минут",
    suggestions: ["Время на операцию −50%", "Точность F1 ≥ 0.9", "Задержка ответа ≤ 500 мс", "Снижение ручного труда на 30%"],
  },
  {
    key: "budget",
    question: "Какой бюджет пилота вы готовы выделить (в рублях)?",
    hint: "Бюджет разбивается на транши по этапам, деньги лежат в эскроу.",
    placeholder: "Например: 500000",
    suggestions: ["350 000 ₽", "500 000 ₽", "720 000 ₽", "1 200 000 ₽"],
    parse: (raw) => raw.replace(/[^\d]/g, ""),
  },
];

type Phase = "chat" | "analyzing" | "result";

interface ChatMessage {
  author: "bot" | "user";
  text: string;
}

interface DiagnosticResult {
  industry: string;
  pain: string;
  constraintsText: string;
  anonymizationRequired: boolean;
  kpiText: string;
  targetKpis: Kpi[];
  budget: number;
  draftTz: string;
}

const DEFAULT_BUDGET = 500_000;

function pickKpis(kpiText: string): Kpi[] {
  const t = kpiText.toLowerCase();
  if (/врем|минут|час/.test(t)) {
    return [{ code: "time", name: "Время на операцию", target: 20, unit: "мин", weight: 0.6 }, { code: "latency", name: "Задержка агента", target: 900, unit: "мс", weight: 0.4 }];
  }
  if (/f1|точност/.test(t)) {
    return [{ code: "f1", name: "Точность F1", target: 0.9, unit: "f1", weight: 0.6 }, { code: "latency", name: "Задержка", target: 500, unit: "мс", weight: 0.4 }];
  }
  if (/задерж|латент|мс/.test(t)) {
    return [{ code: "latency", name: "Задержка ответа", target: 500, unit: "мс", weight: 0.7 }, { code: "accuracy", name: "Точность", target: 0.9, unit: "f1", weight: 0.3 }];
  }
  return [{ code: "manual", name: "Снижение ручного труда", target: 30, unit: "%", weight: 1 }];
}

function buildResult(answers: Record<string, string>): DiagnosticResult {
  const industry = (answers.industry ?? "").trim() || "Не указана";
  const pain = (answers.pain ?? "").trim();
  const constraintsText = (answers.constraints ?? "").trim() || "Без ограничений";
  const kpiText = (answers.kpis ?? "").trim();
  const budgetRaw = Number((answers.budget ?? "").replace(/[^\d]/g, ""));
  const budget = Number.isFinite(budgetRaw) && budgetRaw > 0 ? budgetRaw : DEFAULT_BUDGET;
  const anonymizationRequired = /обезлич|аноним/i.test(constraintsText);
  return {
    industry,
    pain,
    constraintsText,
    anonymizationRequired,
    kpiText,
    targetKpis: pickKpis(kpiText),
    budget,
    draftTz: `ИИ-решение для отрасли «${industry}»: автоматизация процесса «${pain.slice(0, 120)}». ${anonymizationRequired ? "Данные передаются только в обезличенном виде. " : ""}Целевой эффект: ${kpiText.slice(0, 140)}. Пилот в 3 этапа с приёмкой KPI и расчётами через эскроу.`,
  };
}

function buildLead(result: DiagnosticResult): Lead {
  return {
    id: `lead-${Date.now()}`,
    status: "draft",
    title: `${result.pain.slice(0, 60) || "ИИ-пилот"} · ${result.industry}`,
    industry: result.industry,
    pain: result.pain,
    budget: result.budget,
    constraints: {
      data_formats: [],
      anonymization: result.anonymizationRequired ? "required" : "optional",
    },
    baseline: { process: result.pain, expected_effect: result.kpiText },
    target_kpis: result.targetKpis,
    diagnostic_profile: {
      industry: result.industry,
      draft_tz: result.draftTz,
      agent_steps: ["Собрать и обезличить данные", "Пилот на реальных задачах", "Пилот под контролем наставника", "Приёмка KPI и кейс в портфолио"],
    },
    generated_by: "ai_stub",
    created_at: new Date().toISOString(),
  };
}

interface AiDiagnosticsDialogProps {
  open: boolean;
  onClose: () => void;
}

export default function AiDiagnosticsDialog({ open, onClose }: AiDiagnosticsDialogProps) {
  const theme = useTheme();
  const tokens = useTokens();
  const isMobile = useMediaQuery(theme.breakpoints.down("sm"));

  const [step, setStep] = React.useState(0);
  const [phase, setPhase] = React.useState<Phase>("chat");
  const [input, setInput] = React.useState("");
  const [answers, setAnswers] = React.useState<Record<string, string>>({});
  const [messages, setMessages] = React.useState<ChatMessage[]>(() => [
    { author: "bot", text: `Привет! Я соберу черновик технического задания за ${QUESTIONS.length} вопросов. ${QUESTIONS[0].question} ${QUESTIONS[0].hint}` },
  ]);
  const [result, setResult] = React.useState<DiagnosticResult | null>(null);
  const [snack, setSnack] = React.useState<string | null>(null);
  const chatRef = React.useRef<HTMLDivElement>(null);
  const analysingTimer = React.useRef<ReturnType<typeof setTimeout> | null>(null);

  React.useEffect(() => {
    chatRef.current?.scrollTo({ top: chatRef.current.scrollHeight, behavior: "smooth" });
  }, [messages, phase]);

  React.useEffect(() => {
    return () => {
      if (analysingTimer.current) clearTimeout(analysingTimer.current);
    };
  }, []);

  const question = QUESTIONS[Math.min(step, QUESTIONS.length - 1)];
  const answeredCount = Object.keys(answers).length;
  const progress = phase === "chat" ? (answeredCount / QUESTIONS.length) * 100 : 100;

  const finishConversation = (finalAnswers: Record<string, string>) => {
    setPhase("analyzing");
    analysingTimer.current = setTimeout(() => {
      setResult(buildResult(finalAnswers));
      setPhase("result");
    }, 1400);
  };

  const submitAnswer = (raw: string) => {
    const value = raw.trim();
    if (!value || phase !== "chat") return;
    const current = QUESTIONS[step];
    const normalized = current.parse ? current.parse(value) || value : value;
    const nextAnswers = { ...answers, [current.key]: normalized };
    setMessages((prev) => [...prev, { author: "user", text: value }]);
    setAnswers(nextAnswers);
    setInput("");
    if (step + 1 < QUESTIONS.length) {
      setStep(step + 1);
      // Bot immediately asks the following question.
      setMessages((prev) => [...prev, { author: "bot", text: `${QUESTIONS[step + 1].question} ${QUESTIONS[step + 1].hint}` }]);
    } else {
      finishConversation(nextAnswers);
    }
  };

  const createLead = async () => {
    if (!result) return;
    const lead = buildLead(result);
    const supabase = getSupabase();
    if (supabase) {
      try {
        await supabase.from("leads").insert({
          status: lead.status,
          title: lead.title,
          industry: lead.industry,
          pain: lead.pain,
          budget: lead.budget,
          constraints: lead.constraints,
          baseline: lead.baseline,
          target_kpis: lead.target_kpis,
          diagnostic_profile: lead.diagnostic_profile,
          generated_by: lead.generated_by,
        });
      } catch {
        // Table may not be provisioned — the local event keeps the demo flowing.
      }
    }
    emitLeadCreated(lead);
    setSnack(`Черновик заявки создан: «${lead.title}»`);
  };

  const renderSuggestionRow = () => (
    <Box sx={{ display: "flex", gap: 1, pb: 1, overflowX: "auto", flexShrink: 0 }}>
      {question.suggestions.map((s) => (
        <Chip
          key={s}
          label={s}
          size="small"
          variant="outlined"
          onClick={() => setInput(s)}
          sx={{ flexShrink: 0, cursor: "pointer", borderColor: alpha(tokens.primary, 0.4) }}
        />
      ))}
    </Box>
  );

  return (
    <>
      <Dialog
        open={open}
        onClose={onClose}
        fullScreen={isMobile}
        maxWidth="sm"
        fullWidth
        aria-labelledby="ai-diagnostics-title"
      >
        <Box sx={{ display: "flex", flexDirection: "column", height: isMobile ? "100vh" : "min(720px, 86vh)" }}>
          {/* Header */}
          <Stack direction="row" spacing={1.5} sx={{alignItems: "center",  p: 2, pb: 1.5 }}>
            <Box
              sx={{
                width: 42,
                height: 42,
                borderRadius: "14px",
                display: "grid",
                placeItems: "center",
                background: `linear-gradient(135deg, ${tokens.primary}, ${tokens.secondary})`,
                color: contrastOn(tokens.secondary),
                flexShrink: 0,
              }}
            >
              <SmartToyRoundedIcon />
            </Box>
            <Box sx={{ minWidth: 0, flex: 1 }}>
              <Typography id="ai-diagnostics-title" variant="subtitle1" sx={{ fontWeight: 700, lineHeight: 1.2 }}>
                AI-диагностика
              </Typography>
              <Typography variant="caption" color="text.secondary">
                {phase === "result" ? "Готово · черновик ТЗ и KPI" : `Шаг ${Math.min(answeredCount + 1, QUESTIONS.length)} из ${QUESTIONS.length} · черновик ТЗ`}
              </Typography>
            </Box>
            {(phase === "result") && (
              <Button size="small" startIcon={<RestartAltRoundedIcon />} onClick={() => setOpenReset()}>
                Заново
              </Button>
            )}
            <IconButton onClick={onClose} aria-label="Закрыть">
              <CloseRoundedIcon />
            </IconButton>
          </Stack>
          <LinearProgress variant="determinate" value={progress} sx={{ height: 4, flexShrink: 0 }} />

          {/* Body */}
          {phase === "chat" && (
            <Box ref={chatRef} sx={{ flex: 1, overflowY: "auto", px: 2, py: 1.5, display: "flex", flexDirection: "column", gap: 1.5 }}>
              {messages.map((m, i) => (
                <Box
                  key={i}
                  sx={{
                    alignSelf: m.author === "user" ? "flex-end" : "flex-start",
                    maxWidth: "85%",
                    px: 1.75,
                    py: 1.25,
                    borderRadius: m.author === "user" ? "16px 16px 4px 16px" : "16px 16px 16px 4px",
                    bgcolor: m.author === "user" ? alpha(tokens.primary, 0.14) : tokens.surfaceContainer,
                    color: "text.primary",
                  }}
                >
                  <Typography variant="body2" sx={{ whiteSpace: "pre-wrap" }}>
                    {m.text}
                  </Typography>
                </Box>
              ))}
            </Box>
          )}

          {phase === "analyzing" && (
            <Stack sx={{ flex: 1, alignItems: "center", justifyContent: "center", gap: 2, px: 3 }}>
              <CircularProgress size={44} thickness={3.5} />
              <Typography variant="body1" sx={{ fontWeight: 600 }}>
                Анализирую ответы…
              </Typography>
              <Typography variant="body2" color="text.secondary" align="center">
                Собираю черновик ТЗ, подбираю целевые KPI и критерии приёмки
              </Typography>
            </Stack>
          )}

          {phase === "result" && result && (
            <Box sx={{ flex: 1, overflowY: "auto", px: 2, py: 1.5, display: "flex", flexDirection: "column", gap: 2 }}>
              <Alert severity="info" variant="outlined" sx={{ borderRadius: 3 }}>
                Демо-режим: результат синтетический и не является офертой. Черновик можно опубликовать и доработать.
              </Alert>

              <Stack spacing={0.75}>
                <Typography variant="overline" color="text.secondary">Отрасль</Typography>
                <Typography variant="body1" sx={{ fontWeight: 600 }}>{result.industry}</Typography>
              </Stack>

              <Stack spacing={0.75}>
                <Typography variant="overline" color="text.secondary">Боль / процесс</Typography>
                <Typography variant="body2">{result.pain}</Typography>
              </Stack>

              <Stack spacing={0.75}>
                <Typography variant="overline" color="text.secondary">Ограничения по данным</Typography>
                <Box sx={{ display: "flex", gap: 1, flexWrap: "wrap" }}>
                  <Chip size="small" label={result.constraintsText} variant="outlined" />
                  {result.anonymizationRequired && <Chip size="small" color="warning" label="Обезличивание обязательно" />}
                </Box>
              </Stack>

              <Divider />

              <Stack spacing={1}>
                <Typography variant="overline" color="text.secondary">Целевые KPI (вес приёмки)</Typography>
                {result.targetKpis.map((kpi) => (
                  <Stack key={kpi.code} direction="row" spacing={1} sx={{ alignItems: "center" }}>
                    <CheckCircleOutlineRoundedIcon fontSize="small" sx={{ color: tokens.success }} />
                    <Typography variant="body2" sx={{ flex: 1 }}>
                      {kpi.name}: <b>{kpi.target} {kpi.unit === "f1" ? "(F1)" : kpi.unit}</b>
                    </Typography>
                    {typeof kpi.weight === "number" && (
                      <Chip size="small" label={`вес ${(kpi.weight * 100).toFixed(0)}%`} sx={{ bgcolor: tokens.surfaceContainerHigh }} />
                    )}
                  </Stack>
                ))}
              </Stack>

              <Stack spacing={0.75}>
                <Typography variant="overline" color="text.secondary">Ожидаемый эффект</Typography>
                <Typography variant="body2">{result.kpiText}</Typography>
              </Stack>

              <Stack spacing={0.75}>
                <Typography variant="overline" color="text.secondary">Черновик ТЗ</Typography>
                <Box sx={{ p: 1.75, borderRadius: 3, bgcolor: tokens.surfaceContainer }}>
                  <Typography variant="body2" sx={{ whiteSpace: "pre-wrap" }}>{result.draftTz}</Typography>
                </Box>
              </Stack>

              <Stack direction={{ xs: "column", sm: "row" }} spacing={1} sx={{ alignItems: { sm: "center" }, justifyContent: "space-between" }}>
                <Typography variant="h6" sx={{ fontWeight: 700 }}>
                  Бюджет пилота: {money(result.budget)}
                </Typography>
                <Typography variant="caption" color="text.secondary">эскроу · 3 транша</Typography>
              </Stack>
            </Box>
          )}

          {/* Footer */}
          {phase === "chat" && (
            <Box sx={{ p: 2, pt: 1, flexShrink: 0 }}>
              {renderSuggestionRow()}
              <Stack direction="row" spacing={1} sx={{ alignItems: "flex-end" }}>
                <TextField
                  fullWidth
                  multiline
                  maxRows={3}
                  size="small"
                  value={input}
                  onChange={(e) => setInput(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter" && !e.shiftKey) {
                      e.preventDefault();
                      submitAnswer(input);
                    }
                  }}
                  placeholder={question.placeholder}
                  slotProps={{
                    input: {
                      endAdornment: (
                        <InputAdornment position="end" sx={{ mb: "2px" }}>
                          <IconButton
                            color="primary"
                            disabled={!input.trim()}
                            onClick={() => submitAnswer(input)}
                            aria-label="Отправить ответ"
                          >
                            <SendRoundedIcon />
                          </IconButton>
                        </InputAdornment>
                      ),
                    },
                  }}
                />
              </Stack>
            </Box>
          )}

          {phase === "result" && (
            <Stack direction="row" spacing={1} sx={{ p: 2, pt: 1.5, flexShrink: 0 }}>
              <Button fullWidth variant="contained" startIcon={<CheckCircleOutlineRoundedIcon />} onClick={createLead} sx={{ py: 1.2 }}>
                Создать черновик заявки
              </Button>
              <Button fullWidth variant="outlined" onClick={onClose}>
                Закрыть
              </Button>
            </Stack>
          )}
        </Box>
      </Dialog>

      <Snackbar
        open={snack !== null}
        autoHideDuration={4000}
        onClose={() => setSnack(null)}
        message={snack ?? ""}
        anchorOrigin={{ vertical: "bottom", horizontal: "center" }}
      />
    </>
  );

  function setOpenReset() {
    setStep(0);
    setPhase("chat");
    setInput("");
    setAnswers({});
    setResult(null);
    setMessages([
      { author: "bot", text: `Начнём заново. ${QUESTIONS[0].question} ${QUESTIONS[0].hint}` },
    ]);
  }
}