"use client";

import { useCallback, useEffect, useState } from "react";
import { aiHealth, health } from "@/services/api";
import type { AIHealthResponse, HealthResponse } from "@/services/types";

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
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const [systemResult, aiResult] = await Promise.all([health(), aiHealth()]);
      setSystem(systemResult);
      setAi(aiResult);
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
    ["Speech recognition", false, "Whisper.cpp planned (Phase 3)"],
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
          Model: {ai.model ?? "none"} — {ai.detail}
        </p>
      )}
    </div>
  );
}
