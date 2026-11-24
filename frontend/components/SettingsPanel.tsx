"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { clearToken, currentUser, logout, storedToken } from "@/services/api";
import type { User } from "@/services/types";

function Switch({ label, note }: { label: string; note: string }) {
  return (
    <div className="flex items-start justify-between gap-4 py-4">
      <div>
        <p className="font-medium">{label}</p>
        <p className="text-sm text-muted">{note}</p>
      </div>
      <button
        type="button"
        disabled
        className="cursor-not-allowed rounded-full border border-slate-300 px-3 py-1 text-xs text-muted dark:border-slate-700"
      >
        Not active
      </button>
    </div>
  );
}

export function SettingsPanel() {
  const router = useRouter();
  const [user, setUser] = useState<User | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const token = storedToken();
    if (!token) {
      router.replace("/login");
      return;
    }
    currentUser(token)
      .then(setUser)
      .catch(() => setError("Session expired. Please sign in again."));
  }, [router]);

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

  return (
    <div className="space-y-6">
      <div className="rounded-2xl border border-slate-200 bg-panel p-6 dark:border-slate-800">
        <h2 className="text-lg font-semibold">Profile</h2>
        {error && <p className="mt-3 text-sm text-red-600 dark:text-red-400">{error}</p>}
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
        <h2 className="text-lg font-semibold">Preferences and privacy</h2>
        <div className="mt-2 divide-y divide-slate-200 dark:divide-slate-800">
          <Switch label="Microphone" note="Available when speech recognition is integrated in Phase 3." />
          <Switch label="Voice playback" note="Available when Sesame CSM passes standalone and integration tests." />
          <Switch label="Memory" note="User-controlled memory management arrives in Phase 7." />
          <Switch label="Store raw audio" note="Disabled by default and remains off until explicitly justified." />
        </div>
        <p className="mt-4 text-sm text-muted">
          Need live diagnostics? <Link href="/status" className="text-accent">Open system status</Link>.
        </p>
      </div>
    </div>
  );
}
