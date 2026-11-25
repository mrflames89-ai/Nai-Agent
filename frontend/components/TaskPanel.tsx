"use client";

import { useEffect, useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";
import {
  cancelTask,
  confirmTask,
  createTask,
  getTaskTools,
  listTasks,
  storedToken,
} from "@/services/api";
import type { TaskRecord, ToolDefinition } from "@/services/types";

const MEMORY_TYPES = ["fact", "preference", "instruction", "note"] as const;

export function TaskPanel() {
  const router = useRouter();
  const [tools, setTools] = useState<ToolDefinition[]>([]);
  const [tasks, setTasks] = useState<TaskRecord[]>([]);
  const [tool, setTool] = useState("calculate");
  const [expression, setExpression] = useState("2 + 3 * 4");
  const [content, setContent] = useState("");
  const [dueAt, setDueAt] = useState("");
  const [memoryType, setMemoryType] = useState<(typeof MEMORY_TYPES)[number]>("note");
  const [conversationId, setConversationId] = useState("");
  const [summaryLimit, setSummaryLimit] = useState("10");
  const [pending, setPending] = useState<TaskRecord | null>(null);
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
    Promise.all([getTaskTools(token), listTasks(token)])
      .then(([catalog, history]) => {
        if (cancelled) return;
        setTools(catalog.tools);
        setTasks(history);
        const awaiting = history.find((item) => item.status === "awaiting_confirmation");
        if (awaiting) {
          setPending(awaiting);
          setNotice("A sensitive action is still awaiting confirmation.");
        }
      })
      .catch(() => {
        if (!cancelled) setError("Session expired. Please sign in again.");
      });
    return () => {
      cancelled = true;
    };
  }, [router]);

  const selected = tools.find((item) => item.name === tool);

  function buildArguments(): Record<string, unknown> {
    if (tool === "clock") return {};
    if (tool === "calculate") return { expression };
    if (tool === "conversation.summary") {
      const limit = Number(summaryLimit);
      if (!Number.isInteger(limit) || limit < 1 || limit > 50) {
        throw new Error("Summary limit must be between 1 and 50.");
      }
      const args: Record<string, unknown> = { limit };
      if (conversationId.trim()) args.conversation_id = conversationId.trim();
      return args;
    }
    if (tool === "reminder.create") {
      if (!content.trim()) throw new Error("Enter reminder text first.");
      const args: Record<string, unknown> = { content: content.trim() };
      if (dueAt) args.due_at = new Date(dueAt).toISOString();
      return args;
    }
    if (tool === "note.create") {
      if (!content.trim()) throw new Error("Enter note text first.");
      return { content: content.trim(), memory_type: memoryType };
    }
    throw new Error("Select an allow-listed tool.");
  }

  async function run(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const token = storedToken();
    if (!token) return;
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const result = await createTask(token, { tool, arguments: buildArguments() });
      setTasks((current) => [result, ...current]);
      if (result.status === "awaiting_confirmation") {
        setPending(result);
        setNotice("Sensitive action staged. Confirm it explicitly to apply the change.");
      } else {
        setNotice(`Tool completed (${result.status}).`);
      }
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Task could not be submitted.");
    } finally {
      setBusy(false);
    }
  }

  async function confirm() {
    const token = storedToken();
    if (!token || !pending) return;
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const result = await confirmTask(token, pending.id);
      setTasks((current) => current.map((item) => (item.id === result.id ? result : item)));
      setPending(null);
      setNotice("Confirmed. The change was applied for this account only.");
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Task could not be confirmed.");
    } finally {
      setBusy(false);
    }
  }

  async function cancel() {
    const token = storedToken();
    if (!token || !pending) return;
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      await cancelTask(token, pending.id);
      setTasks(await listTasks(token));
      setPending(null);
      setNotice("Pending action cancelled; nothing was changed.");
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Task could not be cancelled.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-8">
      <section className="rounded-xl border border-slate-200 p-5 dark:border-slate-800">
        <h2 className="text-lg font-semibold">Allow-listed tools</h2>
        <p className="mt-1 text-sm text-muted">
          Only these explicit tools can run. There is no shell, arbitrary Python,
          unrestricted database access, or automatic LLM command execution.
        </p>
        <form onSubmit={run} className="mt-5 space-y-4">
          <label className="block text-sm">
            <span className="mb-1 block font-medium">Tool</span>
            <select
              value={tool}
              onChange={(event) => {
                setTool(event.target.value);
                setError(null);
                setNotice(null);
              }}
              className="w-full rounded-lg border border-slate-300 bg-transparent px-3 py-2 dark:border-slate-700"
            >
              {tools.map((item) => (
                <option key={item.name} value={item.name}>
                  {item.name}
                  {item.requires_confirmation ? " (confirmation required)" : ""}
                </option>
              ))}
            </select>
          </label>

          {selected && (
            <p className="rounded-lg bg-slate-50 px-3 py-2 text-xs text-muted dark:bg-slate-900">
              {selected.description}
            </p>
          )}

          {tool === "calculate" && (
            <label className="block text-sm">
              <span className="mb-1 block font-medium">Expression</span>
              <input
                value={expression}
                onChange={(event) => setExpression(event.target.value)}
                maxLength={200}
                className="w-full rounded-lg border border-slate-300 bg-transparent px-3 py-2 dark:border-slate-700"
                placeholder="2 + 3 * (4 - 1)"
              />
            </label>
          )}

          {tool === "conversation.summary" && (
            <div className="grid gap-4 sm:grid-cols-2">
              <label className="block text-sm">
                <span className="mb-1 block font-medium">Conversation ID (optional)</span>
                <input
                  value={conversationId}
                  onChange={(event) => setConversationId(event.target.value)}
                  maxLength={32}
                  className="w-full rounded-lg border border-slate-300 bg-transparent px-3 py-2 dark:border-slate-700"
                />
              </label>
              <label className="block text-sm">
                <span className="mb-1 block font-medium">Recent messages</span>
                <input
                  type="number"
                  min={1}
                  max={50}
                  value={summaryLimit}
                  onChange={(event) => setSummaryLimit(event.target.value)}
                  className="w-full rounded-lg border border-slate-300 bg-transparent px-3 py-2 dark:border-slate-700"
                />
              </label>
            </div>
          )}

          {(tool === "reminder.create" || tool === "note.create") && (
            <label className="block text-sm">
              <span className="mb-1 block font-medium">
                {tool === "reminder.create" ? "Reminder text" : "Note text"}
              </span>
              <textarea
                value={content}
                onChange={(event) => setContent(event.target.value)}
                maxLength={tool === "reminder.create" ? 2000 : 8000}
                rows={3}
                className="w-full rounded-lg border border-slate-300 bg-transparent px-3 py-2 dark:border-slate-700"
              />
            </label>
          )}

          {tool === "reminder.create" && (
            <label className="block text-sm">
              <span className="mb-1 block font-medium">Due time (optional)</span>
              <input
                type="datetime-local"
                value={dueAt}
                onChange={(event) => setDueAt(event.target.value)}
                className="w-full rounded-lg border border-slate-300 bg-transparent px-3 py-2 dark:border-slate-700"
              />
            </label>
          )}

          {tool === "note.create" && (
            <label className="block text-sm">
              <span className="mb-1 block font-medium">Memory type</span>
              <select
                value={memoryType}
                onChange={(event) =>
                  setMemoryType(event.target.value as (typeof MEMORY_TYPES)[number])
                }
                className="w-full rounded-lg border border-slate-300 bg-transparent px-3 py-2 dark:border-slate-700"
              >
                {MEMORY_TYPES.map((item) => (
                  <option key={item} value={item}>
                    {item}
                  </option>
                ))}
              </select>
            </label>
          )}

          <button
            type="submit"
            disabled={busy || tools.length === 0}
            className="rounded-lg bg-accent px-4 py-2 text-sm font-medium text-white disabled:opacity-60"
          >
            {busy ? "Working…" : "Run tool"}
          </button>
        </form>
      </section>

      {pending && (
        <section className="rounded-xl border border-amber-400 p-5" aria-label="Pending confirmation">
          <h2 className="text-lg font-semibold">Confirm sensitive action</h2>
          <p className="mt-1 text-sm text-muted">
            Task <code>{pending.id.slice(0, 8)}…</code> ({pending.tool}) is staged. It
            will not change anything until you confirm explicitly.
          </p>
          <div className="mt-4 flex gap-3">
            <button
              type="button"
              onClick={() => void confirm()}
              disabled={busy}
              className="rounded-lg bg-accent px-4 py-2 text-sm font-medium text-white disabled:opacity-60"
            >
              Confirm and apply
            </button>
            <button
              type="button"
              onClick={() => void cancel()}
              disabled={busy}
              className="rounded-lg border border-slate-300 px-4 py-2 text-sm dark:border-slate-700 disabled:opacity-60"
            >
              Cancel
            </button>
          </div>
        </section>
      )}

      {(error || notice) && (
        <p
          role={error ? "alert" : "status"}
          className={`text-sm ${error ? "text-red-600" : "text-emerald-600"}`}
        >
          {error ?? notice}
        </p>
      )}

      <section className="rounded-xl border border-slate-200 p-5 dark:border-slate-800">
        <div className="flex items-center justify-between gap-4">
          <h2 className="text-lg font-semibold">Task history</h2>
          <button
            type="button"
            onClick={async () => {
              const token = storedToken();
              if (!token) return;
              const history = await listTasks(token);
              setTasks(history);
              setPending(history.find((item) => item.status === "awaiting_confirmation") ?? null);
            }}
            className="rounded-lg border border-slate-300 px-3 py-1 text-xs dark:border-slate-700"
          >
            Refresh
          </button>
        </div>
        {tasks.length === 0 ? (
          <p className="py-4 text-sm text-muted">No tasks yet.</p>
        ) : (
          <div className="mt-4 divide-y divide-slate-200 dark:divide-slate-800">
            {tasks.map((item) => (
              <div key={item.id} className="py-3">
                <div className="flex flex-wrap items-center gap-2 text-sm">
                  <span className="font-medium">{item.tool}</span>
                  <span className="rounded-full border border-slate-300 px-2 py-0.5 text-xs text-muted dark:border-slate-700">
                    {item.status}
                  </span>
                  <time className="text-xs text-muted" dateTime={item.created_at}>
                    {new Date(item.created_at).toLocaleString()}
                  </time>
                </div>
                {item.result && (
                  <pre className="mt-2 overflow-x-auto rounded-lg bg-slate-50 p-2 text-xs dark:bg-slate-900">
                    {JSON.stringify(item.result, null, 2)}
                  </pre>
                )}
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
