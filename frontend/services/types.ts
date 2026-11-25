export type UserRole = "user" | "admin";

export interface User {
  id: string;
  email: string;
  display_name: string;
  role: UserRole;
  created_at: string;
}

export interface AdminUser {
  id: string;
  email: string;
  display_name: string;
  role: UserRole;
  is_active: boolean;
  created_at: string;
}

export interface AdminUserUpdate {
  role?: UserRole;
  is_active?: boolean;
}

export interface SessionRecord {
  id: string;
  created_at: string;
  expires_at: string;
  revoked_at: string | null;
  is_current: boolean;
}

export interface AuthResponse extends User {
  access_token: string;
}

export interface HealthResponse {
  status: string;
  checks: Record<string, string>;
  configuration: Record<string, unknown>;
}

export interface AIHealthResponse {
  provider: string;
  available: boolean;
  detail: string;
  model: string | null;
}

export interface ConversationSummary {
  id: string;
  title: string;
  created_at: string;
  updated_at: string;
}

export interface MessageRecord {
  id: string;
  role: "user" | "assistant" | "system";
  content: string;
  created_at: string;
}

export type ChatEvent =
  | { type: "token"; content: string }
  | { type: "done"; conversation_id: string; message_id: string; content: string }
  | { type: "error"; message: string };

export interface TranscriptionResponse {
  text: string;
  provider: string;
  model: string;
  language: string;
  audio_duration_seconds: number;
  elapsed_ms: number;
  real_time_factor: number | null;
}

export interface STTHealthResponse {
  provider: string | null;
  available: boolean;
  detail: string;
  model: string | null;
}

export type MemoryType = "fact" | "preference" | "instruction" | "note";
export type ThemeName = "system" | "light" | "dark";

export interface MemoryRecord {
  id: string;
  memory_type: MemoryType;
  content: string;
  source_message_id: string | null;
  created_at: string;
}

export interface UserSettings {
  theme: string;
  preferred_voice: string | null;
  memory_enabled: boolean;
  microphone_enabled: boolean;
  audio_storage_enabled: boolean;
  retention_days: number;
}

export interface UserSettingsUpdate {
  theme?: ThemeName;
  memory_enabled?: boolean;
  retention_days?: number;
}

export interface MemoryCreateInput {
  content: string;
  memory_type?: MemoryType;
  source_message_id?: string | null;
}

export interface MemoryUpdateInput {
  content?: string;
  memory_type?: MemoryType;
  source_message_id?: string | null;
}

export interface MemoryBulkResult {
  deleted: number;
}

export interface MemoryPurgeResult extends MemoryBulkResult {
  retention_days: number;
}

export interface ToolParameterDefinition {
  type: string;
  required: boolean;
  description: string;
}

export interface ToolDefinition {
  name: string;
  description: string;
  requires_confirmation: boolean;
  parameters: Record<string, ToolParameterDefinition>;
}

export interface ToolCatalog {
  tools: ToolDefinition[];
}

export interface TaskRecord {
  id: string;
  tool: string;
  status: string;
  requires_confirmation: boolean;
  result: Record<string, unknown> | null;
  created_at: string;
  updated_at: string;
}

export interface TaskCreateInput {
  tool: string;
  arguments: Record<string, unknown>;
}
