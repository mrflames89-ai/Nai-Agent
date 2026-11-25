"use client";

import { useEffect, useState, type FormEvent } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  clearMemories,
  clearToken,
  createMemory,
  currentUser,
  deleteMemory,
  getLanguages,
  getSettings,
  listMemories,
  listModels,
  listSessions,
  logout,
  purgeMemories,
  revokeSession,
  storedToken,
  ttsHealth,
  updateMemory,
  updateSettings,
} from "@/services/api";
import type {
  LanguageCatalog,
  MemoryRecord,
  MemoryType,
  ModelStatus,
  SessionRecord,
  TTSHealthResponse,
  User,
  UserSettings,
} from "@/services/types";

const MEMORY_TYPES: MemoryType[] = ["fact", "preference", "instruction", "note"];

function InfoRow({
  label,
  note,
  badge,
}: {
  label: string;
  note: string;
  badge: string;
}) {
  return (
    <div className="flex items-start justify-between gap-4 py-4">
      <div>
        <p className="font-medium">{label}</p>
        <p className="text-sm text-muted">{note}</p>
      </div>
      <span className="shrink-0 rounded-full border border-slate-300 px-3 py-1 text-xs text-muted dark:border-slate-700">
        {badge}
      </span>
    </div>
  );
}

function SwitchRow({
  label,
  note,
  checked,
  disabled,
  onChange,
}: {
  label: string;
  note: string;
  checked: boolean;
  disabled: boolean;
  onChange: () => void;
}) {
  return (
    <div className="flex items-start justify-between gap-4 py-4">
      <div>
        <p className="font-medium">{label}</p>
        <p className="text-sm text-muted">{note}</p>
      </div>
      <button
        type="button"
        role="switch"
        aria-checked={checked}
        aria-label={label}
        onClick={onChange}
        disabled={disabled}
        className={`shrink-0 rounded-full border px-3 py-1 text-xs ${
          checked
            ? "border-accent bg-accent text-white"
            : "border-slate-300 text-muted dark:border-slate-700"
        } disabled:cursor-not-allowed disabled:opacity-60`}
      >
        {checked ? "Enabled" : "Disabled"}
      </button>
    </div>
  );
}

export function SettingsPanel() {
  const router = useRouter();
  const [user, setUser] = useState<User | null>(null);
  const [settings, setSettings] = useState<UserSettings | null>(null);
  const [memories, setMemories] = useState<MemoryRecord[]>([]);
  const [sessions, setSessions] = useState<SessionRecord[]>([]);
  const [languageCatalog, setLanguageCatalog] = useState<LanguageCatalog | null>(null);
  const [models, setModels] = useState<ModelStatus[]>([]);
  const [ttsStatus, setTtsStatus] = useState<TTSHealthResponse | null>(null);
  const [memoryContent, setMemoryContent] = useState("");
  const [memoryType, setMemoryType] = useState<MemoryType>("note");
  const [retentionDraft, setRetentionDraft] = useState("30");
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editingContent, setEditingContent] = useState("");
  const [confirmClear, setConfirmClear] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  useEffect(() => {
    const token = storedToken();
    if (!token) {
      router.replace("/login");
      return;
    }
    let cancelled = false;
    Promise.all([
      currentUser(token),
      getSettings(token),
      listMemories(token),
      listSessions(token),
      getLanguages(token),
      listModels(token),
      ttsHealth(),
    ])
      .then(([profile, prefs, savedMemories, activeSessions, languages, modelList, tts]) => {
        if (cancelled) return;
        setUser(profile);
        setSettings(prefs);
        setRetentionDraft(String(prefs.retention_days));
        setMemories(savedMemories);
        setSessions(activeSessions);
        setLanguageCatalog(languages);
        setModels(modelList);
        setTtsStatus(tts);
      })
      .catch(() => {
        if (!cancelled) setError("Session expired. Please sign in again.");
      });
    return () => {
      cancelled = true;
    };
  }, [router]);

  async function run(action: (token: string) => Promise<void>): Promise<boolean> {
    setBusy(true);
    setError(null);
    setNotice(null);
    const token = storedToken();
    if (!token) {
      setError("Session expired. Please sign in again.");
      setBusy(false);
      return false;
    }
    try {
      await action(token);
      return true;
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Request failed.");
      return false;
    } finally {
      setBusy(false);
    }
  }

  async function signOut() {
    const token = storedToken();
    if (token) {
      try {
        await logout(token);
      } catch {
        // Clear the local session even when the backend is unreachable.
      }
    }
    clearToken();
    router.push("/login");
  }

  async function removeSession(sessionId: string) {
    const ok = await run(async (token) => {
      await revokeSession(token, sessionId);
      setSessions(await listSessions(token));
    });
    if (ok) setNotice("Session revoked. Its token can no longer authenticate.");
  }

  async function toggleMemory() {
    if (!settings) return;
    const next = !settings.memory_enabled;
    const ok = await run(async (token) => {
      setSettings(await updateSettings(token, { memory_enabled: next }));
    });
    if (ok) {
      setNotice(
        next
          ? "Memory enabled. New entries can be saved."
          : "Memory writes disabled. Existing entries remain available to review and delete.",
      );
    }
  }

  async function saveRetention() {
    const days = Number(retentionDraft);
    if (!Number.isInteger(days) || days < 1 || days > 3650) {
      setError("Retention must be a whole number between 1 and 3650 days.");
      return;
    }
    const ok = await run(async (token) => {
      const updated = await updateSettings(token, { retention_days: days });
      setSettings(updated);
      setRetentionDraft(String(updated.retention_days));
    });
    if (ok) setNotice(`Retention set to ${days} days.`);
  }

  async function addMemory(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const content = memoryContent.trim();
    if (!content) {
      setError("Enter memory content first.");
      return;
    }
    const ok = await run(async (token) => {
      const created = await createMemory(token, {
        content,
        memory_type: memoryType,
      });
      setMemories((current) => [created, ...current]);
      setMemoryContent("");
    });
    if (ok) setNotice("Memory saved for this account only.");
  }

  function startEdit(id: string, content: string) {
    setEditingId(id);
    setEditingContent(content);
    setError(null);
    setNotice(null);
  }

  async function saveEdit(id: string) {
    const content = editingContent.trim();
    if (!content) {
      setError("Memory content cannot be blank.");
      return;
    }
    const ok = await run(async (token) => {
      const updated = await updateMemory(token, id, { content });
      setMemories((items) => items.map((item) => (item.id === id ? updated : item)));
      setEditingId(null);
      setEditingContent("");
    });
    if (ok) setNotice("Memory updated.");
  }

  async function removeMemory(id: string) {
    const ok = await run(async (token) => {
      await deleteMemory(token, id);
      setMemories((items) => items.filter((item) => item.id !== id));
    });
    if (ok) setNotice("Memory deleted.");
  }

  async function refreshMemories() {
    const ok = await run(async (token) => {
      setMemories(await listMemories(token));
    });
    if (ok) setNotice("Memory list refreshed.");
  }

  async function purgeExpired() {
    let deleted = 0;
    const ok = await run(async (token) => {
      const result = await purgeMemories(token);
      deleted = result.deleted;
      setMemories(await listMemories(token));
    });
    if (ok) setNotice(`Purged ${deleted} expired ${deleted === 1 ? "entry" : "entries"}.`);
  }

  async function clearAll() {
    let deleted = 0;
    const ok = await run(async (token) => {
      const result = await clearMemories(token);
      deleted = result.deleted;
      setMemories([]);
      setConfirmClear(false);
    });
    if (ok) setNotice(`Cleared ${deleted} ${deleted === 1 ? "entry" : "entries"}.`);
  }

  function requestClear() {
    if (!confirmClear) {
      setConfirmClear(true);
      setNotice("Click Clear all again to confirm deletion.");
      return;
    }
    void clearAll();
  }

  return (
    <div className="space-y-6">
      {error && (
        <p role="alert" className="rounded-lg border border-red-500 p-3 text-sm text-red-600 dark:text-red-400">
          {error}
        </p>
      )}
      {notice && (
        <p role="status" className="rounded-lg border border-emerald-500 p-3 text-sm text-emerald-700 dark:text-emerald-300">
          {notice}
        </p>
      )}

      <div className="rounded-2xl border border-slate-200 bg-panel p-6 dark:border-slate-800">
        <h2 className="text-lg font-semibold">Profile</h2>
        {user && (
          <dl className="mt-4 grid gap-3 text-sm sm:grid-cols-2">
            <div><dt className="text-muted">Name</dt><dd className="font-medium">{user.display_name}</dd></div>
            <div><dt className="text-muted">Email</dt><dd className="font-medium">{user.email}</dd></div>
            <div><dt className="text-muted">Role</dt><dd className="font-medium">{user.role}</dd></div>
            <div><dt className="text-muted">Joined</dt><dd className="font-medium">{new Date(user.created_at).toLocaleDateString()}</dd></div>
          </dl>
        )}
        <button
          type="button"
          onClick={() => void signOut()}
          className="mt-6 rounded-lg border border-slate-300 px-4 py-2 text-sm hover:border-red-500 hover:text-red-600 dark:border-slate-700"
        >
          Sign out
        </button>
      </div>

      <div className="rounded-2xl border border-slate-200 bg-panel p-6 dark:border-slate-800">
        <h2 className="text-lg font-semibold">Sessions</h2>
        <p className="mt-1 text-sm text-muted">
          Tokens are hashed at rest. Revoking another session ends it immediately; the current session cannot be revoked here.
        </p>
        <div className="mt-4 divide-y divide-slate-200 dark:divide-slate-800">
          {sessions.length === 0 ? (
            <p className="py-4 text-sm text-muted">No sessions found.</p>
          ) : (
            sessions.map((session) => (
              <div key={session.id} className="flex flex-wrap items-center justify-between gap-3 py-3">
                <div>
                  <p className="text-sm font-medium">
                    Session {session.id.slice(0, 8)}…
                    {session.is_current && <span className="ml-2 text-xs text-accent">current</span>}
                    {session.revoked_at && <span className="ml-2 text-xs text-muted">revoked</span>}
                  </p>
                  <p className="text-xs text-muted">
                    Expires {new Date(session.expires_at).toLocaleString()}
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => void removeSession(session.id)}
                  disabled={busy || session.is_current || Boolean(session.revoked_at)}
                  className="rounded-lg border border-slate-300 px-3 py-1 text-xs hover:border-red-500 hover:text-red-600 dark:border-slate-700 disabled:opacity-60"
                >
                  Revoke
                </button>
              </div>
            ))
          )}
        </div>
      </div>

      <div className="rounded-2xl border border-slate-200 bg-panel p-6 dark:border-slate-800">
        <h2 className="text-lg font-semibold">Preferences and privacy</h2>
        <div className="mt-2 divide-y divide-slate-200 dark:divide-slate-800">
          <InfoRow
            label="Microphone"
            note="Speech recognition is active on the Chat page; your browser requests OS permission."
            badge="In Chat"
          />
          <InfoRow
            label="Voice playback"
            note="Available only after Sesame CSM passes standalone verification."
            badge="Not active"
          />
          <InfoRow
            label="Store raw audio"
            note="Raw audio is never retained; only transcription metadata is stored."
            badge="Off"
          />
        </div>
        <p className="mt-4 text-sm text-muted">
          Need live diagnostics? <Link href="/status" className="text-accent">Open system status</Link>.
        </p>
      </div>

      <div className="rounded-2xl border border-slate-200 bg-panel p-6 dark:border-slate-800">
        <h2 className="text-lg font-semibold">Language and model routes</h2>
        <p className="mt-1 text-sm text-muted">
          Statuses describe verified routes in NAI, not model-card claims. Automatic language
          identification is not available; unverified manual selections are labelled as such.
        </p>
        <div className="mt-4 divide-y divide-slate-200 text-sm dark:divide-slate-800">
          <InfoRow
            label="ASR route"
            note={
              languageCatalog?.asr_route.fallback_reason ??
              `Source: ${languageCatalog?.asr_route.source ?? "loading"}`
            }
            badge={`${languageCatalog?.asr_route.language ?? "—"} · ${
              languageCatalog?.asr_route.verified ? "verified" : "unverified"
            }`}
          />
          <InfoRow
            label="LLM route"
            note={`Default ${languageCatalog?.default_llm_model ?? "—"}; per-language overrides are returned by the API.`}
            badge={languageCatalog ? `${Object.keys(languageCatalog.llm_models_by_language).length} overrides` : "..."}
          />
          <InfoRow
            label="TTS route"
            note={ttsStatus?.detail ?? "Checking local TTS health…"}
            badge={ttsStatus?.available ? "available" : "BLOCKED"}
          />
        </div>
        <div className="mt-4 overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="text-muted">
              <tr>
                <th className="py-1">Language</th>
                <th>ASR</th>
                <th>LLM</th>
                <th>TTS</th>
                <th>LID</th>
              </tr>
            </thead>
            <tbody>
              {(languageCatalog?.languages ?? []).map((item) => (
                <tr key={item.code} className="border-t border-slate-200 dark:border-slate-800">
                  <td className="py-1">{item.name}</td>
                  <td>{item.asr_status}</td>
                  <td>{item.llm_status}</td>
                  <td>{item.tts_status}</td>
                  <td>{item.lid_status}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="mt-3 text-xs text-muted">
          Local model files: {models.filter((item) => item.install_status === "DOWNLOADED").length} downloaded,
          {` `}
          {models.filter((item) => item.verification_status === "CAPABILITY_VERIFIED").length} capability-verified.
          Managed downloads and removal are operator CLI actions, not browser actions.
        </p>
      </div>

      <div className="rounded-2xl border border-slate-200 bg-panel p-6 dark:border-slate-800">
        <h2 className="text-lg font-semibold">Memory</h2>
        <p className="mt-1 text-sm text-muted">
          Private notes for this account only. Memory writes can be disabled; existing entries stay deletable.
        </p>
        <div className="divide-y divide-slate-200 dark:divide-slate-800">
          <SwitchRow
            label="Enable memory writes"
            note="When disabled, new and updated memories are rejected."
            checked={settings?.memory_enabled ?? false}
            disabled={!settings || busy}
            onChange={() => void toggleMemory()}
          />
        </div>

        <div className="mt-4 flex flex-wrap items-end gap-3">
          <label className="text-sm">
            <span className="block font-medium">Retention (days)</span>
            <input
              type="number"
              min={1}
              max={3650}
              value={retentionDraft}
              onChange={(event) => setRetentionDraft(event.target.value)}
              className="mt-1 w-32 rounded-lg border border-slate-300 bg-transparent px-3 py-2 dark:border-slate-700"
            />
          </label>
          <button
            type="button"
            onClick={() => void saveRetention()}
            disabled={!settings || busy}
            className="rounded-lg border border-slate-300 px-4 py-2 text-sm hover:border-accent dark:border-slate-700 disabled:opacity-60"
          >
            Save retention
          </button>
          <span className="text-xs text-muted">Expired entries are hidden immediately; Purge removes them.</span>
        </div>

        <form onSubmit={(event) => void addMemory(event)} className="mt-6 space-y-3">
          <label className="block text-sm">
            <span className="block font-medium">New memory</span>
            <textarea
              value={memoryContent}
              onChange={(event) => setMemoryContent(event.target.value)}
              rows={3}
              maxLength={8000}
              placeholder="A preference, fact, instruction, or note…"
              disabled={busy || !settings?.memory_enabled}
              className="mt-1 w-full rounded-lg border border-slate-300 bg-transparent px-3 py-2 dark:border-slate-700 disabled:opacity-60"
            />
          </label>
          <div className="flex flex-wrap items-center gap-3">
            <select
              value={memoryType}
              onChange={(event) => setMemoryType(event.target.value as MemoryType)}
              disabled={busy || !settings?.memory_enabled}
              className="rounded-lg border border-slate-300 bg-transparent px-3 py-2 text-sm dark:border-slate-700 disabled:opacity-60"
            >
              {MEMORY_TYPES.map((type) => (
                <option key={type} value={type}>{type}</option>
              ))}
            </select>
            <button
              type="submit"
              disabled={busy || !settings?.memory_enabled || !memoryContent.trim()}
              className="rounded-lg bg-accent px-4 py-2 text-sm font-medium text-white disabled:opacity-60"
            >
              Add memory
            </button>
            <button
              type="button"
              onClick={() => void refreshMemories()}
              disabled={busy}
              className="rounded-lg border border-slate-300 px-4 py-2 text-sm dark:border-slate-700 disabled:opacity-60"
            >
              Refresh
            </button>
          </div>
        </form>

        {!settings?.memory_enabled && (
          <p className="mt-3 text-sm text-muted">
            Memory writes are disabled. You can still review, edit is blocked, and delete entries below.
          </p>
        )}

        <div className="mt-6 divide-y divide-slate-200 dark:divide-slate-800">
          {memories.length === 0 ? (
            <p className="py-4 text-sm text-muted">No saved memories.</p>
          ) : (
            memories.map((item) => (
              <div key={item.id} className="flex items-start justify-between gap-4 py-4">
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2 text-xs text-muted">
                    <span className="rounded-full border border-slate-300 px-2 py-0.5 dark:border-slate-700">
                      {item.memory_type}
                    </span>
                    <time dateTime={item.created_at}>
                      {new Date(item.created_at).toLocaleString()}
                    </time>
                    {item.source_message_id && (
                      <span>from message {item.source_message_id.slice(0, 8)}…</span>
                    )}
                  </div>
                  {editingId === item.id ? (
                    <div className="mt-2 space-y-2">
                      <textarea
                        aria-label="Edit memory"
                        value={editingContent}
                        onChange={(event) => setEditingContent(event.target.value)}
                        rows={3}
                        maxLength={8000}
                        disabled={busy}
                        className="w-full rounded-lg border border-slate-300 bg-transparent px-3 py-2 text-sm dark:border-slate-700 disabled:opacity-60"
                      />
                      <div className="flex gap-2">
                        <button
                          type="button"
                          onClick={() => void saveEdit(item.id)}
                          disabled={busy || !editingContent.trim()}
                          className="rounded-lg bg-accent px-3 py-1 text-xs font-medium text-white disabled:opacity-60"
                        >
                          Save
                        </button>
                        <button
                          type="button"
                          onClick={() => {
                            setEditingId(null);
                            setEditingContent("");
                          }}
                          disabled={busy}
                          className="rounded-lg border border-slate-300 px-3 py-1 text-xs dark:border-slate-700 disabled:opacity-60"
                        >
                          Cancel
                        </button>
                      </div>
                    </div>
                  ) : (
                    <p className="mt-2 whitespace-pre-wrap break-words text-sm">{item.content}</p>
                  )}
                </div>
                {editingId !== item.id && (
                  <div className="flex shrink-0 gap-2">
                    <button
                      type="button"
                      onClick={() => startEdit(item.id, item.content)}
                      disabled={busy || !settings?.memory_enabled}
                      className="rounded-lg border border-slate-300 px-3 py-1 text-xs dark:border-slate-700 disabled:opacity-60"
                    >
                      Edit
                    </button>
                    <button
                      type="button"
                      onClick={() => void removeMemory(item.id)}
                      disabled={busy}
                      className="rounded-lg border border-slate-300 px-3 py-1 text-xs hover:border-red-500 hover:text-red-600 dark:border-slate-700 disabled:opacity-60"
                    >
                      Delete
                    </button>
                  </div>
                )}
              </div>
            ))
          )}
        </div>

        <div className="mt-6 flex flex-wrap gap-3">
          <button
            type="button"
            onClick={() => void purgeExpired()}
            disabled={busy}
            className="rounded-lg border border-slate-300 px-4 py-2 text-sm dark:border-slate-700 disabled:opacity-60"
          >
            Purge expired
          </button>
          <button
            type="button"
            onClick={requestClear}
            disabled={busy}
            className="rounded-lg border border-slate-300 px-4 py-2 text-sm hover:border-red-500 hover:text-red-600 dark:border-slate-700 disabled:opacity-60"
          >
            {confirmClear ? "Confirm clear all" : "Clear all"}
          </button>
        </div>
      </div>
    </div>
  );
}
