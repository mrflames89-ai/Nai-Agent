"use client";

import { useCallback, useEffect, useState } from "react";
import { aiHealth, health, sttHealth, wakeWordHealth } from "@/services/api";
import type {
  AIHealthResponse,
  HealthResponse,
  STTHealthResponse,
  WakeWordHealthResponse,
} from "@/services/types";

function Pill({ ok, label }: { ok: boolean; label: string }) {
  return (
    <span
      className={`rounded-full px-3 py-1 text-xs font-medium ${
        ok ? "bg-emerald-500/10 text-emerald-700 dark:text-emerald-400" : "bg-amber-500/10 text-amber-700 dark:text-amber-400"
      }`}
    >
      {label}
    </span>
  );
}

export function StatusPanel() {
  const [system, setSystem] = useState<HealthResponse | null>(null);
  const [ai, setAi] = useState<AIHealthResponse | null>(null);
  const [stt, setStt] = useState<STTHealthResponse | null>(null);
  const [wake, setWake] = useState<WakeWordHealthResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const [systemResult, aiResult, sttResult, wakeResult] = await Promise.all([
        health(),
        aiHealth(),
        sttHealth(),
        wakeWordHealth(),
      ]);
      setSystem(systemResult);
      setAi(aiResult);
      setStt(sttResult);
      setWake(wakeResult);
      setError(null);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Status unavailable");
    }
  }, []);

  useEffect(() => {
    void load();
    const timer = window.setInterval(() => void load(), 10_000);
    return () => window.clearInterval(timer);
  }, [load]);

  if (error && !system) {
    return <p className="rounded-xl bg-red-500/10 p-4 text-sm text-red-600 dark:text-red-400">{error}</p>;
  }

  const rows: Array<[string, boolean, string]> = [
    ["Gateway", Boolean(system), system ? "Online" : "Unknown"],
    ["Database", system?.checks.database === "ok", system?.checks.database ?? "Unknown"],
    ["AI provider", Boolean(ai?.available), ai?.provider ?? "Unknown"],
    ["Speech generation", false, "Sesame CSM not verified (SESAME-03)"],
    [
      "Speech recognition",
      Boolean(stt?.available),
      stt
        ? `${stt.provider ?? "unknown"}/${stt.model ?? "unknown"} — ${stt.detail}`
        : "Checking local whisper.cpp…",
    ],
    [
      "Wake word",
      Boolean(wake?.available),
      wake
        ? `${wake.status} — ${wake.detail}`
        : "Checking local wake word status…",
    ],
  ];

  return (
    <div className="space-y-6">
      <div className="rounded-2xl border border-slate-200 bg-panel p-6 dark:border-slate-800">
        <div className="flex items-center justify-between gap-4">
          <h2 className="text-lg font-semibold">System status</h2>
          <button
            type="button"
            onClick={() => void load()}
            className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm hover:border-accent dark:border-slate-700"
          >
            Refresh
          </button>
        </div>
        <dl className="mt-5 divide-y divide-slate-200 dark:divide-slate-800">
          {rows.map(([name, ok, detail]) => (
            <div key={name} className="flex items-center justify-between gap-4 py-3">
              <div>
                <dt className="font-medium">{name}</dt>
                <dd className="text-sm text-muted">{detail}</dd>
              </div>
              <Pill ok={ok} label={ok ? "OK" : "Unavailable"} />
            </div>
          ))}
        </dl>
      </div>
      {ai && (
        <p className="text-sm text-muted">
          Text model: {ai.model ?? "none"} — {ai.detail}
        </p>
      )}
      {stt && (
        <p className="text-sm text-muted">
          Speech model: {stt.model ?? "none"} — {stt.provider ?? "unknown"}
          {stt.available ? " (local, verified on this host)" : " (unavailable)"}
        </p>
      )}
    </div>
  );
}
