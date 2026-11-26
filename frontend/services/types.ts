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

export type CapabilityStatus =
  | "IMPLEMENTED"
  | "TESTED"
  | "VERIFIED"
  | "EXPERIMENTAL"
  | "BLOCKED";

export interface LanguageInfo {
  code: string;
  name: string;
  aliases: string[];
  asr_status: CapabilityStatus;
  llm_status: CapabilityStatus;
  tts_status: CapabilityStatus;
  lid_status: CapabilityStatus;
}

export interface ASRRoute {
  language: string;
  source: "configured" | "manual" | "automatic-unavailable";
  verified: boolean;
  fallback_reason: string | null;
}

export interface LanguageCatalog {
  languages: LanguageInfo[];
  asr_route: ASRRoute;
  configured_language: string;
  verified_asr_languages: string[];
  llm_models_by_language: Record<string, string>;
  default_llm_model: string;
  notes: string[];
}

export interface ModelStatus {
  id: string;
  name: string;
  provider: string;
  identifier: string;
  version: string;
  task: string;
  languages: string[];
  source: string;
  license: string;
  size_bytes: number | null;
  ram_gb: number | null;
  gpu_required: boolean;
  install_status: string;
  verification_status: string;
  limitations: string;
  runtime: string;
  dependency_spec: string;
  file_count: number;
  loaded: boolean;
  updated_at: number | null;
  files_verified: number;
}

export interface TranscriptionResponse {
  text: string;
  provider: string;
  model: string;
  language: string;
  audio_duration_seconds: number;
  elapsed_ms: number;
  real_time_factor: number | null;
  language_source: string;
  language_verified: boolean;
  fallback_reason: string | null;
  detected_language: string | null;
  code_switch_suspected: boolean;
  diacritics_present: boolean;
  normalisation: string;
}

export interface STTHealthResponse {
  provider: string | null;
  available: boolean;
  detail: string;
  model: string | null;
}

export interface TTSHealthResponse {
  provider: string;
  available: boolean;
  detail: string;
  model: string | null;
}

export interface WakeWordHealthResponse {
  provider: string;
  available: boolean;
  status: "DISABLED" | "BLOCKED" | "MOCK" | "TESTED" | "VERIFIED";
  detail: string;
  model: string | null;
  phrase: string | null;
  activation_tested: boolean;
  false_alarm_rate_measured: boolean;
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
