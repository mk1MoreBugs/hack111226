import type { Kpi } from "./types";

/**
 * AI-diagnostics domain: the questionnaire a decision maker (CFO / COO / CCO) goes
 * through and the deterministic profile built from the answers. Pure functions only —
 * persistence lives in `lib/leads.ts`, rendering in the dialog component.
 */

export type QuestionKey =
  | "role"
  | "industry"
  | "goal"
  | "pain"
  | "baseline"
  | "data"
  | "constraints"
  | "kpis"
  | "extra"
  | "budget";

export type DiagnosticAnswers = Partial<Record<QuestionKey, string>>;

/** Максимум символов в свободном ответе ЛПР: совпадает с `max_length` схем шлюза. */
export const MAX_ANSWER_CHARS = 8_000;

export interface DiagnosticQuestion {
  key: QuestionKey;
  question: string;
  hint: string;
  placeholder: string;
  suggestions: string[];
  /** Optional normaliser for answers that must be stored in a canonical form (budget). */
  parse?: (raw: string) => string;
}

export const DIAGNOSTIC_QUESTIONS: DiagnosticQuestion[] = [
  {
    key: "role",
    question: "Кто вы в компании и за что отвечаете?",
    hint: "Финансовый директор считает эффект в деньгах, операционный — в сроках, коммерческий — в выручке.",
    placeholder: "Например: финансовый директор",
    suggestions: [
      "Финансовый директор",
      "Операционный директор",
      "Коммерческий директор",
      "Генеральный директор (CEO)",
      "Директор по информационным технологиям (IT-директор)",
    ],
  },
  {
    key: "industry",
    question: "Чем занимается компания и сколько в ней людей?",
    hint: "Отрасль и масштаб определяют реалистичный бюджет внедрения и пул исполнителей.",
    placeholder: "Например: оптовая торговля стройматериалами, 85 сотрудников",
    suggestions: [
      "Оптовая торговля",
      "Производство",
      "Розничная и интернет-торговля (e-commerce)",
      "Логистика и доставка",
      "Строительство и монтаж",
      "Услуги для бизнеса (B2B)",
      "Медицина / клиники",
    ],
  },
  {
    key: "goal",
    question: "Какая цель стоит на ближайшие 6–12 месяцев?",
    hint: "Бизнес-цель важнее технологии: ИИ-инструмент подберём под неё, а не наоборот.",
    placeholder: "Например: снизить себестоимость обработки заказа на 20%",
    suggestions: [
      "Снизить операционные издержки",
      "Ускорить обработку заявок",
      "Поднять маржу на сделку",
      "Сократить отток клиентов",
      "Разгрузить менеджеров от рутины",
      "Ускорить сбор дебиторки",
    ],
  },
  {
    key: "pain",
    question: "Где сейчас теряете деньги и время?",
    hint: "Опишите конкретный процесс: кто делает, сколько это занимает, где возникают ошибки.",
    placeholder: "Например: 4 менеджера по 3 часа в день сводят прайсы поставщиков в Excel",
    suggestions: [
      "Сметы готовим 2–3 дня, сделки уходят к конкурентам",
      "Накладные и счета вводим вручную из PDF-документов и сканов",
      "Закупки вручную сравнивают предложения поставщиков",
      "Не понимаем, что закупать: дефицит и неликвиды на складе",
      "Дебиторка растёт: не видим, кому не давать отсрочку",
      "Поддержка не успевает: 60% обращений — типовые вопросы",
    ],
  },
  {
    key: "baseline",
    question: "Как процесс устроен сейчас и сколько он стоит?",
    hint: "Числа нужны для расчёта эффекта: люди, часы, доля ошибок, потери на сделках.",
    placeholder: "Например: 3 человека, 60 часов в неделю, 8% ошибок в ценах",
    suggestions: [
      "3–5 человек, 40–80 часов в неделю",
      "1–2 человека, до 20 часов в неделю",
      "Ошибки в 5–10% документов",
      "Теряем ~10% заявок из-за скорости ответа",
    ],
  },
  {
    key: "data",
    question: "Какие данные и системы уже есть в компании?",
    hint: "Наличие данных и доступ к ним определяют, что реально внедрить за 6–8 недель.",
    placeholder: "Например: 1С:УТ, Excel с прайсами, история заказов за 3 года",
    suggestions: [
      "1С (Управление торговлей / ERP / Бухгалтерия)",
      "CRM-система: Битрикс24 или amoCRM",
      "Excel и Google Sheets",
      "Сканы и PDF-документы",
      "Почта и переписка с клиентами",
      "Структурированных данных почти нет",
    ],
  },
  {
    key: "constraints",
    question: "Какие ограничения и требования нужно учесть?",
    hint: "Комплаенс и ИБ чаще всего определяют архитектуру: облако или свой контур.",
    placeholder: "Например: персональные данные клиентов, нельзя выносить в облако",
    suggestions: [
      "152-ФЗ о персональных данных",
      "Нужно обезличивание данных",
      "Только в собственном контуре (on-premise), свой сервер",
      "Согласование с ИБ и юристами",
      "Импортозамещение, реестр российского ПО",
      "Жёстких ограничений нет",
    ],
  },
  {
    key: "kpis",
    question: "Какой измеримый KPI должен улучшиться?",
    hint: "По этому KPI принимаем внедрение: фиксируем план/факт и выпускаем транш из эскроу.",
    placeholder: "Например: время подготовки КП с 3 дней до 4 часов",
    suggestions: [
      "Время обработки −50%",
      "Стоимость обработки документа −40%",
      "Ошибки в документах ≤ 2%",
      "Конверсия коммерческих предложений +15%",
      "Точность (F1-мера) ≥ 0.9",
    ],
  },
  {
    key: "budget",
    question: "Какой бюджет готовы выделить на внедрение?",
    hint: "Бюджет лежит в эскроу и уходит траншами: оплата только после приёмки KPI.",
    placeholder: "Например: 600000",
    suggestions: ["300 000 ₽", "600 000 ₽", "900 000 ₽", "1 200 000 ₽", "Бюджет неизвестен"],
    parse: (raw) => raw.replace(/[^\d]/g, ""),
  },
  {
    // Вопрос без снипетов: ответ только текстом с клавиатуры, чтобы ЛПР мог
    // описать контекст, которого нет в закрытых формулировках выше.
    key: "extra",
    question: "Что ещё важно учесть, чего не было в вопросах выше?",
    hint: "Напишите своими словами — это уйдёт в ТЗ. Вопрос необязательный: если добавить нечего, просто нажмите Enter.",
    placeholder: "Например: с марта переходим на новую ERP, нужен перенос истории за 3 года",
    suggestions: [],
  },
];

export interface AiTechnology {
  code: string;
  name: string;
  why: string;
}

const DEFAULT_BUDGET = 600_000;

const DEFAULT_TECHNOLOGY: AiTechnology = {
  code: "llm_assistant",
  name: "LLM-ассистент по внутренним процессам",
  why: "Самое быстрое внедрение: ассистент отвечает по регламентам и данным компании и снимает рутину с менеджеров.",
};

/**
 * The core promise of the diagnostics: the business has a goal and a KPI but does not
 * know which AI technology to adopt, so we map the described pain to 1–3 candidates.
 */
const TECHNOLOGY_RULES: { pattern: RegExp; technology: AiTechnology }[] = [
  {
    pattern: /кп|смет|прайс|коммерческ|предложени/i,
    technology: {
      code: "rag_llm",
      name: "LLM-ассистент с RAG по прайсу и каталогу",
      why: "Собирает КП и сметы по вашим документам и ценам: каждый пункт со ссылкой на источник, без выдуманных позиций.",
    },
  },
  {
    pattern: /накладн|счет|счёт|pdf|скан|документ|ввод|первичк/i,
    technology: {
      code: "ocr",
      name: "OCR и извлечение реквизитов",
      why: "Распознаёт сканы и PDF, переносит данные в 1С и сверяет с заказом — без ручного ввода и опечаток.",
    },
  },
  {
    pattern: /обращени|поддержк|типов|тикет|вопрос/i,
    technology: {
      code: "classification",
      name: "Классификация обращений с подсказкой оператору",
      why: "Маршрутизирует тикеты и предлагает готовый ответ: меньше времени на обработку, меньше неверных очередей.",
    },
  },
  {
    pattern: /закуп|поставщик|сравн|услов/i,
    technology: {
      code: "document_compare",
      name: "Сверка документов и коммерческих предложений",
      why: "Сопоставляет позиции, единицы измерения и условия поставщиков и подсвечивает расхождения.",
    },
  },
  {
    pattern: /дефицит|неликвид|запас|склад|спрос|поставк/i,
    technology: {
      code: "demand_forecast",
      name: "Прогноз спроса по номенклатуре",
      why: "Считает спрос по истории продаж и сезонности, снижает out-of-stock и замороженные остатки.",
    },
  },
  {
    pattern: /дебитор|отсрочк|платеж|платёж|оплат/i,
    technology: {
      code: "payment_scoring",
      name: "Скоринг платёжной дисциплины",
      why: "Оценивает риск просрочки по истории и предлагает лимит отсрочки для клиента.",
    },
  },
  {
    pattern: /отток|удержан|лояльн/i,
    technology: {
      code: "churn_scoring",
      name: "Скоринг оттока клиентов",
      why: "Находит клиентов с риском ухода и подсказывает, кому звонить в первую очередь.",
    },
  },
  {
    pattern: /марж|себесто|издержк|стоимост/i,
    technology: {
      code: "unit_economics",
      name: "Аналитика юнит-экономики на LLM и BI",
      why: "Сводит 1С и Excel, показывает, на каких сделках и SKU теряется маржа.",
    },
  },
  {
    pattern: /тендер|опросн|закупк[аи] по 44|44-фз|223-фз/i,
    technology: {
      code: "tender_assistant",
      name: "LLM-ассистент по тендерной документации",
      why: "Готовит черновик ответа по требованиям закупки и прошлым заявкам, проверяет комплектность.",
    },
  },
];

export interface DiagnosticResult {
  role: string;
  industry: string;
  goal: string;
  pain: string;
  baselineText: string;
  dataText: string;
  constraintsText: string;
  compliance: string[];
  anonymizationRequired: boolean;
  kpiText: string;
  /** Ожидаемый эффект пилота: по умолчанию совпадает с KPI, LLM переписывает его отдельным запросом. */
  expectedEffect: string;
  targetKpis: Kpi[];
  budget: number;
  technologies: AiTechnology[];
  draftTz: string;
  agentSteps: string[];
}

export function pickTechnologies(answers: DiagnosticAnswers): AiTechnology[] {
  const text = [answers.pain, answers.goal, answers.data].filter(Boolean).join(" ");
  const matched = TECHNOLOGY_RULES.filter((rule) => rule.pattern.test(text)).map((rule) => rule.technology);
  const unique = matched.filter((tech, index) => matched.findIndex((item) => item.code === tech.code) === index);
  return unique.length > 0 ? unique.slice(0, 3) : [DEFAULT_TECHNOLOGY];
}

export function pickKpis(kpiText: string): Kpi[] {
  const t = kpiText.toLowerCase();
  if (/врем|минут|час|дн/.test(t)) {
    return [
      { code: "time", name: "Время на операцию", target: 20, unit: "мин", weight: 0.6 },
      { code: "latency", name: "Задержка агента", target: 900, unit: "мс", weight: 0.4 },
    ];
  }
  if (/стоимост|себесто|издержк|деньг/.test(t)) {
    return [
      { code: "cost", name: "Стоимость обработки", target: 40, unit: "%", weight: 0.6 },
      { code: "manual", name: "Ручные часы", target: 30, unit: "%", weight: 0.4 },
    ];
  }
  if (/ошибк|брак/.test(t)) {
    return [
      { code: "errors", name: "Доля ошибок", target: 2, unit: "%", weight: 0.7 },
      { code: "manual", name: "Ручные часы", target: 30, unit: "%", weight: 0.3 },
    ];
  }
  if (/конверс|выручк|маржа|маржу/.test(t)) {
    return [
      { code: "conversion", name: "Конверсия", target: 15, unit: "%", weight: 0.6 },
      { code: "errors", name: "Доля ошибок", target: 2, unit: "%", weight: 0.4 },
    ];
  }
  if (/ручн|часы/.test(t)) {
    return [{ code: "manual", name: "Снижение ручного труда", target: 30, unit: "%", weight: 1 }];
  }
  if (/f1|точност/.test(t)) {
    return [
      { code: "f1", name: "Точность F1", target: 0.9, unit: "f1", weight: 0.6 },
      { code: "latency", name: "Задержка", target: 500, unit: "мс", weight: 0.4 },
    ];
  }
  if (/задерж|латент|мс/.test(t)) {
    return [
      { code: "latency", name: "Задержка ответа", target: 500, unit: "мс", weight: 0.7 },
      { code: "accuracy", name: "Точность", target: 0.9, unit: "f1", weight: 0.3 },
    ];
  }
  return [{ code: "manual", name: "Снижение ручного труда", target: 30, unit: "%", weight: 1 }];
}

/**
 * Обезличивание — самостоятельное требование, а не следствие 152-ФЗ: работа с
 * персональными данными не означает, что их нужно обезличивать.
 */
const ANONYMIZATION_PATTERN = /обезлич|аноним/i;

function pickCompliance(constraintsText: string): string[] {
  const t = constraintsText.toLowerCase();
  const items: string[] = [];
  if (/152|персональн|пдн/.test(t)) items.push("152-ФЗ");
  // «иб» без границ слова матчится внутри «ошибки», «гибкий» и т.п.
  if (/(^|[^а-яё])иб([^а-яё]|$)|безопасн/.test(t)) items.push("ИБ");
  if (/on-prem|сервер|контур/.test(t)) items.push("on-premise");
  if (/импортозамещ|реестр/.test(t)) items.push("реестр ПО");
  return items;
}

function parseBudget(raw: string | undefined): number {
  const digits = (raw ?? "").replace(/[^\d]/g, "");
  const value = Number(digits);
  return Number.isFinite(value) && value > 0 ? value : DEFAULT_BUDGET;
}

export function buildDiagnosticResult(answers: DiagnosticAnswers): DiagnosticResult {
  const role = answers.role?.trim() || "ЛПР";
  const industry = answers.industry?.trim() || "Не указана";
  const goal = answers.goal?.trim() || "Повысить эффективность процессов";
  const pain = answers.pain?.trim() || "Процессы выполняются вручную";
  const baselineText = answers.baseline?.trim() || "Не указано";
  const dataText = answers.data?.trim() || "Не указано";
  const constraintsText = answers.constraints?.trim() || "Без ограничений";
  const kpiText = answers.kpis?.trim() || "Снизить ручной труд на 30%";
  const budget = parseBudget(answers.budget);
  const technologies = pickTechnologies(answers);
  const anonymizationRequired = ANONYMIZATION_PATTERN.test(constraintsText);
  const technologiesText = technologies.map((tech) => tech.name).join("; ");
  const extraText = answers.extra?.trim();
  const extraNote =
    extraText && extraText.toLowerCase() !== "нет" ? ` Дополнительные требования: ${extraText}.` : "";

  return {
    role,
    industry,
    goal,
    pain,
    baselineText,
    dataText,
    constraintsText,
    compliance: pickCompliance(constraintsText),
    anonymizationRequired,
    kpiText,
    expectedEffect: kpiText,
    targetKpis: pickKpis(kpiText),
    budget,
    technologies,
    draftTz:
      `Внедрение для роли «${role}»: ${goal}. ` +
      `Процесс: ${pain} Сейчас: ${baselineText}. ` +
      `Данные и системы: ${dataText}. Ограничения: ${constraintsText}. ` +
      `Рекомендуемые ИИ-технологии: ${technologiesText}. ` +
      `Критерий приёмки: ${kpiText}. ` +
      `Формат: внедрение 6–8 недель, приёмка KPI по плану/факту, оплата траншами по этапам.` +
      extraNote,
    agentSteps: [
      "Зафиксировали цель, KPI и baseline процесса",
      "Проверили данные и ограничения по ИБ",
      `Подобрали технологии: ${technologiesText}`,
      "Внедрение 6–8 недель на ограниченном контуре",
      "Приёмка KPI и оплата транша по этапу",
    ],
  };
}

/**
 * LLM-суммаризация: черновик ТЗ, рекомендованные технологии и целевые KPI приходят
 * из FastAPI (`POST /customer/diagnostics/summary`). Все поля необязательны: если
 * LLM не ответила или ключа нет, шлюз вернёт `null` и остаётся детерминированный
 * результат.
 */
export interface DiagnosticSummary {
  draftTz: string | null;
  technologies: AiTechnology[] | null;
  targetKpis: Kpi[] | null;
  expectedEffect: string | null;
}

/** Подменяет ТЗ, технологии, KPI и эффект ответом LLM, сохраняя остальные поля шаблона. */
export function applyDiagnosticSummary(
  result: DiagnosticResult,
  summary: DiagnosticSummary | null,
): DiagnosticResult {
  if (!summary) return result;
  return {
    ...result,
    draftTz: summary.draftTz ?? result.draftTz,
    technologies: summary.technologies ?? result.technologies,
    targetKpis: summary.targetKpis ?? result.targetKpis,
    expectedEffect: summary.expectedEffect ?? result.expectedEffect,
  };
}

/** Technologies are stored inside `leads.diagnostic_profile` (JSONB) and rendered in the cabinet. */
export function readTechnologies(profile: Record<string, unknown> | null | undefined): AiTechnology[] {
  const raw = profile?.technologies;
  if (!Array.isArray(raw)) return [];
  return raw.flatMap((item) => {
    if (!item || typeof item !== "object") return [];
    const record = item as Record<string, unknown>;
    const name = typeof record.name === "string" ? record.name : "";
    if (!name) return [];
    return [{ code: typeof record.code === "string" ? record.code : name, name, why: typeof record.why === "string" ? record.why : "" }];
  });
}
