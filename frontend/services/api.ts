import type {
  AdminUser,
  AdminUserUpdate,
  AIHealthResponse,
  AuthResponse,
  ConversationSummary,
  HealthResponse,
  MemoryBulkResult,
  MemoryCreateInput,
  MemoryPurgeResult,
  MemoryRecord,
  MemoryUpdateInput,
  MessageRecord,
  SessionRecord,
  STTHealthResponse,
  LanguageCatalog,
  ModelStatus,
  TTSHealthResponse,
  WakeWordHealthResponse,
  TaskCreateInput,
  TaskRecord,
  ToolCatalog,
  TranscriptionResponse,
  User,
  UserSettings,
  UserSettingsUpdate,
} from "./types";

const API_BASE = (process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:8000").replace(
  /\/$/,
  "",
);

export const TOKEN_STORAGE_KEY = "nai_session_token";

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

async function apiFetch<T>(path: string, init: RequestInit = {}): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${API_BASE}${path}`, {
      ...init,
      credentials: "include",
      headers: {
        "Content-Type": "application/json",
        ...(init.headers ?? {}),
      },
    });
  } catch {
    throw new ApiError("Cannot reach the NAI backend. Check that it is running.", 0);
  }
  if (!response.ok) {
    let detail = `Request failed (${response.status})`;
    try {
      const body = (await response.json()) as { detail?: string };
      if (body.detail) detail = body.detail;
    } catch {
      // Keep the generic message when the error body is not JSON.
    }
    throw new ApiError(detail, response.status);
  }
  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

function authHeaders(token: string): HeadersInit {
  return { Authorization: `Bearer ${token}` };
}

export function storedToken(): string | null {
  if (typeof window === "undefined") return null;
  return window.sessionStorage.getItem(TOKEN_STORAGE_KEY);
}

export function saveToken(token: string): void {
  window.sessionStorage.setItem(TOKEN_STORAGE_KEY, token);
  window.dispatchEvent(new Event("nai-auth-changed"));
}

export function clearToken(): void {
  window.sessionStorage.removeItem(TOKEN_STORAGE_KEY);
  window.dispatchEvent(new Event("nai-auth-changed"));
}

export async function register(input: {
  email: string;
  password: string;
  display_name: string;
}): Promise<AuthResponse> {
  return apiFetch<AuthResponse>("/api/v1/auth/register", {
    method: "POST",
    body: JSON.stringify(input),
  });
}

export async function login(input: { email: string; password: string }): Promise<AuthResponse> {
  return apiFetch<AuthResponse>("/api/v1/auth/login", {
    method: "POST",
    body: JSON.stringify(input),
  });
}

export async function logout(token: string): Promise<void> {
  await apiFetch<void>("/api/v1/auth/logout", {
    method: "POST",
    headers: authHeaders(token),
  });
}

export async function currentUser(token: string): Promise<User> {
  return apiFetch<User>("/api/v1/auth/me", { headers: authHeaders(token) });
}

export async function health(): Promise<HealthResponse> {
  return apiFetch<HealthResponse>("/api/v1/health");
}

export async function aiHealth(): Promise<AIHealthResponse> {
  return apiFetch<AIHealthResponse>("/api/v1/health/ai");
}

export async function sttHealth(): Promise<STTHealthResponse> {
  return apiFetch<STTHealthResponse>("/api/v1/health/stt");
}

export async function ttsHealth(): Promise<TTSHealthResponse> {
  return apiFetch<TTSHealthResponse>("/api/v1/health/tts");
}

export async function wakeWordHealth(): Promise<WakeWordHealthResponse> {
  return apiFetch<WakeWordHealthResponse>("/api/v1/health/wake-word");
}

export async function getLanguages(token: string): Promise<LanguageCatalog> {
  return apiFetch<LanguageCatalog>("/api/v1/languages", { headers: authHeaders(token) });
}

export async function listModels(token: string): Promise<ModelStatus[]> {
  return apiFetch<ModelStatus[]>("/api/v1/models", { headers: authHeaders(token) });
}

export async function transcribeAudio(
  token: string,
  audio: Blob,
  language?: string,
): Promise<TranscriptionResponse> {
  const form = new FormData();
  form.append("audio", audio, "speech.wav");
  if (language) form.append("language", language);
  let response: Response;
  try {
    response = await fetch(`${API_BASE}/api/v1/speech/transcribe`, {
      method: "POST",
      credentials: "include",
      headers: authHeaders(token),
      body: form,
    });
  } catch {
    throw new ApiError("Cannot reach the NAI backend. Check that it is running.", 0);
  }
  if (!response.ok) {
    let detail = `Transcription failed (${response.status})`;
    try {
      const body = (await response.json()) as { detail?: string };
      if (body.detail) detail = body.detail;
    } catch {
      // Keep the generic message for non-JSON errors.
    }
    throw new ApiError(detail, response.status);
  }
  return (await response.json()) as TranscriptionResponse;
}

export async function conversations(token: string): Promise<ConversationSummary[]> {
  return apiFetch<ConversationSummary[]>("/api/v1/conversations", {
    headers: authHeaders(token),
  });
}

export async function messages(token: string, conversationId: string): Promise<MessageRecord[]> {
  return apiFetch<MessageRecord[]>(`/api/v1/conversations/${conversationId}/messages`, {
    headers: authHeaders(token),
  });
}

export function websocketUrl(token: string): string {
  const wsBase = API_BASE.replace(/^http/, "ws");
  return `${wsBase}/ws/chat?token=${encodeURIComponent(token)}`;
}

export async function getSettings(token: string): Promise<UserSettings> {
  return apiFetch<UserSettings>("/api/v1/settings", { headers: authHeaders(token) });
}

export async function updateSettings(
  token: string,
  patch: UserSettingsUpdate,
): Promise<UserSettings> {
  return apiFetch<UserSettings>("/api/v1/settings", {
    method: "PATCH",
    headers: authHeaders(token),
    body: JSON.stringify(patch),
  });
}

export async function listMemories(token: string): Promise<MemoryRecord[]> {
  return apiFetch<MemoryRecord[]>("/api/v1/memories", {
    headers: authHeaders(token),
  });
}

export async function createMemory(
  token: string,
  input: MemoryCreateInput,
): Promise<MemoryRecord> {
  return apiFetch<MemoryRecord>("/api/v1/memories", {
    method: "POST",
    headers: authHeaders(token),
    body: JSON.stringify(input),
  });
}

export async function updateMemory(
  token: string,
  memoryId: string,
  patch: MemoryUpdateInput,
): Promise<MemoryRecord> {
  return apiFetch<MemoryRecord>(`/api/v1/memories/${encodeURIComponent(memoryId)}`, {
    method: "PATCH",
    headers: authHeaders(token),
    body: JSON.stringify(patch),
  });
}

export async function deleteMemory(token: string, memoryId: string): Promise<void> {
  await apiFetch<void>(`/api/v1/memories/${encodeURIComponent(memoryId)}`, {
    method: "DELETE",
    headers: authHeaders(token),
  });
}

export async function purgeMemories(token: string): Promise<MemoryPurgeResult> {
  return apiFetch<MemoryPurgeResult>("/api/v1/memories/purge", {
    method: "POST",
    headers: authHeaders(token),
  });
}

export async function clearMemories(token: string): Promise<MemoryBulkResult> {
  return apiFetch<MemoryBulkResult>("/api/v1/memories/clear", {
    method: "POST",
    headers: authHeaders(token),
  });
}

export async function getTaskTools(token: string): Promise<ToolCatalog> {
  return apiFetch<ToolCatalog>("/api/v1/tasks/tools", {
    headers: authHeaders(token),
  });
}

export async function listTasks(token: string): Promise<TaskRecord[]> {
  return apiFetch<TaskRecord[]>("/api/v1/tasks", { headers: authHeaders(token) });
}

export async function createTask(
  token: string,
  input: TaskCreateInput,
): Promise<TaskRecord> {
  return apiFetch<TaskRecord>("/api/v1/tasks", {
    method: "POST",
    headers: authHeaders(token),
    body: JSON.stringify(input),
  });
}

export async function confirmTask(token: string, taskId: string): Promise<TaskRecord> {
  return apiFetch<TaskRecord>(`/api/v1/tasks/${encodeURIComponent(taskId)}/confirm`, {
    method: "POST",
    headers: authHeaders(token),
    body: JSON.stringify({ confirm: true }),
  });
}

export async function cancelTask(token: string, taskId: string): Promise<void> {
  await apiFetch<void>(`/api/v1/tasks/${encodeURIComponent(taskId)}`, {
    method: "DELETE",
    headers: authHeaders(token),
  });
}

export async function listSessions(token: string): Promise<SessionRecord[]> {
  return apiFetch<SessionRecord[]>("/api/v1/auth/sessions", {
    headers: authHeaders(token),
  });
}

export async function revokeSession(token: string, sessionId: string): Promise<void> {
  await apiFetch<void>(`/api/v1/auth/sessions/${encodeURIComponent(sessionId)}`, {
    method: "DELETE",
    headers: authHeaders(token),
  });
}

export async function listAdminUsers(token: string): Promise<AdminUser[]> {
  return apiFetch<AdminUser[]>("/api/v1/admin/users", {
    headers: authHeaders(token),
  });
}

export async function updateAdminUser(
  token: string,
  userId: string,
  patch: AdminUserUpdate,
): Promise<AdminUser> {
  return apiFetch<AdminUser>(`/api/v1/admin/users/${encodeURIComponent(userId)}`, {
    method: "PATCH",
    headers: authHeaders(token),
    body: JSON.stringify(patch),
  });
}
