export type Me = {
  id: string;
  email: string;
  full_name: string;
  role: "learner" | "admin";
  target_role: string | null;
  level: "beginner" | "intermediate" | "advanced";
  explanation_language: "en" | "bn";
  audio_retention_days: number;
  recording_consent: boolean;
  ai_consent: boolean;
};

export class ApiError extends Error {
  constructor(
    public status: number,
    public code: string,
    message: string,
    public fields: Record<string, string> = {},
  ) {
    super(message);
  }
}

// Kept in memory only, so injected scripts cannot read it from storage.
let accessToken: string | null = null;
let refreshing: Promise<boolean> | null = null;

function send(path: string, method: string, body?: unknown): Promise<Response> {
  const headers: Record<string, string> = { "X-Requested-With": "interviewmate" };
  const form = body instanceof FormData; // the browser sets its own multipart header
  if (body !== undefined && !form) headers["Content-Type"] = "application/json";
  if (accessToken) headers.Authorization = `Bearer ${accessToken}`;
  return fetch(`/api/v1${path}`, { method, headers, body: form ? body : body === undefined ? undefined : JSON.stringify(body) });
}

async function doRefresh(): Promise<boolean> {
  accessToken = null;
  const response = await send("/auth/refresh", "POST");
  if (!response.ok) return false;
  accessToken = (await response.json()).access_token;
  return true;
}

/** One refresh at a time, also across tabs: reusing a rotated token ends the session. */
export function refreshSession(): Promise<boolean> {
  refreshing ??= (async () => (navigator.locks ? navigator.locks.request("im-refresh", doRefresh) : doRefresh()))()
    .catch(() => false)
    .finally(() => (refreshing = null));
  return refreshing;
}

export async function requestBlob(path: string): Promise<Blob> {
  let response = await send(path, "GET");
  if (response.status === 401 && (await refreshSession())) response = await send(path, "GET");
  if (!response.ok) throw new ApiError(response.status, "unknown", "Could not load the recording.");
  return response.blob();
}

export async function request<T>(path: string, method = "GET", body?: unknown): Promise<T> {
  let response = await send(path, method, body);
  if (response.status === 401 && !path.startsWith("/auth/") && (await refreshSession())) {
    response = await send(path, method, body);
  }
  if (response.status === 204) return undefined as T;
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    const error = data?.error;
    throw new ApiError(response.status, error?.code ?? "unknown", error?.message ?? "Something went wrong.", error?.fields);
  }
  return data as T;
}

export async function login(email: string, password: string): Promise<void> {
  const data = await request<{ access_token: string }>("/auth/login", "POST", { email, password });
  accessToken = data.access_token;
}

export function clearSession(): void {
  accessToken = null;
}
