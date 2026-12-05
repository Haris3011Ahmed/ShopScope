import { useAuthStore } from "./auth-store";
import { ApiError } from "./errors";
import { mockRequest } from "./mock-data";

export { ApiError };

const BASE_URL = import.meta.env.VITE_API_URL ?? "http://localhost:8000/api";
const AGENTIC_API_URL = import.meta.env.VITE_AGENTIC_API_URL ?? "http://localhost:8010/api";
interface RequestOptions {
  method?: string;
  body?: any;
  params?: Record<string, any>;
  isForm?: boolean;
}

function buildQuery(params?: Record<string, any>) {
  if (!params) return "";
  const q = Object.entries(params)
    .filter(([, v]) => v !== undefined && v !== null && v !== "")
    .map(([k, v]) => `${encodeURIComponent(k)}=${encodeURIComponent(v)}`)
    .join("&");
  return q ? `?${q}` : "";
}

export async function apiFetch<T>(path: string, opts: RequestOptions = {}): Promise<T> {
  if (useAuthStore.getState().token === "mock-token") {
    return mockRequest<T>(path, opts);
  }
  const isAiRequest = path.startsWith("/ai/");

  const token = useAuthStore.getState().token;
  const headers: Record<string, string> = {};
  let body: BodyInit | undefined;

  if (opts.isForm) {
    body = opts.body;
  } else if (opts.body !== undefined) {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify(opts.body);
  }
  if (token) headers["Authorization"] = `Bearer ${token}`;

  const requestBase = isAiRequest ? AGENTIC_API_URL : BASE_URL;
  const res = await fetch(`${requestBase}${path}${buildQuery(opts.params)}`, {
    method: opts.method ?? "GET",
    headers,
    body,
  });

  if (res.status === 401 && path !== "/auth/login") {
    useAuthStore.getState().clearSession();
    window.location.href = "/login";
    throw new ApiError(401, { detail: "Not authenticated" });
  }

  const data = res.status === 204 ? null : await res.json().catch(() => null);
  if (!res.ok) throw new ApiError(res.status, data);
  return data as T;
}

export const api = {
  get: <T>(path: string, params?: Record<string, any>) => apiFetch<T>(path, { params }),
  post: <T>(path: string, body?: any, isForm = false) => apiFetch<T>(path, { method: "POST", body, isForm }),
  patch: <T>(path: string, body?: any) => apiFetch<T>(path, { method: "PATCH", body }),
  delete: <T>(path: string) => apiFetch<T>(path, { method: "DELETE" }),
};
