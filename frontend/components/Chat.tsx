"use client";

import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";
import {
  conversations as fetchConversations,
  messages as apiMessages,
  storedToken,
  websocketUrl,
} from "@/services/api";
import type { ChatEvent, ConversationSummary, MessageRecord } from "@/services/types";

interface UiMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
}

type ChatStatus = "idle" | "connecting" | "generating";

export function Chat() {
  const router = useRouter();
  const [token, setToken] = useState<string | null>(null);
  const [messages, setMessages] = useState<UiMessage[]>([]);
  const [history, setHistory] = useState<ConversationSummary[]>([]);
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [draft, setDraft] = useState("");
  const [stream, setStream] = useState("");
  const [status, setStatus] = useState<ChatStatus>("idle");
  const [error, setError] = useState<string | null>(null);
  const socketRef = useRef<WebSocket | null>(null);
  const bottomRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    const saved = storedToken();
    if (!saved) {
      router.replace("/login");
      return;
    }
    setToken(saved);
    setConversationId(window.sessionStorage.getItem("nai_conversation_id"));
  }, [router]);

  const refreshHistory = useCallback(async (activeToken: string) => {
    try {
      const items = await fetchConversations(activeToken);
      setHistory(items);
    } catch {
      // A stale session is handled on the next authenticated action.
    }
  }, []);

  useEffect(() => {
    if (!token) return;
    void refreshHistory(token);
    const savedId = window.sessionStorage.getItem("nai_conversation_id");
    if (!savedId) return;
    apiMessages(token, savedId)
      .then((items: MessageRecord[]) => {
        setMessages(
          items
            .filter((item) => item.role !== "system")
            .map((item) => ({ id: item.id, role: item.role as UiMessage["role"], content: item.content })),
        );
      })
      .catch(() => {
        window.sessionStorage.removeItem("nai_conversation_id");
        setConversationId(null);
      });
  }, [token, refreshHistory]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, stream]);

  async function selectConversation(id: string) {
    if (!token) return;
    try {
      const items = await apiMessages(token, id);
      setMessages(
        items
          .filter((item) => item.role !== "system")
          .map((item) => ({ id: item.id, role: item.role as UiMessage["role"], content: item.content })),
      );
      setConversationId(id);
      window.sessionStorage.setItem("nai_conversation_id", id);
    } catch {
      setError("Could not load that conversation.");
    }
  }

  function send(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const content = draft.trim();
    if (!content || !token || status !== "idle") return;

    setError(null);
    setDraft("");
    setMessages((current) => [
      ...current,
      { id: `local-${Date.now()}`, role: "user", content },
    ]);
    setStatus("connecting");
    setStream("");

    const socket = new WebSocket(websocketUrl(token));
    socketRef.current = socket;

    socket.onopen = () => {
      setStatus("generating");
      socket.send(
        JSON.stringify({ type: "message", content, conversation_id: conversationId }),
      );
    };

    socket.onmessage = (event: MessageEvent<string>) => {
      let payload: ChatEvent;
      try {
        payload = JSON.parse(event.data) as ChatEvent;
      } catch {
        return;
      }
      if (payload.type === "token") {
        setStream((current) => current + payload.content);
      } else if (payload.type === "done") {
        setMessages((current) => [
          ...current,
          { id: payload.message_id, role: "assistant", content: payload.content },
        ]);
        setStream("");
        setConversationId(payload.conversation_id);
        window.sessionStorage.setItem("nai_conversation_id", payload.conversation_id);
        setStatus("idle");
        void refreshHistory(token);
        socket.close();
      } else {
        setError(payload.message);
        setStream("");
        setStatus("idle");
        socket.close();
      }
    };

    socket.onerror = () => {
      setError("The chat connection failed.");
      setStatus("idle");
    };

    socket.onclose = () => {
      if (socketRef.current === socket) socketRef.current = null;
      setStatus((current) => (current === "idle" ? current : "idle"));
    };
  }

  function stop() {
    const partial = stream.trim();
    if (partial) {
      setMessages((current) => [
        ...current,
        { id: `stopped-${Date.now()}`, role: "assistant", content: `${partial} [stopped]` },
      ]);
    }
    setStream("");
    socketRef.current?.close();
    socketRef.current = null;
    setStatus("idle");
  }

  return (
    <div className="grid gap-6 lg:grid-cols-[260px_minmax(0,1fr)]">
      <aside className="rounded-2xl border border-slate-200 bg-panel p-4 dark:border-slate-800">
        <h2 className="text-sm font-semibold uppercase tracking-wide text-muted">Conversations</h2>
        <div className="mt-3 space-y-1">
          {history.length === 0 && <p className="text-sm text-muted">No conversations yet.</p>}
          {history.map((item) => (
            <button
              key={item.id}
              type="button"
              onClick={() => void selectConversation(item.id)}
              className={`block w-full truncate rounded-lg px-3 py-2 text-left text-sm hover:bg-slate-100 dark:hover:bg-slate-800 ${
                item.id === conversationId ? "bg-slate-100 font-medium dark:bg-slate-800" : ""
              }`}
            >
              {item.title}
            </button>
          ))}
        </div>
      </aside>

      <section className="flex min-h-[70vh] flex-col rounded-2xl border border-slate-200 bg-panel dark:border-slate-800">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 px-5 py-3 dark:border-slate-800">
          <div className="flex items-center gap-2 text-sm">
            <span
              className={`h-2 w-2 rounded-full ${
                status === "idle" ? "bg-emerald-500" : "bg-amber-500 animate-pulse"
              }`}
            />
            <span className="text-muted">
              {status === "idle"
                ? "Ready"
                : status === "connecting"
                  ? "Connecting…"
                  : "Generating response…"}
            </span>
          </div>
          <span className="rounded-full bg-amber-500/10 px-3 py-1 text-xs text-amber-700 dark:text-amber-400">
            Voice input/output: Phase 3–4, not active
          </span>
        </div>

        <div className="flex-1 space-y-4 overflow-y-auto p-5">
          {messages.length === 0 && (
            <div className="mx-auto max-w-md rounded-xl border border-dashed border-slate-300 p-6 text-center text-sm text-muted dark:border-slate-700">
              Type a message to start. Responses come from the local AI provider configured on the server.
            </div>
          )}
          {messages.map((item) => (
            <div
              key={item.id}
              className={`max-w-[85%] rounded-2xl px-4 py-3 text-sm leading-relaxed ${
                item.role === "user"
                  ? "ml-auto bg-accent text-white"
                  : "bg-slate-100 dark:bg-slate-800"
              }`}
            >
              {item.content}
            </div>
          ))}
          {stream && (
            <div className="max-w-[85%] rounded-2xl bg-slate-100 px-4 py-3 text-sm dark:bg-slate-800">
              {stream}
              <span className="ml-1 animate-pulse">▍</span>
            </div>
          )}
          <div ref={bottomRef} />
        </div>

        {error && <p role="alert" className="px-5 pb-2 text-sm text-red-600 dark:text-red-400">{error}</p>}

        <form onSubmit={send} className="border-t border-slate-200 p-4 dark:border-slate-800">
          <div className="flex gap-2">
            <input
              value={draft}
              onChange={(event) => setDraft(event.target.value)}
              placeholder="Type your message…"
              maxLength={8000}
              className="flex-1 rounded-lg border border-slate-300 bg-transparent px-3 py-2 outline-none focus:border-accent dark:border-slate-700"
            />
            {status === "idle" ? (
              <button type="submit" className="rounded-lg bg-accent px-5 py-2 font-medium text-white hover:opacity-90">
                Send
              </button>
            ) : (
              <button type="button" onClick={stop} className="rounded-lg border border-slate-300 px-5 py-2 dark:border-slate-700">
                Stop
              </button>
            )}
          </div>
          <div className="mt-3 flex flex-wrap gap-2 text-xs">
            <button disabled className="cursor-not-allowed rounded-full border border-slate-300 px-3 py-1 text-muted dark:border-slate-700">
              🎤 Microphone (Phase 3)
            </button>
            <button disabled className="cursor-not-allowed rounded-full border border-slate-300 px-3 py-1 text-muted dark:border-slate-700">
              ▶ Playback (Phase 4)
            </button>
            <button disabled className="cursor-not-allowed rounded-full border border-slate-300 px-3 py-1 text-muted dark:border-slate-700">
              ↻ Replay (Phase 4)
            </button>
          </div>
        </form>
      </section>
    </div>
  );
}
