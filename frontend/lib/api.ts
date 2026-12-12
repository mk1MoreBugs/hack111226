/**
 * Тонкий HTTP-клиент FastAPI-шлюза. Все кабинеты ходят в базу только через него:
 * персона демо-пользователя передаётся заголовком `X-Demo-Persona`, авторизации нет.
 */

const RAW_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";

/** База шлюза без хвостового слэша, чтобы пути склеивались как `${base}${path}`. */
export const API_BASE_URL = RAW_BASE_URL.replace(/\/+$/, "");

export type Persona = "decision_maker" | "performer" | "operator" | "mentor_mentee";

/** Ошибка шлюза: `status` — HTTP-код ответа, `message` — `detail` из FastAPI или текст тела. */
export class ApiError extends Error {
  readonly status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

type HttpMethod = "GET" | "POST" | "PATCH";

interface RequestOptions {
  method: HttpMethod;
  body?: unknown;
  persona: Persona;
}

/** Достаёт человекочитаемое сообщение из тела неуспешного ответа. */
async function readErrorMessage(res: Response): Promise<string> {
  const fallback = `Запрос к API завершился с кодом ${res.status}`;
  const raw = await res.text();
  if (!raw) return fallback;
  try {
    const parsed: unknown = JSON.parse(raw);
    if (parsed && typeof parsed === "object" && "detail" in parsed) {
      const detail = (parsed as { detail: unknown }).detail;
      if (typeof detail === "string") return detail;
      return JSON.stringify(detail);
    }
  } catch {
    return raw.slice(0, 300);
  }
  return raw.slice(0, 300);
}

async function request<T>(path: string, options: RequestOptions): Promise<T> {
  const res = await fetch(`${API_BASE_URL}${path}`, {
    method: options.method,
    headers: {
      "Content-Type": "application/json",
      "X-Demo-Persona": options.persona,
    },
    body: options.body === undefined || options.body === null ? undefined : JSON.stringify(options.body),
    cache: "no-store",
  });

  if (!res.ok) {
    throw new ApiError(await readErrorMessage(res), res.status);
  }

  const raw = await res.text();
  // 204 и пустые тела (например, optimistic-мутации) — валидный «нет данных» ответ.
  if (raw.length === 0) {
    return undefined as T;
  }
  return JSON.parse(raw) as T;
}

export function apiGet<T>(path: string, persona: Persona): Promise<T> {
  return request<T>(path, { method: "GET", persona });
}

export function apiPost<T>(path: string, body: unknown, persona: Persona): Promise<T> {
  return request<T>(path, { method: "POST", body, persona });
}

export function apiPatch<T>(path: string, body: unknown, persona: Persona): Promise<T> {
  return request<T>(path, { method: "PATCH", body, persona });
}

/**
 * Fire-and-forget вызов мутации: демо не должно падать, когда шлюз недоступен или
 * локальные (не-UUID) id отвергнуты бэкендом — UI уже обновлён оптимистично.
 */
export async function tryCall<T>(call: () => Promise<T>): Promise<T | null> {
  try {
    return await call();
  } catch (error) {
    console.warn("[api] запрос не выполнен, остаёмся в локальном демо-состоянии:", error);
    return null;
  }
}
