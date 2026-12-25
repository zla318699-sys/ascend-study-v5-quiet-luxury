import createClient from "openapi-fetch";
import type { components, paths } from "./v1";

export type Schemas = components["schemas"];
export type Problem = Schemas["Problem"];

/** What went wrong, in the server's own localized words. `details` names the fields a form should point at. */
export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly details: Schemas["Issue"][];
  readonly retryAfter: number | null;

  constructor(status: number, problem: Partial<Problem>, retryAfter: number | null = null) {
    super(problem.message ?? "");
    this.name = "ApiError";
    this.status = status;
    this.code = problem.code ?? "network";
    this.details = problem.details ?? [];
    this.retryAfter = retryAfter;
  }

  field(name: string): string | undefined {
    return this.details.find((issue) => issue.field === name || issue.field.endsWith(`.${name}`))?.code;
  }
}

let token: Promise<string> | null = null;

async function fetchToken(): Promise<string> {
  const response = await fetch("/api/v1/auth/csrf", { credentials: "same-origin", cache: "no-store" });
  if (!response.ok) throw new ApiError(response.status, await problem(response));
  return ((await response.json()) as Schemas["Csrf"]).csrf_token;
}

/** The token is bound to the session: signing in or out, or switching workspace, asks for a new one. */
export function forgetToken(): void {
  token = null;
}

async function problem(response: Response): Promise<Partial<Problem>> {
  try {
    return (await response.json()) as Problem;
  } catch {
    return {};
  }
}

async function send(request: Request): Promise<Response> {
  if (request.method === "GET" || request.method === "HEAD") return fetch(request);
  const attempt = async () => {
    token ??= fetchToken();
    const headers = new Headers(request.headers);
    try {
      headers.set("X-CSRF-Token", await token);
    } catch (error) {
      token = null;
      throw error;
    }
    return fetch(new Request(request.clone(), { headers }));
  };
  const response = await attempt();
  if (response.status !== 403 || (await problem(response.clone())).code !== "csrf_failed") return response;
  token = null;
  return attempt();
}

export const api = createClient<paths>({
  baseUrl: globalThis.location?.origin ?? "http://localhost",
  fetch: send,
  credentials: "same-origin",
  cache: "no-store",
  redirect: "error",
});

/** Unwraps a typed call: the data, or an `ApiError`. A dropped connection becomes the code "network". */
export async function ok<T>(call: Promise<{ data?: T; error?: unknown; response: Response }>): Promise<T> {
  let result;
  try {
    result = await call;
  } catch (error) {
    if (error instanceof ApiError || (error instanceof DOMException && error.name === "AbortError")) throw error;
    throw new ApiError(0, {});
  }
  if (result.response.ok) return result.data as T;
  const wait = Number(result.response.headers.get("retry-after"));
  throw new ApiError(result.response.status, (result.error ?? {}) as Partial<Problem>, wait || null);
}
