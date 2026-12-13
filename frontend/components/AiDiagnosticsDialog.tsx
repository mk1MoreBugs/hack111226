"use client";

import * as React from "react";
import { usePathname } from "next/navigation";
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
import SaveRoundedIcon from "@mui/icons-material/SaveRounded";
import SmartToyRoundedIcon from "@mui/icons-material/SmartToyRounded";
import RestartAltRoundedIcon from "@mui/icons-material/RestartAltRounded";
import CheckCircleOutlineRoundedIcon from "@mui/icons-material/CheckCircleOutlineRounded";
import AutoAwesomeRoundedIcon from "@mui/icons-material/AutoAwesomeRounded";
import { emitLeadSaved, emitOpenMatching } from "@/lib/events";
import { money } from "@/lib/format";
import { publishLeadInDb, saveDiagnosticLead, type SavedLead } from "@/lib/leads";
import {
  applyDiagnosticSummary,
  buildDiagnosticResult,
  DIAGNOSTIC_QUESTIONS,
  MAX_ANSWER_CHARS,
  type DiagnosticAnswers,
  type DiagnosticResult,
} from "@/lib/diagnostics";
import { fetchDiagnosticSummary } from "@/lib/diagnosticsSummary";
import { FIRST_QUESTION_BY_ROLE, roleFromPathname, type DemoRole } from "@/lib/diagnosticsRoles";
import type { LeadStatus } from "@/lib/types";
import { contrastOn, tonal, useTokens } from "@/lib/theme";
import { scalePx } from "@/lib/layout";

type Phase = "chat" | "analyzing" | "result";

/** Минимум, который пользователь видит экран анализа: мгновенный ответ выглядит как сбой. */
const ANALYZING_MIN_MS = 900;

const pause = (ms: number) => new Promise<void>((resolve) => setTimeout(resolve, ms));

interface ChatMessage {
  author: "bot" | "user";
  text: string;
}

interface AiDiagnosticsDialogProps {
  open: boolean;
  onClose: () => void;
  /** Персона для первого вопроса; по умолчанию выводится из `pathname`. */
  role?: DemoRole;
}

export default function AiDiagnosticsDialog({ open, onClose, role: roleProp }: AiDiagnosticsDialogProps) {
  const theme = useTheme();
  const tokens = useTokens();
  const isMobile = useMediaQuery(theme.breakpoints.down("sm"));
  const pathname = usePathname();

  const role = roleProp ?? roleFromPathname(pathname);
  // Первый вопрос зависит от роли, остальные восемь общие — индекс шага идёт по этому массиву.
  const questions = React.useMemo(
    () => [FIRST_QUESTION_BY_ROLE[role], ...DIAGNOSTIC_QUESTIONS.slice(1)],
    [role],
  );
  const prompt = (index: number): string => {
    const item = questions[Math.min(index, questions.length - 1)];
    return `${item.question} ${item.hint}`;
  };

  const [step, setStep] = React.useState(0);
  const [phase, setPhase] = React.useState<Phase>("chat");
  const [input, setInput] = React.useState("");
  const [answers, setAnswers] = React.useState<DiagnosticAnswers>({});
  const [messages, setMessages] = React.useState<ChatMessage[]>(() => [
    {
      author: "bot",
      text: `Здравствуйте! Я помогу выбрать ИИ-технологию под вашу цель и KPI. ${questions.length} вопросов — и у вас готовый черновик ТЗ с бюджетом внедрения. ${prompt(0)}`,
    },
  ]);
  const [result, setResult] = React.useState<DiagnosticResult | null>(null);
  const [saved, setSaved] = React.useState<SavedLead | null>(null);
  const [saving, setSaving] = React.useState<LeadStatus | null>(null);
  /** Последний вопрос пропущен: после анализа окно не показывает результат, а сразу уходит в подбор. */
  const [autoMatching, setAutoMatching] = React.useState(false);
  const [snack, setSnack] = React.useState<string | null>(null);
  const chatRef = React.useRef<HTMLDivElement>(null);
  const inputRef = React.useRef<HTMLInputElement>(null);
  /** Шаг, ответ на который уже принят: защищает от двойного клика по снипету и клика + Enter. */
  const answeredStep = React.useRef<number | null>(null);

  React.useEffect(() => {
    chatRef.current?.scrollTo({ top: chatRef.current.scrollHeight, behavior: "smooth" });
  }, [messages, phase]);

  const isLastQuestion = step >= questions.length - 1;
  const question = questions[Math.min(step, questions.length - 1)];
  const answeredCount = Object.keys(answers).length;
  const progress = phase === "chat" ? (answeredCount / questions.length) * 100 : 100;
  const sent = saved?.lead.status === "published";

  const persistResult = async (
    target: DiagnosticResult,
    status: LeadStatus,
  ): Promise<SavedLead | null> => {
    if (saving) return null;
    setSaving(status);
    let outcome: SavedLead;
    if (saved && status === "draft") {
      // Draft already stored — avoid a duplicate lead, just re-emit for the cabinet.
      outcome = saved;
    } else if (saved) {
      outcome = await publishLeadInDb(saved.lead);
    } else {
      outcome = await saveDiagnosticLead(target, messages, status);
    }
    setSaved(outcome);
    setSaving(null);
    emitLeadSaved(outcome.lead, outcome.persisted);
    if (status === "published") {
      setSnack(
        outcome.persisted
          ? `Заявка «${outcome.lead.title}» отправлена — исполнители увидят её в ленте`
          : `Заявка «${outcome.lead.title}» отправлена локально (демо-режим: БД недоступна)`,
      );
      // Публикация завершает диагностику: закрываем окно и сразу переходим к подбору.
      if (outcome.persisted) {
        emitOpenMatching(outcome.lead);
        onClose();
      }
    } else {
      setSnack(
        outcome.persisted
          ? `Черновик «${outcome.lead.title}» сохранён в личном кабинете`
          : `Черновик «${outcome.lead.title}» сохранён локально (демо-режим: БД недоступна)`,
      );
    }
    return outcome;
  };

  const finishConversation = async (finalAnswers: DiagnosticAnswers, skipToMatching = false) => {
    setAutoMatching(skipToMatching);
    setPhase("analyzing");
    // Запрос к LLM уходит на FastAPI; `null` — модель недоступна или ответила не 2xx,
    // тогда остаётся детерминированный результат (старая схема).
    const [summary] = await Promise.all([
      fetchDiagnosticSummary(finalAnswers),
      pause(ANALYZING_MIN_MS),
    ]);
    const nextResult = applyDiagnosticSummary(buildDiagnosticResult(finalAnswers), summary);
    setResult(nextResult);
    if (!skipToMatching) {
      setPhase("result");
      return;
    }
    // Последний вопрос пропущен пустым Enter: не показываем результат — публикуем и уходим в подбор.
    const outcome = await persistResult(nextResult, "published");
    if (!outcome?.persisted) setPhase("result");
  };

  const submitAnswer = (raw: string) => {
    const value = raw.trim();
    if (phase !== "chat") return;
    // Пустой ответ допустим только на последнем (необязательном) вопросе.
    if (!value && !isLastQuestion) return;
    if (answeredStep.current === step) return;
    answeredStep.current = step;
    setInput("");
    if (!value) {
      void finishConversation(answers, true);
      return;
    }
    const current = questions[step];
    const normalized = current.parse ? current.parse(value) || value : value;
    const nextAnswers: DiagnosticAnswers = { ...answers, [current.key]: normalized };
    setMessages((prev) => [...prev, { author: "user", text: value }]);
    setAnswers(nextAnswers);
    if (step + 1 < questions.length) {
      setStep(step + 1);
      // Bot immediately asks the following question.
      setMessages((prev) => [...prev, { author: "bot", text: prompt(step + 1) }]);
      window.requestAnimationFrame(() => inputRef.current?.focus());
    } else {
      void finishConversation(nextAnswers);
    }
  };

  /** Enter works even when the focus sits on a suggestion chip or the send button. */
  const handleDialogKeyDown = (event: React.KeyboardEvent) => {
    if (event.key !== "Enter" || event.shiftKey || event.nativeEvent.isComposing) return;
    const target = event.target as HTMLElement | null;
    if (target && ["INPUT", "TEXTAREA", "BUTTON", "A"].includes(target.tagName)) return;
    // На последнем вопросе пустой Enter означает «пропустить».
    if (!input.trim() && !isLastQuestion) return;
    event.preventDefault();
    submitAnswer(input);
  };

  const handleSave = (status: LeadStatus) => {
    if (!result) return;
    void persistResult(result, status);
  };

  return (
    <>
      <Dialog
        open={open}
        onClose={onClose}
        fullScreen={isMobile}
        // sm (600px) → md (900px): окно в 1.5 раза шире.
        maxWidth="md"
        fullWidth
        aria-labelledby="ai-diagnostics-title"
      >
        <Box
          onKeyDown={handleDialogKeyDown}
          sx={{ display: "flex", flexDirection: "column", height: isMobile ? "100vh" : "min(1140px, 94vh)" }}
        >
          {/* Header */}
          <Stack direction="row" spacing={1.5} sx={{ alignItems: "center", p: 2, pb: 1.5 }}>
            <Box
              sx={{
                width: scalePx(42),
                height: scalePx(42),
                borderRadius: "18px",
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
                {phase === "result"
                  ? "Готово · технологии, KPI, черновик ТЗ и бюджет"
                  : `Шаг ${Math.min(answeredCount + 1, questions.length)} из ${questions.length} · цель → KPI → технологии`}
              </Typography>
            </Box>
            {phase === "result" && (
              <Button
                size="small"
                startIcon={<RestartAltRoundedIcon />}
                onClick={resetDialog}
                sx={{ minHeight: 24, py: 0.25 }}
              >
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

              {question.suggestions.length > 0 && (
                <Stack
                  direction="row"
                  sx={{
                    justifyContent: "center",
                    flexWrap: "wrap",
                    gap: 1.25,
                    pt: 0.5,
                  }}
                >
                  {/* Снипет — готовый ответ: клик уходит тем же путём, что Enter и кнопка отправки. */}
                  {question.suggestions.map((s) => (
                    <Chip
                      key={s}
                      label={s}
                      variant="outlined"
                      onClick={() => submitAnswer(s)}
                      sx={{
                        cursor: "pointer",
                        borderColor: alpha(tokens.primary, 0.4),
                        fontSize: "0.8625rem",
                        height: "auto",
                        "& .MuiChip-label": { px: 1.5, py: 0.95 },
                      }}
                    />
                  ))}
                </Stack>
              )}
            </Box>
          )}

          {phase === "analyzing" && (
            <Stack sx={{ flex: 1, alignItems: "center", justifyContent: "center", gap: 2, px: 3 }}>
              <CircularProgress size={44} thickness={3.5} />
              <Typography variant="body1" sx={{ fontWeight: 600 }}>
                Анализирую ответы…
              </Typography>
              <Typography variant="body2" color="text.secondary" align="center">
                {autoMatching
                  ? "Собираю ТЗ и бюджет — сразу после этого откроется подбор исполнителей."
                  : "Подбираю ИИ-технологии под боль и цель, собираю KPI и ожидаемый эффект."}
              </Typography>
            </Stack>
          )}

          {phase === "result" && result && (
            <Box sx={{ flex: 1, overflowY: "auto", px: 2, py: 1.5, display: "flex", flexDirection: "column", gap: 2 }}>
              <Alert severity="info" variant="outlined" sx={{ borderRadius: 3 }}>
                Диагностика — это черновик: технологии подобраны по вашей боли и KPI. Проверьте результат и отправьте
                заявку исполнителям или сохраните как черновик.
              </Alert>

              {saved && (
                <Alert
                  severity={saved.persisted ? "success" : "warning"}
                  variant="outlined"
                  sx={{ borderRadius: 3 }}
                >
                  {saved.lead.status === "published"
                    ? saved.persisted
                      ? "Заявка опубликована: исполнители видят её в ленте."
                      : "Заявка отправлена локально — база недоступна, данные живут до перезагрузки."
                    : saved.persisted
                      ? "Черновик сохранён в личном кабинете — его можно отправить в любой момент."
                      : "Черновик сохранён локально — база недоступна, данные живут до перезагрузки."}
                </Alert>
              )}

              <Stack direction="row" spacing={0.75} sx={{ flexWrap: "wrap", gap: 0.75 }}>
                <Chip size="small" label={result.role} sx={{ bgcolor: tonal(tokens.primary, 0.12), color: tokens.primary, fontWeight: 600 }} />
                <Chip size="small" variant="outlined" label={result.industry} />
                {result.compliance.map((item) => (
                  <Chip key={item} size="small" variant="outlined" label={item} />
                ))}
                {result.anonymizationRequired && <Chip size="small" color="warning" label="Обезличивание" />}
              </Stack>

              <ResultSection title="Цель на 6–12 месяцев">
                <Typography variant="body1" sx={{ fontWeight: 600 }}>
                  {result.goal}
                </Typography>
              </ResultSection>

              <ResultSection title="Боль / процесс">
                <Typography variant="body2">{result.pain}</Typography>
              </ResultSection>

              <ResultSection title="Как устроено сейчас">
                <Typography variant="body2">{result.baselineText}</Typography>
              </ResultSection>

              <ResultSection title="Данные и системы">
                <Typography variant="body2">{result.dataText}</Typography>
                  </ResultSection>

              <ResultSection title="Ограничения">
                <Typography variant="body2">{result.constraintsText}</Typography>
              </ResultSection>

              <Divider />

              <ResultSection title="Рекомендуемые ИИ-технологии">
                <Stack spacing={1}>
                  {result.technologies.map((tech, index) => (
                    <Box
                      key={tech.code}
                      sx={{ p: 1.5, borderRadius: 3, bgcolor: tonal(tokens.secondary, 0.1), border: `1px solid ${alpha(tokens.secondary, 0.22)}` }}
                    >
                      <Stack direction="row" spacing={1} sx={{ alignItems: "center", mb: 0.5 }}>
                        <AutoAwesomeRoundedIcon fontSize="small" sx={{ color: tokens.secondary }} />
                        <Typography variant="subtitle2" sx={{ fontWeight: 700 }}>
                          {index + 1}. {tech.name}
                        </Typography>
                      </Stack>
                      <Typography variant="body2" color="text.secondary">
                        {tech.why}
                      </Typography>
                    </Box>
                  ))}
                </Stack>
              </ResultSection>

              <ResultSection title="Целевые KPI">
                <Stack spacing={1}>
                  {result.targetKpis.map((kpi) => (
                    <Stack key={kpi.code} direction="row" spacing={1} sx={{ alignItems: "center" }}>
                      <CheckCircleOutlineRoundedIcon fontSize="small" sx={{ color: tokens.success }} />
                      <Typography variant="body2" sx={{ flex: 1 }}>
                        {kpi.name}: <b>{kpi.target} {kpi.unit === "f1" ? "(F1)" : kpi.unit}</b>
                      </Typography>
                    </Stack>
                  ))}
                </Stack>
              </ResultSection>

              <ResultSection title="Ожидаемый эффект">
                <Typography variant="body2">{result.expectedEffect}</Typography>
              </ResultSection>

              <ResultSection title="Черновик ТЗ">
                {/* Редактируемое поле: правка сразу уходит в `draft_tz` при сохранении заявки. */}
                <TextField
                  fullWidth
                  multiline
                  minRows={6}
                  maxRows={18}
                  value={result.draftTz}
                  onChange={(event) => setResult((prev) => (prev ? { ...prev, draftTz: event.target.value } : prev))}
                  disabled={saved !== null}
                  placeholder="Цель, процесс, данные, технологии, критерий приёмки — в свободной форме"
                  helperText={
                    saved
                      ? "Черновик уже сохранён — чтобы править, нажмите «Заново» в шапке."
                      : "Можно править перед отправкой: текст уходит в заявку как есть."
                  }
                  sx={{
                    "& .MuiOutlinedInput-root": {
                      alignItems: "flex-start",
                      borderRadius: 3,
                      bgcolor: tokens.surfaceContainer,
                      fontSize: "0.9rem",
                      lineHeight: 1.55,
                    },
                  }}
                />
              </ResultSection>

              <Stack direction={{ xs: "column", sm: "row" }} spacing={1} sx={{ alignItems: { sm: "center" }, justifyContent: "space-between" }}>
                <Typography variant="h6" sx={{ fontWeight: 700 }}>
                  Бюджет внедрения: {money(result.budget)}
                </Typography>
                <Typography variant="caption" color="text.secondary">
                  эскроу · транши по приёмке KPI
                </Typography>
              </Stack>
            </Box>
          )}

          {/* Footer */}
          {phase === "chat" && (
            <Box sx={{ p: 2, pt: 1, flexShrink: 0 }}>
              <Typography variant="caption" color="text.secondary" sx={{ display: "block", mb: 0.75 }}>
                {isLastQuestion
                  ? "Вопрос необязательный: нажмите Enter, чтобы пропустить его и сразу перейти к подбору исполнителей."
                  : question.suggestions.length > 0
                    ? "Выберите вариант выше — ответ уйдёт сразу. Или напишите свой: Enter отправляет сообщение."
                    : "Здесь ответ только своими словами: напишите и нажмите Enter."}
              </Typography>
              <Stack direction="row" spacing={1} sx={{ alignItems: "flex-end" }}>
                <TextField
                  inputRef={inputRef}
                  fullWidth
                  multiline
                  maxRows={3}
                  size="small"
                  value={input}
                  onChange={(e) => setInput(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
                      e.preventDefault();
                      submitAnswer(input);
                    }
                  }}
                  placeholder={question.placeholder}
                  slotProps={{
                    htmlInput: { maxLength: MAX_ANSWER_CHARS },
                    input: {
                      endAdornment: (
                        <InputAdornment position="end" sx={{ mb: "2px" }}>
                          <IconButton
                            color="primary"
                            disabled={!input.trim() && !isLastQuestion}
                            onClick={() => submitAnswer(input)}
                            aria-label={isLastQuestion ? "Пропустить вопрос" : "Отправить ответ"}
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
            <Stack direction={{ xs: "column", sm: "row" }} spacing={1} sx={{ p: 2, pt: 1.5, flexShrink: 0 }}>
              <Button
                fullWidth
                variant="outlined"
                startIcon={saving === "draft" ? <CircularProgress size={18} color="inherit" /> : <SaveRoundedIcon />}
                disabled={saving !== null || saved !== null}
                onClick={() => void handleSave("draft")}
                sx={{ py: 1.2 }}
              >
                {saved ? "Черновик сохранён" : "Сохранить черновик"}
              </Button>
              <Button
                fullWidth
                variant="contained"
                startIcon={saving === "published" ? <CircularProgress size={18} color="inherit" /> : <SendRoundedIcon />}
                disabled={saving !== null || sent}
                onClick={() => void handleSave("published")}
                sx={{ py: 1.2 }}
              >
                {sent ? "Заявка отправлена" : "Отправить заявку"}
              </Button>
              <Button onClick={onClose} sx={{ flexShrink: 0, minHeight: 35, py: 0.5 }}>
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

  function resetDialog() {
    setStep(0);
    setPhase("chat");
    setInput("");
    setAnswers({});
    setResult(null);
    setSaved(null);
    setSaving(null);
    setAutoMatching(false);
    answeredStep.current = null;
    setMessages([{ author: "bot", text: `Начнём заново. ${prompt(0)}` }]);
    window.requestAnimationFrame(() => inputRef.current?.focus());
  }
}

function ResultSection({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <Stack spacing={0.75}>
      <Typography variant="overline" color="text.secondary" sx={{ lineHeight: 1.4 }}>
        {title}
      </Typography>
      {children}
    </Stack>
  );
}
